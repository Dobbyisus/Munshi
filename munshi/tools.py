"""The tools Munshi can use on the computer.

Munshi may use every app and every control. This code runs the tool the model asks for and
reports what really happened. It asks the user first before anything that can't be undone,
such as paying, deleting, installing, sending or replacing.
"""

import base64
import ctypes
import functools
import inspect
import io
import os
import re
import time
from dataclasses import replace
from urllib.parse import urlsplit

import win32clipboard
import win32gui
from localdive.perception.change import difference, wait_until_still
from localdive.safety import policy
from localdive.safety.killswitch import PausedError
from PIL import ImageChops, ImageFilter

from munshi import apps, files, lookup, question
from munshi.choose import find_item
from munshi.hands import make_runtime
from munshi.shapes import lines as read_shapes
from munshi.speak import MOST_LETTERS, SpeakError, speak
from munshi.window import FLOWER_Y, WIDTH

ONE_LINE = 54  # a box lower than this holds one line. In pixels, before the screen's zoom
OPEN_SECONDS = 20  # how long an app may take to show its window
PAGE_SECONDS = 8  # how long a web page may take to show something
STAY_SECONDS = 0.8  # after this, a click that didn't change the address didn't open a page
TOOLBAR = 150  # pixels at the top of a browser, before allowing for the zoom
LOAD_SECONDS = 4  # how long to wait for its content after that
SURE_AHEAD = 0.9  # how sure Prism must be about an inexact name in a plan
NEXT_SECONDS = 1  # how long to wait for the next item of a list to appear
CHANGE_SECONDS = 2  # how long a click may take to show something
SETTLE_SECONDS = 1.2  # how long to wait for the rest, on a screen that keeps changing
WRITE_SECONDS = 1.5  # how long an app may take to show new text
CHATS = ("whatsapp", "telegram", "signal", "messenger", "teams", "skype")
BANK = re.compile(r"bank|बैंक", re.I)
NUMBER = re.compile(r"\s*\[(\d+(?:\s*,\s*\d+)*)\]")  # how the model points to a source, such as [3] or [3, 8]
FEW_ITEMS = 8  # an app that lists fewer needs a picture
ADDRESS = re.compile(r"(https?://)?[\w-]+(\.[\w-]+)+(/\S*)?$")  # a web address and nothing else
MOST_NAME = 120  # letters to show of one item
MOST_BOX, MOST_FOCUSED = 200, 3000  # letters to show from a text box, and from the one in use
MOST_LEFT = 30  # lines of text to remember from each window
MOST_NAMES = 12  # people to show before sending
MOST_NEW, MOST_LINE = 8, 70  # new items to name after a step, and letters of each


PERSONAL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\+?\d[\d ()-]{8,}\d")  # emails, phone and card numbers


class Refused(Exception):
    """The tool may not run, or could not. The message tells the model why."""


def ask_yes_no(question):
    """Show a question on screen. "No" is the default, and closing it means no.

    on_top is MB_SYSTEMMODAL. Windows ignores MB_TOPMOST after a click in another app, and Munshi clicks
    right before it asks, so the question was hidden behind that app."""
    yes_no, warning, no_is_default, on_top, yes = 0x4, 0x30, 0x100, 0x1000, 6
    style = yes_no | warning | no_is_default | on_top
    return ctypes.windll.user32.MessageBoxW(0, question, "Munshi", style) == yes


@functools.cache
def overwrite_warning():
    """What Windows says before it replaces a file, in this PC's own language."""
    system = ctypes.WinDLL("comdlg32", winmode=0x800)  # the part of Windows that saves files
    text = ctypes.create_unicode_buffer(500)
    ctypes.windll.user32.LoadStringW(ctypes.c_void_p(system._handle), 257, text, 500)
    # It is "%1 already exists. Do you want to replace it?", so look for a part without the name.
    parts = [part.strip() for part in re.split(r"%1|\n", text.value)]
    return [part.lower() for part in parts if len(part) > 5] or ["already exists"]


def zoom(window):
    """How much Windows enlarges things on this screen, such as 1.5."""
    return (ctypes.windll.user32.GetDpiForWindow(ctypes.c_void_p(window.id)) or 96) / 96


def tidy(text):
    """Notepad ends lines with \\r and apps add invisible marks. Make texts comparable."""
    text = re.sub("[\u200b\ufeff]", "", text or "")
    return re.sub(r"\r\n?", "\n", text).strip()


ROLES = "button|link|menuitem|listitem|treeitem|checkbox|textbox|combobox|tab|radio|area"


def plain_name(item):
    """The model sometimes copies the whole line, like "button: Save [greyed out]"."""
    return re.sub(rf"^({ROLES}): |\s*\[[^\]]*\]$|\s*\(\d+ x \d+\)$", "", item.strip())


def risk_of(item):
    """What clicking this could do, such as deleting something, or "" when it is harmless. localdive
    knows "Don't save" only with a straight apostrophe, and Paint writes it with a curly one."""
    risk = policy.press_risk(item.name.replace("\u2019", "'"), item.role)
    return "" if risk == policy._UNSAVED else risk  # the app itself asks about unsaved work, and "Don't save" is a risk


def holds(box, place):
    return box[0] <= place[0] < box[0] + box[2] and box[1] <= place[1] < box[1] + box[3]


def chooses_a_file(window):
    """Whether this is Windows' own window, such as the one that asks which file to open."""
    try:
        return win32gui.GetClassName(window.id) == "#32770"
    except win32gui.error:
        return False  # it was closed meanwhile


def on_top(window, place):
    """Whether a click here lands in this window or in one of its menus, and not in one that covers it."""
    hit = win32gui.GetAncestor(win32gui.WindowFromPoint(place), 2)  # 2 asks for the whole window
    return window.id in (hit, win32gui.GetWindow(hit, 4))  # 4 asks for the window it belongs to


def question_in(before, now):
    """The buttons of a question that has just come up, such as "Save" and "Don't save", or none. It
    has only a few buttons, and one of them can throw something away."""
    if not before or not now or len(before) < 3 or len(now) < 3:
        return []
    old = {(e.role, e.name) for e in before[2]}
    new = [e for e in now[2] if e.role == "button" and e.name.strip() and (e.role, e.name) not in old]
    return [e.name for e in new] if len(new) <= 5 and any(risk_of(e) == policy._DELETE for e in new) else []


def only_lost_things(before, now):
    """Whether several items went away and nothing came: the page or app is still loading."""
    if not before or not now or len(before) < 3 or len(now) < 3:
        return False
    old, new = ({(e.role, e.name) for e in sign[2]} for sign in (before, now))
    return len(old - new) >= 3 and not new - old


def without_flower(shot):
    """The picture with Munshi's own flower painted over. It always moves, and that is not a change in the app."""
    flower = win32gui.FindWindow("TkTopLevel", "Munshi")
    if not flower or not win32gui.IsWindowVisible(flower):
        return shot
    left, top, right, _ = win32gui.GetWindowRect(flower)
    middle, reach = (left + right) / 2, FLOWER_Y * (right - left) / WIDTH
    box = [round(edge * shot.scale) - shot.origin[n % 2] for n, edge in enumerate((middle - reach, top, middle + reach, top + 2 * reach))]
    image = shot.image.copy()
    image.paste("grey", tuple(box))
    return replace(shot, image=image)


def named_app(name):
    """Whether this is exactly an app's name. Some look like a website, such as Paint.NET."""
    return any(name.strip().lower() == app.lower() for app in apps.installed_apps())


def alike(name, items):
    """The items that fit this name, by the first of these ways that finds any."""
    plain = name.strip().lower()
    wanted = re.findall(r"\w+", plain)
    names = [(e.name.strip().lower(), e) for e in items]
    same = [e for its, e in names if its == plain]
    if same or not wanted:
        return same
    if re.search(r"[^\w\s]", plain):  # signs matter: "(You)" is the chat "Asha (You)", not the button "You"
        exactly = [e for its, e in names if its.startswith(plain)] or [e for its, e in names if plain in its]
        if exactly:
            return exactly
    words = [(re.findall(r"\w+", its), e) for its, e in names]
    # The same words, such as "Save As..." for "Save as", or the same first ones: "Papa 10:42 Photo" for "Papa".
    return [e for its, e in words if its == wanted] or [e for its, e in words if its[: len(wanted)] == wanted]


def innermost(items):
    """Of several items with one name, the one to click. A wide row often holds a short link with the same
    name, and a click in the middle of the row misses the link."""
    inside = [e for e in items if holds(items[0].box, e.center)]
    return min(inside or items, key=lambda e: e.box[2] * e.box[3])


def rows_of(items):
    """One item for every place. A row, such as a chat, is listed together with its smaller parts."""
    rows = []
    for e in sorted(items, key=lambda e: e.box[2] * e.box[3], reverse=True):
        if not any(holds(row.box, e.center) for row in rows):
            rows.append(e)
    return rows


def named(name, items):
    """The items with this name. None when it fits several different ones, such as two people."""
    found = alike(name, items)
    return found if len({e.name.strip().lower() for e in found}) == 1 or len(rows_of(found)) == 1 else []


def share_changed(before, after, lines):
    """How much of the way along the lines there is something to see now, from 0 to 1. It is 0 when
    nothing changed. A line drawn over an older one changes little, so what stands out counts too."""
    if before.image.size != after.image.size:
        return 0
    changes = ImageChops.difference(before.image.convert("RGB"), after.image.convert("RGB")).convert("L")
    # Look at blocks of 8 pixels and their neighbours, because some apps smooth the lines a little.
    changed = changes.point(lambda light: 255 if light > 20 else 0).reduce(8).filter(ImageFilter.MaxFilter(3))
    now = after.image.convert("L")
    edges = ImageChops.difference(now.filter(ImageFilter.MaxFilter(3)), now.filter(ImageFilter.MinFilter(3)))
    stands_out = edges.point(lambda light: 255 if light > 40 else 0).reduce(8).filter(ImageFilter.MaxFilter(3))
    along = [line[0] for line in lines]
    for line in lines:
        for (x1, y1), (x2, y2) in zip(line, line[1:]):
            count = max(1, round(max(abs(x2 - x1), abs(y2 - y1)) / 10))  # one look every 10 pixels
            along += [(x1 + (x2 - x1) * n / count, y1 + (y2 - y1) * n / count) for n in range(1, count + 1)]
    scale, (left, top) = after.scale, after.origin
    places = [(int(x * scale - left) // 8, int(y * scale - top) // 8) for x, y in along]
    new = sum(changed.getpixel(place) > 0 for place in places) / len(places)
    seen = sum(changed.getpixel(place) > 0 or stands_out.getpixel(place) > 0 for place in places) / len(places)
    return seen if new > 0.05 else new


def fitting(tool, arguments):
    """The arguments under the names that this tool knows, and the names that it doesn't know. The model
    sometimes writes "textbox" for "box", or adds a word that no tool has. It has to hear exactly what is
    wrong, or it tries the same again."""
    known = inspect.signature(tool).parameters
    fitted, unknown = {name: value for name, value in arguments.items() if name in known}, []
    for wrong in arguments.keys() - known.keys():
        right = [name for name in known.keys() - fitted.keys() if name in wrong or wrong in name]
        if len(right) == 1:
            fitted[right[0]] = arguments[wrong]
        else:
            unknown.append(wrong)
    missing = [name for name, one in known.items() if one.default is one.empty and name not in fitted]
    if missing:
        raise Refused(f"{' and '.join(missing)} is missing. This tool takes: {', '.join(known)}.")
    return fitted, unknown


class Computer:
    def __init__(self, goal, ask=ask_yes_no, ask_open=question.ask):
        self.goal = goal
        self.ask = ask  # a yes or no question
        self.ask_open = ask_open  # a question with choices, or any answer
        self.more = False
        self.ahead = False  # whether this step was chosen before its screen was seen
        self.just_clicked = ""
        self.came_up = []  # the buttons of a question that the last step brought up
        self.told = None  # the window and the names the model saw last, to say what is new
        self.seen = None  # the window and the lines after the last step, to say what a step changed
        self.spots_allowed = {}  # window: whether the user lets Munshi click by looking at a picture
        self.shown = ""  # every screen in this task, to know where a web address came from
        self.used_a_window = False  # until then, failures don't show what is on the screen
        self.bank_answers = {}  # window: whether the user lets Munshi look at this bank page
        self.written = []  # texts Munshi wrote in this task
        self.saved = []  # files it downloaded in this task
        self.attached = []  # names of the files it put into a chat or mail, shown before sending
        self.draft = ("", "")  # the box it last wrote in and all the text there, shown before sending
        self.changed = lambda: False  # whether the user has just given new directions
        self.offered = set()  # apps it was told to use instead of their website
        self.scores = []  # Prism's probabilities, for the side panel
        self.found = []  # what was looked up in this task. Number 1 is the first
        self.passed = []  # text that is out of sight since the last scrolling
        self.left = {}  # the text we last saw in each window, so it isn't lost in the next app
        self.last_look = ""  # what read_screen returned the last time
        self.read_out = []  # texts it read aloud in this task
        self.runtime = make_runtime()

    def use(self, name, arguments, ahead=False, more=False):
        """Run one tool and return what happened, in words. ahead means that the model chose this step
        before it saw the screen it is for, so be more careful with it. more means that another step of the
        plan follows, so nobody looks at the whole description of the screen."""
        self.ahead, self.more = ahead, more
        self.came_up = []
        tool = {
            "open": self.open,
            "read_screen": self.read_screen,
            "click": self.click,
            "write": self.write,
            "mouse": self.mouse,
            "click_spot": self.click_spot,
            "press": self.press,
            "scroll": self.scroll,
            "news": self.news,
            "search": self.search,
            "read_page": self.read_page,
            "download": self.download,
            "attach": self.attach,
            "read_aloud": self.read_aloud,
            "ask_user": self.ask_user,
        }.get(name)
        if tool is None:
            return f"There is no tool called {name}."
        if name not in ("scroll", "read_screen"):
            self.passed = []
        try:
            fitted, unknown = fitting(tool, arguments)
            happened = tool(**fitted)
            if unknown:  # one word too many is no reason to do nothing
                happened = f"(There is no {', '.join(map(repr, unknown))} in this tool, so that was left out.) {happened}"
            if self.came_up:
                happened = f"A question came up, with the buttons {', '.join(self.came_up)}. {happened}"
            return happened
        except (Refused, lookup.LookupFailed) as reason:
            happened = f"NOT DONE: {reason}"
            # Show the screen after a failure too, or the model thinks that nothing is open.
            return self._with_screen(happened) if self.used_a_window else happened
        except TypeError as problem:
            return f"NOT DONE: an argument has the wrong kind of value ({problem})."
        except PausedError:
            self.runtime.stop.wait()  # until they leave the mouse alone again
            return self._with_screen("NOT DONE: the user used the mouse or spoke just now. Look at the screen, and go on from there.")

    # ---- the tools ----

    def open(self, name):
        website = ADDRESS.match(name.strip())
        if website and not named_app(name):
            address = name.strip() if website[1] else "https://" + name.strip()
            self._prefer_app(address)
            self._check_address(address)
            result = self._open_website(address)
        else:
            result = self._open_app(name.strip())
        window = self.runtime.windows.target()
        if window is None:
            raise Refused("nothing came to the front.")
        return self._with_screen(result)

    def _open_website(self, address):
        """Open it in the user's own browser, and wait for the page. localdive waits until nothing
        moves any more, which takes long on a page with a video."""
        before = self.runtime.windows.target()
        os.startfile(address)
        end = time.monotonic() + OPEN_SECONDS
        while time.monotonic() < end:
            self.runtime.stop.check()
            time.sleep(0.2)
            now = self.runtime.windows.target()
            if now and (before is None or (now.id, now.title) != (before.id, before.title)):
                break
        else:
            raise Refused("I opened it, but no page came to the front.")
        self._wait_for_content(at_least=1, page=True)  # a page often stands still for a moment while it loads
        return f"Opened {address}."

    def _prefer_app(self, address):
        """In an installed app the user is logged in already. On its website they often aren't. This is said
        once, so the website can still be opened when the user wants that or the app doesn't work."""
        host = (urlsplit(address).hostname or "").lower()
        app = next((app for app in apps.installed_apps() if app.lower() in host.split(".")[:-1]), None)
        if app and app not in self.offered and host.removeprefix("www.") not in self.goal.lower():
            self.offered.add(app)
            raise Refused(f"{app} is installed on this PC, so open the app {app!r} instead. Open the website only if the user asked for the website, or if the app doesn't work.")

    def _check_address(self, address):
        """Models make up web addresses that look right. So one that the user didn't say, and that wasn't
        found or on the screen, must really exist. A site's first page and its search are fine."""
        parts = urlsplit(address)
        lookup.check_public(address)  # it also says when a website doesn't exist
        if parts.path in ("", "/") or parts.query:
            return
        known = f"{self.goal} {self.facts()} {self.shown}".lower()
        if (parts.netloc.removeprefix("www.") + parts.path).rstrip("/").lower() in known:
            return
        if not lookup.exists(address):
            raise Refused("there is no page at this address. Use search, then open an address from the results.")

    def _open_app(self, wanted):
        """Bring an app to the front, or start it. This is the same for every app."""
        risk = policy.press_risk(wanted)
        if risk and not self._ask(f"Open {wanted}? {risk}"):
            raise Refused("the user does not want to open that.")
        name, closest = apps.find_app(wanted, apps.installed_apps())
        if name is None:
            near = f" The closest are: {', '.join(closest)}." if closest else ""
            raise Refused(
                f"I can't tell which app {wanted!r} is, or it isn't installed.{near} "
                "Use one of these exact names only if it is what the user wants."
            )
        windows = self.runtime.windows
        for window in windows.windows():
            if apps.is_window_of(window, name) and windows.activate(window):
                return f"{name} was already open, and is in front now."

        before = {window.id for window in windows.windows()}
        apps.start(apps.installed_apps()[name])
        end = time.monotonic() + OPEN_SECONDS
        while time.monotonic() < end:
            self.runtime.stop.check()
            time.sleep(0.1)
            # Look at every window, because Windows sometimes opens a new one behind the others.
            new = [w for w in windows.windows() if w.id not in before]
            window = next((w for w in new if apps.is_window_of(w, name)), new[0] if new else None)
            if window and windows.activate(window):
                self._wait_for_content(at_least=0.5)
                return f"{name} is open."
        raise Refused(f"I started {name}, but I can't see its window.")

    def _browser(self):
        """What is in the boxes at the top, such as the address, and what is on the page below them."""
        top = self._front().box[1] + TOOLBAR * zoom(self._front())
        items = [e for e in self._items() if e.name.strip()]
        return [e.value for e in items if e.role == "textbox" and e.box[1] < top], [(e.role, e.name) for e in items if e.box[1] >= top]

    def _wait_for_page(self, before):
        """A link or the enter key can open a new page, and that takes longer than the click. The browser
        changes the address first, and still shows the old page for a while."""
        start, last = time.monotonic(), None
        while time.monotonic() < start + PAGE_SECONDS:
            self.runtime.stop.check()
            address, page = self._browser()
            if page and page != before[1] and page == last:
                return
            if address == before[0] and page == before[1] and time.monotonic() > start + STAY_SECONDS:
                return  # nothing is coming
            last = page
            time.sleep(0.25)

    def _wait_for_content(self, at_least=0, page=False):
        """Many apps show an empty window first. Wait until what is in it stops changing. For a web page,
        the browser's own buttons don't count."""
        start = time.monotonic()
        last = None
        while time.monotonic() < start + (PAGE_SECONDS if page else LOAD_SECONDS):
            now = self._browser()[1] if page else [(e.role, e.name) for e in self._items()]
            if now and now == last and time.monotonic() > start + at_least:
                return
            last = now
            time.sleep(0.25)

    def read_screen(self):
        look = lambda screen: screen.split("SCREEN NOW:")[-1]
        screen = self._with_screen("Here is the screen.")
        end = time.monotonic() + LOAD_SECONDS
        # The model looks again when something is missing, so give a slow app time to show it.
        while look(screen) == self.last_look and time.monotonic() < end:
            time.sleep(0.5)
            screen = self._with_screen("Here is the screen.")
        self.last_look = look(screen)
        return screen

    def click(self, items):
        done = []
        items = [items] if isinstance(items, str) else items
        for item, following in zip(items, [*items[1:], None]):
            try:
                done.append(self._click_one(item, bool(done) or self.ahead, following))
            except Refused as reason:
                if not done:
                    raise
                # Say exactly how far we got, so the model doesn't click the first ones again.
                done.append(f"Stopped before {item!r}: {reason}")
                break
        if not done:
            raise Refused("name at least one item to click.")
        return self._with_screen(" ".join(done))

    def _click_one(self, item, exact, following=None, looked_further=False):
        """exact is for the later clicks of a list. The screen may have changed, so don't guess.
        following is the item to click after this one."""
        role = re.match(rf"({ROLES}): ", item.strip())
        item = plain_name(item)
        end = time.monotonic() + (NEXT_SECONDS if exact else 0)
        while True:  # the click before this one may still be opening something
            screen = self._items()
            items = [e for e in screen if e.name.strip() and e.role != "text"]
            same_name = named(item, items)
            if same_name or time.monotonic() >= end:
                break
            time.sleep(0.15)
        if role:  # "link: Class 6" means the link, and not the row around it
            same_name = [e for e in same_name if e.role == role[1]] or same_name
        # The arrow of a list, as next to "File name", can have the same name as the real button: "Open".
        lists = [e for e in screen if e.role == "combobox"]
        same_name = [e for e in same_name if e in lists or not any(holds(one.box, e.center) for one in lists)] or same_name
        if same_name and not any(e.enabled for e in same_name):
            raise Refused(f"{item!r} is greyed out, so it can't be clicked now.")
        # Asked for something in a menu that isn't open yet, Prism likes to pick the menu itself.
        choices = [e for e in items if e.enabled and (same_name or not exact or e.name != self.just_clicked)]
        known = [e for e in same_name if e.enabled]
        several = [] if known else rows_of([e for e in alike(item, items) if e.enabled])
        if len(several) > 1:  # never guess between two people
            raise Refused(f"{item!r} fits several items: {' | '.join(e.name[:MOST_LINE] for e in several[:MOST_NEW])}. "
                          "Use the whole name of one of them. If only the user can know which one, use ask_user.")
        # When no name fits, Prism chooses by the meaning.
        found, probability = (innermost(known) if known[0].name == known[-1].name else rows_of(known)[0], 1.0) if known else find_item(item, choices, self.goal)
        if exact and not same_name and (found is None or probability < SURE_AHEAD or risk_of(found)):
            raise Refused(f"there is no {item!r} on the screen now.")
        self.scores.append(probability)
        if found is None and not looked_further and self.runtime.get_elements().bring_into_view(self._front(), item):
            wait_until_still(self._capture, timeout_s=1, box=self._front().box)
            return self._click_one(item, exact, following, looked_further=True)  # it was further down
        if found is None:
            raise Refused(
                f"I am not sure which item is {item!r}. Use the exact name of an item on the screen. "
                "If it may be further down, use scroll."
            )
        self._refuse_if_covered(found)  # before any question, so the user isn't asked for nothing
        self._ask_before_overwriting(found.name, screen)
        self._ask_before_calling(found.name)
        self.just_clicked = found.name
        harmless = not risk_of(found)
        hands = self.runtime.get_actuator()
        if exact and harmless and following and named(plain_name(following), items):
            # The next item is already there, as on a calculator, so don't wait for the screen to settle.
            hands.click(*found.center)
            return f"Clicked {found.name}."
        if self._permit("press", f'Click "{found.name}"', name=found.name, role=found.role):
            now = named(found.name, self._items())  # it may have moved while the user read the question
            if not now:
                raise Refused(f"{found.name!r} is not on the screen any more.")
            found = min(now, key=lambda e: abs(e.center[0] - found.center[0]) + abs(e.center[1] - found.center[1]))
            self._refuse_if_covered(found)
        if not on_top(self._front(), found.center) and not (
            self.runtime.windows.activate(self._front()) and on_top(self._front(), found.center)
        ):
            raise Refused(f"another window covers {found.name!r}.")
        page = self._browser() if found.role == "link" else None
        clicked = self._touch(lambda: hands.click(*found.center))
        if page:
            self._wait_for_page(page)
        if not clicked and not (page and page != self._browser()):
            if found.role in ("textbox", "combobox"):
                return f"The cursor is in {found.name}."
            if any(e.checked or e.selected for e in same_name):
                raise Refused(f"{found.name} is already on, so go on with the next step.")
            raise Refused(f"I clicked {found.name}, but nothing changed.")
        done = f"Clicked {found.name}."
        if found.name.strip().lower() != item.strip().lower():
            done += f" It was the closest match for {item!r}, with probability {probability:.2f}."
        return done

    def _refuse_if_covered(self, item):
        cover = self.runtime.get_elements().covering(item)
        if cover:
            raise Refused(f"{cover[:MOST_LINE]!r} is on top of {item.name!r}, so a click would hit that instead. Something is open in front of it, "
                          "such as a list or a question. Finish with that first, or close it.")

    def write(self, text, box="", replace=False):
        replace_text = replace is True or replace == "true"
        text = self.with_sources(text)
        if ADDRESS.match(text.strip()):  # typing it into a browser is the same as opening it
            try:
                self._check_address(text.strip() if "://" in text else "https://" + text.strip())
            except lookup.NoSuchWebsite:
                if "/" in text:
                    raise
                # Without a slash it is something else with a dot, such as the file name "news.txt".
        end = time.monotonic() + (NEXT_SECONDS if self.ahead else 0)
        while True:  # the step before this one may still be opening something
            boxes = [e for e in self._items() if e.role in ("textbox", "combobox") and e.enabled]
            if (named(plain_name(box), boxes) if box else any(e.focused for e in boxes)) or time.monotonic() >= end:
                break
            time.sleep(0.1)
        if box:
            known = named(plain_name(box), boxes)
            found = known[0] if known else find_item(plain_name(box), boxes, self.goal)[0]
        else:
            focused = [e for e in boxes if e.focused]
            # A whole page can count as a text box around the real one, so take the smallest.
            focused.sort(key=lambda e: e.box[2] * e.box[3])
            found = focused[0] if focused else boxes[0] if len(boxes) == 1 else None
        if found is None:
            raise Refused("I don't know which text box to use. Name one that is on the screen.")

        if tidy(text) in self.written and tidy(text) in tidy(found.value):
            return self._with_screen("That text is already there, so I didn't write it again.")
        users_text = self._someone_elses_text(found)
        if users_text and self.ahead and not replace_text:
            raise Refused("this box already has text that is not yours. Decide now whether to open a new page first.")
        # A short field, such as a file name, can be filled in again. A page of text can't.
        one_line = "\n" not in tidy(found.value) and found.box[3] < ONE_LINE * zoom(self._front())
        if users_text and replace_text and not one_line:
            if not self._ask(f"Replace all the text in {found.name}?"):
                raise Refused("the user wants to keep the text in that box.")
        self._permit("type", f"Write in {found.name}", name=found.name, role=found.role, text=text)
        hands = self.runtime.get_actuator()
        if not found.focused:
            self._touch(lambda: hands.click(*found.center))
        if replace_text:
            hands.press_keys(["ctrl", "a"])
        elif users_text:
            hands.press_keys(["ctrl", "end"])  # add to the end, so the user's text stays as it is
        try:
            hands.type_text(text)
        except (RuntimeError, win32clipboard.error) as problem:
            raise Refused(f"it could not be pasted ({problem}).") from problem
        # Only believe what is on the screen. Give a slow app a moment to show it.
        end = time.monotonic() + WRITE_SECONDS
        while True:
            # Only in a box: an old message with the same words doesn't count.
            now = [e for e in self._items() if e.role in ("textbox", "combobox") and e.value and tidy(text) in tidy(e.value)]
            if now or time.monotonic() > end:
                break
            time.sleep(0.1)
        if not now:
            raise Refused("I tried to write it, but the text on the screen is not the same. Look before going on.")
        self.written.append(tidy(text))
        smallest = min(now, key=lambda e: e.box[2] * e.box[3])
        self.draft = (found.name, tidy(smallest.value))
        return self._with_screen("Written, and checked word for word.")

    def mouse(self, shapes, area="", parts=""):
        """Follow lines with the mouse in an area: to draw, drag, sign, or click a spot.
        parts is the model's own plan. Writing it first makes the shapes fit together."""
        place = self._area(area)
        left, top, width, height = place.box
        try:
            lines = [[(round(x), round(y)) for x, y in line] for line in read_shapes("".join(shapes))]
        except ValueError as problem:
            raise Refused(f"{problem}.") from problem
        if not lines or any(not (0 <= x <= width and 0 <= y <= height) for line in lines for x, y in line):
            raise Refused(f"give shapes with every point inside the area, which is {width} x {height}.")

        front, capture = self._front(), self._capture
        before = capture()
        hands = self.runtime.get_actuator()
        lines = [[(left + min(x, width - 1), top + min(y, height - 1)) for x, y in line] for line in lines]
        for points in lines:
            if self._front().id != front.id:
                raise Refused("another window came to the front, so I stopped.")
            if len(points) == 1:
                hands.click(*points[0])
            else:
                hands.trace(points)
        after = wait_until_still(capture, timeout_s=2, box=place.box)
        share = share_changed(before, after, lines)
        if not share and len(lines) == 1 and lines[0][0] == lines[0][-1]:
            # A shape tool, such as Oval, wants one pull from corner to corner instead.
            across, down = [x for x, _ in lines[0]], [y for _, y in lines[0]]
            lines = [[(min(across), min(down)), (max(across), max(down))]]
            hands.trace(lines[0])
            after = wait_until_still(capture, timeout_s=2, box=place.box)
            if share_changed(before, after, lines):
                return self._with_screen(
                    "A shape tool was chosen, so I pulled it from corner to corner, and it drew something. "
                    "Only the picture shows whether it worked, so look at it before you decide."
                )
        if not share:
            raise Refused(
                "nothing changed there. To draw, click a pencil or a brush first, and then send the same shapes again. "
                "A shape tool, such as Rectangle, doesn't follow the lines."
            )
        return self._with_screen(
            f"The mouse followed {len(lines)} lines, and the screen changed along {share:.0%} of them. When "
            "drawing with a pencil or brush, less than 60% means that lines are missing, so try another tool. Only the picture shows whether it "
            "worked, so look at it before you decide."
        )

    def _area(self, name=""):
        """The area with this name, or the biggest one."""
        areas = [e for e in self._items() if e.role == "area"]
        if name:
            found, _ = find_item(plain_name(name), areas, self.goal)
        if not name or len(areas) == 1:  # Paint puts the tool in the name, so it may be a new one
            found = max(areas, key=lambda e: e.box[2] * e.box[3], default=None)
        if found is None:
            raise Refused("I don't know which area to use. Name one that is on the screen.")
        return found

    def says_little(self):
        """Whether the app fills the screen but lists almost nothing, as Spotify does."""
        window = self._front()
        listed = [e for e in self._items() if e.name.strip() and e.box[1] > window.box[1] + 40 * zoom(window)]
        return len(listed) < FEW_ITEMS and window.box[3] > self.runtime.screen.capture().image.height / 2

    def click_spot(self, what, x, y):
        """Click something that is only in the picture. x and y go from 0 to 1000."""
        window = self._front()
        left, top, width, height = window.box
        place = (left + round(width * min(max(x, 0), 999) / 1000), top + round(height * min(max(y, 0), 999) / 1000))
        under = [e for e in self._items() if e.name.strip() and e.role not in ("text", "area") and holds(e.box, place)]
        name = min(under, key=lambda e: e.box[2] * e.box[3]).name if under else ""
        if not name and window.id not in self.spots_allowed:
            self.spots_allowed[window.id] = self._ask(
                f"{window.app} doesn't tell Munshi the names of its buttons. May Munshi click there by looking at a picture?"
            )
        if not name and not self.spots_allowed[window.id]:
            raise Refused("the user does not want me to click by picture here.")
        cover = self.runtime.get_elements().covering(replace(self._items()[0], name=name or what, box=(*place, 1, 1)))
        for seen in {name, what, cover} - {""}:  # what Windows calls it, and what the model says it is
            self._permit("press", f'Click "{seen}"', name=seen)
        if not on_top(window, place):
            raise Refused("another window covers that spot.")
        if not self._touch(lambda: self.runtime.get_actuator().click(*place)):
            raise Refused(f"I clicked there, but nothing changed. {name and f'Windows calls it {name!r}.'}")
        return self._with_screen(f"Clicked the spot for {what!r}.{name and f' Windows calls it {name!r}.'}")

    def picture(self, whole=False):
        """A picture of the drawing area, or of the whole window. None if there is nothing to show, and
        never of a bank."""
        try:
            window = self._front()
            if BANK.search(f"{window.app} {window.title}"):
                return None
            box = window.box if whole else self._area().box
        except Refused:
            return None
        shot = self.runtime.screen.capture()
        left, top = round(box[0] * shot.scale) - shot.origin[0], round(box[1] * shot.scale) - shot.origin[1]
        cut = shot.image.crop((left, top, left + round(box[2] * shot.scale), top + round(box[3] * shot.scale)))
        if whole:
            cut.thumbnail((1280, 1280))
        file = io.BytesIO()
        cut.convert("RGB").save(file, "JPEG", quality=85)
        return "data:image/jpeg;base64," + base64.b64encode(file.getvalue()).decode()

    def press(self, key):
        self._front()
        if key.strip().lower() in ("enter", "return"):
            self._ask_before_overwriting("enter", self._items())
        keys = [part.strip() for part in key.split("+")] if key != "+" else [key]
        focused = next((e for e in self._items() if e.focused), None)
        self._permit("keys", f"Press {key}", keys=tuple(keys), name=focused.name if focused else "", role=focused.role if focused else "")
        enter = key.strip().lower() in ("enter", "return")
        page = self._browser() if enter else None
        try:
            changed = self._touch(lambda: self.runtime.get_actuator().press_keys(keys))
        except ValueError as problem:
            raise Refused(str(problem)) from problem
        done = f"Pressed {key}." + ("" if changed else " Nothing on the screen changed, so it may not have done anything.")
        if enter:
            self._wait_for_page(page)
        return self._with_screen(done)

    def scroll(self, direction="down"):
        """Turn the mouse wheel over the middle of the window, or a bit further right if nothing moves."""
        window = self._front()
        before = self._items()
        left, top, width, height = window.box
        # About two thirds of what is visible, so that nothing in between is missed.
        turns = max(2, round(height * 0.65 / (100 * zoom(window))))
        for x in (left + width // 2, left + width * 3 // 4):
            act = functools.partial(self.runtime.get_actuator().scroll, "up" if direction == "up" else "down", turns, x, top + height // 2)
            if self._touch(act):
                break
        else:
            raise Refused(f"nothing moved. This is the {'top' if direction == 'up' else 'end'}, or this window doesn't scroll.")
        self.passed += [line for line in map(self._describe, before) if line.startswith("text: ")]
        return self._with_screen(f"Scrolled {direction}.")

    def news(self):
        return self._remember(lookup.news(), "news stories")

    def search(self, query):
        return self._remember(lookup.search(query), "search results")

    def read_page(self, address):
        return self._remember(lookup.read_page(address), "page")

    def download(self, link):
        """Save a file in Downloads. link is an address, or the name of a link on the screen."""
        link = link.strip()
        links = [e for e in self._items() if e.role == "link" and (e.value or "").startswith("http")] if self.runtime.windows.target() else []
        known = named(plain_name(link), links)  # first, because the name of a link can look like an address: "book.pdf"
        if not known and ADDRESS.match(link):
            address = link if "://" in link else "https://" + link
            self._check_address(address)
        else:
            found = known[0] if known else find_item(plain_name(link), links, self.goal)[0]
            if found is None:
                names = " | ".join(dict.fromkeys(e.name[:MOST_LINE] for e in links if lookup.FILE.search(urlsplit(e.value).path)))
                raise Refused("there is no such link on the screen. " + (f"These lead to files: {names}. " if names else "") + "Give the exact name of a link, or the address of the file.")
            address = found.value

        def allow(name):
            if (policy._PROGRAM.search(name) or policy._LOCAL_EXEC.search(name)) and not self._ask(f"Download {name}? It is a program."):
                raise Refused("the user does not want this program.")

        place = files.save(address, allow, self.runtime.stop.check)
        self.saved.append(place)
        happened = f"Downloaded {place.name} ({place.stat().st_size / 1e6:.1f} MB) from {urlsplit(address).netloc}. It is here: {place}"
        return self._with_screen(happened) if self.used_a_window else happened

    def attach(self, file):
        """Put a file into the chat, mail or form in front, where the cursor is."""
        found = files.find(file)
        if len(found) != 1:
            raise Refused(f"{f'several files fit: {chr(10).join(map(str, found[:MOST_NEW]))}' if found else 'there is no such file on this PC'}. Give the full path of the file.")
        place, window = found[0], self._front()
        box = next((e for e in self._items() if e.focused and e.role in ("textbox", "combobox")), None)
        if box is None:
            raise Refused("the cursor is in no text box. First click the message box of the right chat or mail.")
        # A website can send a file on as soon as it is there. One from this task is harmless.
        if place not in self.saved and not self._ask(f"Attach {place.name} in {window.title}?\n\n{place}"):
            raise Refused("the user does not want to attach this file.")
        hands = self.runtime.get_actuator()
        if chooses_a_file(window):  # it wants the path
            hands.press_keys(["ctrl", "a"])
            hands.type_text(str(place))
            self._touch(lambda: hands.press_keys(["enter"]))
            if self.runtime.windows.target() == window:
                raise Refused(f"I wrote the path of {place.name} in the window for choosing files, but it is still open.")
        elif not self._touch(lambda: hands.paste_file(place)):
            raise Refused(f"I pasted {place.name}, but nothing changed. This box may not take files. Look for a button to attach one.")
        self.attached = [*dict.fromkeys([*self.attached, place.name])]
        self.draft = (box.name, tidy(box.value))  # this chat, and not the box it searched in
        # Only believe what is on the screen. A picture often shows no name.
        if any(place.stem.lower() in f"{e.name} {e.value or ''}".lower() for e in self._items()):
            return self._with_screen(f"Attached {place.name}. It is not sent yet.")
        return self._with_screen(f"Gave {place.name} to the app, but its name is not on the screen. Check that it is really there before you send anything.")

    def read_aloud(self, lines, language):
        """Speak to the user. Every letter costs credits, so it never reads the same text twice."""
        if self.ahead:
            raise Refused("look at the screen first, and then do this as the first step.")
        lines = [lines] if isinstance(lines, str) else lines
        text = self.with_sources("\n".join(self._whole_lines(lines))).replace("(hidden)", "").strip()
        if not text:
            raise Refused("there is nothing to read. Give the lines to read.")
        if text in self.read_out:
            raise Refused("this was read aloud already. Go on with the rest of the task, or finish.")
        if sum(map(len, self.read_out)) >= MOST_LETTERS:
            raise Refused("this is enough for one task. Finish, and tell the user to ask again to hear more.")
        stop = self.runtime.stop
        try:
            left = speak(text, language, stopped=lambda: stop.stopped or stop.paused)
            interrupted = stop.paused
        except SpeakError as problem:
            raise Refused(f"the voice did not work. Tell the user: {problem}") from problem
        stop.wait()  # ends the task if the user stopped the voice
        self.read_out.append(text)
        happened = "Read it aloud to the user." + (
            " The user interrupted it, so they didn't hear everything." if interrupted else
            f" It was too long, so the last {left} letters were left out. Tell the user." if left else ""
        )
        return self._with_screen(happened) if self.used_a_window else happened

    def ask_user(self, question, options=()):
        answer = self.ask_open(question, options)
        self.runtime.stop.wait()
        return f"The user answered: {answer}" if answer else (
            "The user closed the question without an answer, so they don't want to go on. "
            "Call finish with worked = false."
        )

    def _whole_lines(self, lines):
        """The model sees only the start of a long line. Find the rest on the screen, so the user hears all of it."""
        items = self._items() if self.used_a_window else []
        roles = {item.role for item in items}
        for line in lines:
            role, _, rest = line.partition(": ")
            line = " ".join((rest if role in roles else line).split())
            if line.endswith("...") or MOST_NAME - 5 <= len(line) <= MOST_NAME:  # it was cut
                start = line.removesuffix("...").strip()
                texts = [PERSONAL.sub("(hidden)", " ".join(tidy(text or "").split())) for e in items for text in (e.name, e.value)]
                line = max((text for text in texts if start and text.startswith(start)), key=len, default=line)
            yield line

    # ---- sources ----

    def _remember(self, found, what):
        first = len(self.found) + 1
        self.found += found
        happened = f"Found {len(found)} {what}, numbered from [{first}]."
        return self._with_screen(happened) if self.used_a_window else happened

    def facts(self):
        """Everything looked up in this task, with numbers for the model to point to."""
        return "\n".join(f"[{n}] {f.source}: {f.text}" for n, f in enumerate(self.found, 1))

    def with_sources(self, text):
        """Swap [3] for the name of source 3, so the model can't make up a source."""

        def name(match):
            numbers = [int(n) for n in match[1].split(",")]
            if any(not 1 <= n <= len(self.found) for n in numbers):
                raise Refused(f"there is no source {match[0].strip()}. Use only numbers from what you found.")
            return " (" + "; ".join(dict.fromkeys(self.found[n - 1].source for n in numbers)) + ")"

        return NUMBER.sub(name, text) if self.found else text

    # ---- safety ----

    def _front(self):
        """The window in front. For a bank, the user decides once whether Munshi may look at it."""
        window = self.runtime.windows.target()
        if window is None:
            raise Refused("no window is open. Open the app you need first.")
        if BANK.search(f"{window.app} {window.title}"):
            if window.id not in self.bank_answers:
                self.bank_answers[window.id] = self._ask(
                    f"Let Munshi use {window.title}? What is on this page will be sent to Sarvam."
                )
            if not self.bank_answers[window.id]:
                raise Refused("the user does not want me to use this bank page.")
        self.used_a_window = True
        return window

    def _permit(self, deed, what, **about):
        """Ask the user before anything risky. localdive's rules decide what that is, from the name of
        the button, the text or the keys. Returns whether the user was asked."""
        about["name"] = about.get("name", "").replace("\u2019", "'")  # it only knows "Don't" with a straight one
        judged = policy.SafetyPolicy().judge(deed, window=self._front(), **about)
        if judged.forbidden:
            raise Refused(judged.reason)
        if not judged.confirmation_required or judged.reason == policy._UNSAVED:  # see risk_of
            return False
        if self.ahead:
            raise Refused("look at the screen first, and then do this as the first step.")
        question = f"{what}? {judged.reason}"
        if judged.reason == policy._SEND:
            question += self._what_is_sent()
        if not self._ask(question):
            raise Refused(
                "the user said no, so nothing was done. Don't try this again. Take a way that keeps their "
                "work, such as Cancel, or call finish with worked = false."
            )
        time.sleep(0.3)  # let the question disappear
        return True

    def _what_is_sent(self):
        """To whom, and what, for the question before sending. The names come from the screen now, never from
        the model or from an earlier step. If nobody can be seen there, it says so."""
        items, (box, text) = self._items(), self.draft
        ticked = [e.name for e in items if e.checked and e.role in ("checkbox", "listitem", "treeitem")]
        if ticked:
            names = "\n".join(f"- {name[:MOST_LINE]}" for name in ticked[:MOST_NAMES])
            more = f"\n- and {len(ticked) - MOST_NAMES} more" if len(ticked) > MOST_NAMES else ""
            to = f"TICKED ON THE SCREEN:\n{names}{more}\nThere may be more further down, so look at the list too."
        elif any(e.name == box and e.role in ("textbox", "combobox") for e in items):
            to = box
        else:
            to = "MUNSHI CAN'T TELL WHO GETS THIS. Look at the screen before you say yes."
        return "".join(f"\n\n{part}" for part in (to, text, "\n".join(f"File: {name}" for name in self.attached)) if part)

    def _touch(self, act):
        """Use the mouse or keyboard, then wait until the screen shows something new and has settled.
        Returns False when nothing changed. It compares what is on the screen, not every pixel,
        because a page with a video never stands still."""
        window, before = self._front(), self._sign()
        shot = self._capture()
        act()
        start = time.monotonic()
        changed, last = None, None
        while True:
            self.runtime.stop.check()
            time.sleep(0.1)
            now, passed = self._sign(), time.monotonic() - start
            if changed is None and now != before:
                changed = passed
            if changed is not None and (
                passed - changed > SETTLE_SECONDS or now == last and not only_lost_things(before, now)
            ):
                self.came_up = question_in(before, now)
                return True
            if changed is None and passed > 0.6 and difference(shot, self._capture(), window.box):
                return True  # only the picture is different, such as a line in a drawing
            if changed is None and passed > CHANGE_SECONDS:
                return False
            last = now

    def _capture(self):
        """The screen, for finding out whether something changed."""
        return without_flower(self.runtime.screen.capture())

    def _sign(self):
        """What is on the screen now, to compare with later."""
        window = self.runtime.windows.target()
        try:
            # The name of a tab and the numbers in a title change by themselves, as in "(3) Inbox".
            return window and (window.id, re.sub(r"\d+", "", window.title), [replace(e, id=0, name="" if e.role == "tab" else e.name) for e in self._items()])
        except Refused:
            return window and (window.id, window.title)

    def _ask_before_overwriting(self, item, screen):
        if item.strip().lower() in ("no", "cancel", "close"):
            return
        if any(warning in e.name.lower() for e in screen for warning in overwrite_warning()):
            if not self._ask("A file with this name already exists. Replace it?"):
                raise Refused("the user does not want to replace the existing file.")

    def _ask_before_calling(self, item):
        """localdive asks before sending, but not before ringing someone."""
        window = self._front()
        chat = any(word in f"{window.app} {window.title}".lower() for word in CHATS)
        if chat and re.search(r"\bcall\b", item, re.I) and not self._ask(f"{item}?"):
            raise Refused("the user does not want to call.")

    def _someone_elses_text(self, box):
        left = tidy(box.value)
        for text in self.written:
            left = left.replace(text, "")
        return bool(left.strip())

    # ---- the screen ----

    def _items(self):
        """What is in the front window."""
        window = self._front()
        for _ in range(4):  # some apps answer the first question with nothing
            found = self.runtime.get_elements().look(window)
            if found:
                break
            time.sleep(0.5)
        return [e for e in found if e.visible]

    def _ask(self, question):
        """Ask yes or no. The user moves the mouse to answer, which is not a sign to pause."""
        answer = self.ask(question)
        self.runtime.stop.wait()
        if self.changed():  # a yes to the old plan doesn't count for the new one
            raise Refused("the user gave new directions while the question was open, so nothing was done.")
        return answer

    def _with_screen(self, happened):
        """What happened, followed by what is on screen now."""
        try:
            window, items = self._front(), self._items()
        except Refused as reason:
            return f"{happened}\nSCREEN NOW: can't be read, because {reason}"
        if any(e.window == "menu" for e in items):
            happened += " A menu is open, and its items come first."
        lines = dict.fromkeys(self._describe(item) for item in items)
        lines.pop("", None)
        passed = [line for line in dict.fromkeys(self.passed) if line not in lines][-MOST_LEFT:]
        changed = self._what_changed(window, list(lines))
        if not happened.startswith("NOT DONE"):
            happened += changed
        names = {e.name.strip() for e in items if e.name.strip()}
        new = [e.name.strip()[:60] for e in items if self.told and self.told[0] == window.id and e.name.strip() not in self.told[1]]
        new = list(dict.fromkeys(new))
        if not self.more:
            self.told = (window.id, names)
        this = (window.pid, window.app)
        others = "".join(f"\n{app}\n{text}" for (pid, app), text in self.left.items() if (pid, app) != this)
        self.left[this] = "\n".join([line for line in lines if line.startswith("text: ")][:MOST_LEFT])
        screen = f"{happened}\nSCREEN NOW: {window.app} ({window.title})\n" + "\n".join(list(lines)[:200])
        further = [] if self.more else [name for name in self.runtime.get_elements().further(window) if not named(name, items)]
        if 0 < len(new) <= 15:
            screen += "\nNEW SINCE THE LAST STEP: " + " | ".join(new)
        if further:
            screen += "\nFURTHER DOWN OR UP (you can click these by name too): " + " | ".join(further)
        if passed:
            screen += "\nTEXT YOU HAVE SCROLLED PAST:\n" + "\n".join(passed)
        self.shown += screen
        return screen + (f"\nOTHER WINDOWS, as you left them:{others}" if others else "")

    def _what_changed(self, window, lines):
        """What this step brought, in a few words. It stays in the list of steps, so the model still knows
        later where a click led. "Clicked You." alone looked like a success, although it was the wrong page."""
        before, self.seen = self.seen, (window.id, lines)
        if before is None or before[0] != window.id:
            return "" if before is None else f" The window in front is now {window.app} ({window.title})."
        new = [line[:MOST_LINE] for line in lines if line not in before[1]]
        if not new:
            return " The list of items is the same as before."
        return f" New on the screen: {' | '.join(new[:MOST_NEW])}{f' and {len(new) - MOST_NEW} more' if len(new) > MOST_NEW else ''}."

    def _describe(self, item):
        name = PERSONAL.sub("(hidden)", " ".join(item.name.split())[:MOST_NAME])
        if item.role in ("textbox", "combobox"):
            if not name and not item.focused:
                return ""  # it can't be named, so it can't be used
            text = PERSONAL.sub("(hidden)", " ".join(tidy(item.value).split()))
            most = MOST_FOCUSED if item.focused else MOST_BOX
            text = text[:most] + ("..." if len(text) > most else "")
            whose = "text that is not yours" if self._someone_elses_text(item) else "your text"
            state = f"has {whose}: {text}" if text else "empty"
            return f"{item.role}: {name or 'no name'} [{state}{', cursor here' if item.focused else ''}]"
        if not name:
            return ""
        if item.role == "area":
            return f"area: {name} ({item.box[2]} x {item.box[3]})"
        state = "on" if item.checked else "chosen" if item.selected else ""
        if not item.enabled:
            state = "greyed out"
        return f"{item.role}: {name}" + (f" [{state}]" if state else "")
