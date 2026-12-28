"""Find things out: today's news, a web search, or the text of a web page.

Everything comes back with where it came from, so Munshi can always show its source.
"""

import html
import ipaddress
import re
import socket
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urljoin, urlsplit

import feedparser
import requests
import trafilatura
from lxml import html as pages
from ddgs import DDGS

SOURCES = Path(__file__).with_name("news_sources.txt")
BROWSER = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
STORIES = 12  # newest stories to take from each source
ENGINES = ("yahoo", "bing", "yandex", "auto")
MOST_LETTERS = 6000  # of one web page
MOST_BYTES = 3_000_000
FILE = re.compile(r"\.(pdf|docx?|xlsx?|pptx?|zip|csv|txt|epub|mp3|mp4|jpe?g|png)$", re.I)  # a link to one of these is a file
MOST_FILES = 30  # to list from one page


class LookupFailed(Exception):
    """Nothing was found. The message says why."""


class NoSuchWebsite(LookupFailed):
    """No website has this name."""


class Found(NamedTuple):
    source: str  # shown to the user, such as "BBC Hindi, 5:41 PM"
    text: str
    link: str = ""


def clean(text):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text or "")).split())


def news():
    """The newest stories of the last 24 hours from every trusted source."""
    found, failed = [], []
    for line in SOURCES.read_text(encoding="utf-8").splitlines():
        if "|" not in line or line.startswith("#"):
            continue
        name, address = (part.strip() for part in line.split("|", 1))
        try:
            feed = feedparser.parse(download(address))
        except LookupFailed:
            failed.append(name)
            continue
        found += newest_stories(name, feed.entries)
    if not found:
        raise LookupFailed(f"no news from today could be read ({', '.join(failed) or 'no new stories'}).")
    return found


def newest_stories(name, entries):
    dated = []
    for entry in entries:
        if entry.get("published_parsed"):  # a story without a time may be old, so leave it out
            when = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
            if datetime.now(timezone.utc) - when < timedelta(hours=24):
                dated.append((when, entry))
    dated.sort(key=lambda pair: pair[0], reverse=True)
    return [
        Found(
            f"{name}, {when.astimezone():%d %b %I:%M %p}",
            f"{clean(entry.get('title'))}. {clean(entry.get('summary'))[:250]}",
            entry.get("link", ""),
        )
        for when, entry in dated[:STORIES]
    ]


def search(query):
    """The first few results of a web search. Several search engines are asked at the same time,
    because one of them often has a bad moment. The first good answer wins."""
    def ask(engines):
        return DDGS(timeout=5).text(query, region="in-en", max_results=6, backend=engines)

    pool = ThreadPoolExecutor(len(ENGINES))
    problem = None
    try:
        for asked in as_completed([pool.submit(ask, engines) for engines in ENGINES]):
            try:
                results = [r for r in asked.result() if r["href"].startswith("http")]
                if results:
                    return [
                        Found(urlsplit(r["href"]).netloc.removeprefix("www."), f"{r['title']}. {r['body']} ({r['href']})", r["href"])
                        for r in results
                    ]
            except Exception as error:  # ddgs raises many kinds, and any of them means no results
                problem = error
        raise LookupFailed(f"the web search did not work ({type(problem).__name__ if problem else 'no results'}).") from problem
    finally:
        pool.shutdown(wait=False)


def read_page(address):
    """The main text of one web page, without menus and adverts."""
    if "://" not in address:
        address = "https://" + address
    page = download(address)
    text = (trafilatura.extract(page) or "")[:MOST_LETTERS] + files_on(page, address)
    if len(text) < 100:
        # Many modern pages only build their text inside a browser. The page itself is fine.
        raise LookupFailed("this page shows its text only in a browser. Use open with the same address, and read it on the screen.")
    return [Found(urlsplit(address).netloc.removeprefix("www."), text, address)]


def files_on(page, address):
    """The files that a page links to, such as PDFs, with their addresses. The text alone leaves them out."""
    try:
        links = pages.fromstring(page).iterlinks()
        found = {urljoin(address, link): clean(item.text_content()) for item, kind, link, _ in links if kind == "href" and FILE.search(urlsplit(link).path)}
    except (ValueError, pages.etree.ParserError):  # an empty or a broken page
        return ""
    lines = [f"- {name[:80] or 'no name'} ({link})" for link, name in list(found.items())[:MOST_FILES]]
    return "\nFILES ON THIS PAGE:\n" + "\n".join(lines) if lines else ""


def exists(address):
    """False only when the website itself says that there is no such page."""
    try:
        with requests.get(address, headers=BROWSER, timeout=8, stream=True) as reply:
            return reply.status_code not in (404, 410)
    except requests.RequestException:
        return True  # we can't tell


def download(address):
    for _ in range(5):  # follow a few redirects, and check every address on the way
        check_public(address)
        try:
            with requests.get(address, headers=BROWSER, timeout=15, stream=True, allow_redirects=False) as reply:
                if reply.is_redirect:
                    address = requests.compat.urljoin(address, reply.headers["location"])
                    continue
                reply.raise_for_status()
                return next(reply.iter_content(MOST_BYTES), b"")
        except requests.RequestException as error:
            raise LookupFailed(f"the page could not be opened ({type(error).__name__}).") from error
    raise LookupFailed("the page kept sending me somewhere else.")


def check_public(address):
    """Only real websites. Never this computer, or others on the home network."""
    parts = urlsplit(address)
    try:
        places = {info[4][0] for info in socket.getaddrinfo(parts.hostname, None)}
    except (OSError, TypeError, UnicodeError) as error:
        raise NoSuchWebsite("this website does not exist.") from error
    if parts.scheme not in ("http", "https") or not all(ipaddress.ip_address(p).is_global for p in places):
        raise LookupFailed("only public websites can be read.")
