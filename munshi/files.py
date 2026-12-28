"""Files: save one from the web, and find one on this PC.

Nothing here opens a file or replaces an old one.
"""

import mimetypes
import re
import winreg
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

import requests

from munshi.lookup import BROWSER, MOST_BYTES, LookupFailed, check_public, files_on

MOST_FILE = 300_000_000  # bytes
PIECE = 256_000
FOLDERS = {  # what Windows calls the user's own folders
    "Downloads": "{374DE290-123F-4565-9164-39C4925E467B}", "Documents": "Personal", "Desktop": "Desktop", "Pictures": "My Pictures",
}


def folder(name):
    """Where this folder really is. Many people have theirs in OneDrive or on another drive."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            return Path(winreg.ExpandEnvironmentStrings(winreg.QueryValueEx(key, FOLDERS[name])[0]))
    except OSError:
        return Path.home() / name


def save(address, allow, check):
    """Save the file at this address in Downloads, and return where it is. allow is called with its name
    before anything is saved, and check many times, so that both can stop it."""
    for _ in range(5):  # follow a few redirects, and check every address on the way
        check_public(address)
        try:
            with requests.get(address, headers=BROWSER, timeout=20, stream=True, allow_redirects=False) as reply:
                if reply.is_redirect:
                    address = urljoin(address, reply.headers["location"])
                    continue
                reply.raise_for_status()
                if "html" in reply.headers.get("content-type", "").lower():
                    page = next(reply.iter_content(MOST_BYTES), b"")
                    raise LookupFailed("this is a web page, not a file. Open it, and look for the link to the file itself, or for \"The file that is open here\"."
                                       + files_on(page, address))
                name = name_of(address, reply.headers.get("content-disposition", ""))
                if not Path(name).suffix:  # without an ending, Windows doesn't know what to open it with
                    name += mimetypes.guess_extension(reply.headers.get("content-type", "").split(";")[0].strip()) or ""
                allow(name)
                return write(reply, unused(folder("Downloads") / name), address, check)
        except requests.RequestException as error:
            raise LookupFailed(f"the file could not be downloaded ({type(error).__name__}).") from error
    raise LookupFailed("the address leads round in circles.")


def write(reply, place, address, check):
    half = place.with_name(place.name + ".part")  # so that half a file never looks like a whole one
    size = 0
    try:
        with open(half, "wb") as file:
            for piece in reply.iter_content(PIECE):
                check()
                size += len(piece)
                if size > MOST_FILE:
                    raise LookupFailed("the file is too big.")
                file.write(piece)
        if not size:
            raise LookupFailed("the file is empty.")
        half.rename(place)
    finally:
        half.unlink(missing_ok=True)
    try:  # Windows then warns before a program from the internet starts, as after any download
        Path(f"{place}:Zone.Identifier").write_text(f"[ZoneTransfer]\nZoneId=3\nHostUrl={address}\n", "utf-8")
    except OSError:
        pass  # a USB stick can't keep this note
    return place


def name_of(address, told=""):
    """The website's own name for the file, or else the end of its address, without signs that Windows forbids."""
    match = re.search(r"filename\*=(?:UTF-8'')?([^;]+)|filename=\"?([^\";]+)", told, re.I)
    name = unquote(match[1] or match[2]) if match else unquote(urlsplit(address).path)
    name = re.split(r"[\\/]", name.strip().strip('"'))[-1]
    return re.sub(r'[<>:"|?*\x00-\x1f]', "_", name).strip(" .")[-120:] or "download"


def unused(place):
    """This name, or "name (2)" when there is such a file already."""
    number, wanted = 2, place
    while place.exists():
        place = wanted.with_name(f"{wanted.stem} ({number}){wanted.suffix}")
        number += 1
    return place


def find(name):
    """The files on this PC that fit a full path, or a name in one of the user's own folders."""
    if Path(name).is_absolute():
        return [Path(name)] if Path(name).is_file() else []
    wanted = name.strip().lower()
    known = [file for one in FOLDERS if folder(one).is_dir() for file in folder(one).iterdir() if file.is_file()]
    known = list(dict.fromkeys(known))
    return [f for f in known if f.name.lower() == wanted] or [f for f in known if f.stem.lower() == wanted] or [f for f in known if wanted in f.name.lower()]
