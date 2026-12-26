"""The tools Munshi can use on the computer, and the safety rules around them.

The model only asks for a tool. This code decides whether it may run, runs it, and
reports what really happened.
"""

import ctypes
import functools
import re
import time

from localdive import api
from localdive.perception.change import wait_until_still
from localdive.safety import policy

from munshi import apps, lookup
from munshi.choose import find_item
from munshi.eyes import missing_items, page_area
from munshi.hands import make_runtime

BROWSERS = ("brave", "chrome", "edge", "firefox", "opera")
ONE_LINE = 54  # a box lower than this holds one line. In pixels, before the screen's zoom
OPEN_SECONDS = 20  # how long an app may take to show its window
LOAD_SECONDS = 4  # how long to wait for its content after that
PRIVATE = ("whatsapp", "telegram", "signal", "messenger", "outlook", "mail", "bank")
BLOCKED = (policy._PAY, policy._DELETE, policy._INSTALL, policy._QUIT)  # localdive's reasons
NUMBER = re.compile(r"\s*\[(\d+(?:\s*,\s*\d+)*)\]")  # how the model points to a source, such as [3] or [3, 8]
MOST_LEFT = 30  # lines of text to remember from each window
KEYS = ["enter", "tab", "escape", "page_down", "page_up", "ctrl+n", "ctrl+t", "ctrl+s", "ctrl+f"]


PERSONAL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\+?\d[\d ()-]{8,}\d")  # emails, phone and card numbers


class Refused(Exception):
    """The tool may not run, or could not. The message tells the model why."""


def ask_yes_no(question):
    """Show a question on screen. "No" is the default, and closing it means no."""
    yes_no, warning, no_is_default, on_top, yes = 0x4, 0x30, 0x100, 0x40000, 6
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


def inside(item, area):
    """Whether the middle of an item is in an area of the screen."""
    (x, y), (left, top, right, bottom) = item.center, area
    return left <= x <= right and top <= y <= bottom


def plain_name(item):
    """The model sometimes copies the whole line, like "button: Save [greyed out]"."""
    return re.sub(r"^(button|link|menuitem|listitem|textbox|tab): |\s*\[[^\]]*\]$", "", item.strip())


class Computer:
    def __init__(self, goal, ask=ask_yes_no):
        self.goal = goal
        self.ask = ask
        self.opened = set()  # programs Munshi opened for this task
        self.opened_windows = set()  # and their windows
        self.written = []  # texts Munshi wrote in this task
        self.scores = []  # Prism's probabilities, for the side panel
        self.found = []  # what was looked up in this task. Number 1 is the first
        self.left = {}  # the text we last saw in each window, so it isn't lost in the next app
        self.last_look = ""  # what read_screen returned the last time
        self.runtime = make_runtime()
        api.use_runtime(self.runtime)

    def use(self, name, arguments):
        """Run one tool and return what happened, in words."""
        tool = {
            "open": self.open,
            "read_screen": self.read_screen,
            "click": self.click,
            "write": self.write,
            "press": self.press,
            "news": self.news,
            "search": self.search,
            "read_page": self.read_page,
            "ask_user": self.ask_user,
        }.get(name)
        if tool is None:
            return f"There is no tool called {name}."
        try:
            return tool(**arguments)
        except (Refused, lookup.LookupFailed) as reason:
            happened = f"NOT DONE: {reason}"
            # Show the screen after a failure too, or the model thinks that nothing is open.
            return self._with_screen(happened) if self.opened else happened
        except TypeError:
            return "NOT DONE: wrong or missing arguments for this tool."

    # ---- the tools ----

    def open(self, name):
        website = re.match(r"(https?://)?[\w-]+(\.[\w-]+)+(/\S*)?$", name.strip())
        if website:
            address = name.strip() if website[1] else "https://" + name.strip()
            result = self._act(api.open, address)
        else:
            result = self._open_app(name.strip())
        window = self.runtime.windows.target()
        if window is None:
            raise Refused("nothing came to the front.")
        self._check_private(window)
        self._remember_window(window)
        return self._with_screen(result)

    def _open_app(self, wanted):
        """Bring an app to the front, or start it. This is the same for every app."""
        if policy.press_risk(wanted):
            raise Refused("I can open apps, but not install or remove them.")
        name, closest = apps.find_app(wanted, apps.installed_apps())
        if name is None:
            near = f" The closest are: {', '.join(closest)}." if closest else ""
            raise Refused(
                f"I can't tell which app {wanted!r} is, or it isn't installed.{near} "
                "Use one of these exact names only if it is what the user wants."
            )
        self._check_private_name(name)
        windows = self.runtime.windows
        for window in windows.windows():
            if apps.is_window_of(window, name) and windows.activate(window):
                return f"{name} was already open, and is in front now."

        before = {window.id for window in windows.windows()}
        apps.start(apps.installed_apps()[name])
        end = time.monotonic() + OPEN_SECONDS
        while time.monotonic() < end:
            self.runtime.stop.check()
            time.sleep(0.2)
            # Look at every window, because Windows sometimes opens a new one behind the others.
            new = [w for w in windows.windows() if w.id not in before]
            window = next((w for w in new if apps.is_window_of(w, name)), new[0] if new else None)
            if window and windows.activate(window):
                wait_until_still(self.runtime.screen.capture, timeout_s=3, box=window.box)
                self._remember_window(window)
                self._wait_for_content()
                return f"{name} is open."
        raise Refused(f"I started {name}, but I can't see its window.")

    def _wait_for_content(self):
        """Many apps show an empty window first. Wait until what is in it stops changing."""
        end = time.monotonic() + LOAD_SECONDS
        last = None
        while time.monotonic() < end:
            now = [(e.role, e.name) for e in self._items()]
            if now and now == last:
                return
            last = now
            time.sleep(0.4)

    def read_screen(self):
        screen = self._with_screen("Here is the screen.")
        end = time.monotonic() + LOAD_SECONDS
        # The model looks again when something is missing, so give a slow app time to show it.
        while screen == self.last_look and time.monotonic() < end:
            time.sleep(0.5)
            screen = self._with_screen("Here is the screen.")
        self.last_look = screen
        return screen

    def click(self, items):
        done = []
        for item in [items] if isinstance(items, str) else items:
            try:
                done.append(self._click_one(item, exact=bool(done)))
            except Refused as reason:
                if not done:
                    raise
                # Say exactly how far we got, so the model doesn't click the first ones again.
                done.append(f"Stopped before {item!r}: {reason}")
                break
        if not done:
            raise Refused("name at least one item to click.")
        return self._with_screen(" ".join(done))

    def _click_one(self, item, exact):
        """exact is for the later clicks of a list. The screen may have changed, so don't guess."""
        item = plain_name(item)
        items = [e for e in self._items() if e.name.strip() and e.role != "text"]
        same_name = [e for e in items if e.name.strip().lower() == item.strip().lower()]
        if same_name and not any(e.enabled for e in same_name):
            raise Refused(f"{item!r} is greyed out, so it can't be clicked now.")
        if exact and not same_name:
            raise Refused(f"there is no {item!r} on the screen now.")
        found, probability = find_item(item, [e for e in items if e.enabled], self.goal)
        self.scores.append(probability)
        if found is None:
            raise Refused(
                f"I am not sure which item is {item!r}. Use the exact name of an item on the screen."
            )
        self._ask_before_overwriting(found.name)
        x, y = found.center
        done = self._act(api.click, x=x, y=y)
        if found.name.strip().lower() != item.strip().lower():
            done += f" It was the closest match for {item!r}, with probability {probability:.2f}."
        return done

    def write(self, text, box="", replace=False):
        text = self.with_sources(text)
        boxes = [e for e in self._items() if e.role in ("textbox", "combobox") and e.enabled]
        if box:
            found, _ = find_item(plain_name(box), boxes, self.goal)
        else:
            focused = [e for e in boxes if e.focused]
            found = focused[0] if focused else boxes[0] if len(boxes) == 1 else None
        if found is None:
            raise Refused("I don't know which text box to use. Name one that is on the screen.")

        if tidy(text) in self.written and tidy(text) in tidy(found.value):
            return self._with_screen("That text is already there, so I didn't write it again.")
        if self._someone_elses_text(found):
            one_line = "\n" not in tidy(found.value) and len(found.value) <= 260
            if not (replace and one_line and found.box[3] < ONE_LINE * zoom(self._front())):
                raise Refused(
                    "that box already has text I didn't write, so I left it alone. Open a new, "
                    "empty one, for example with ctrl+n. For a short field such as a file name, "
                    "use replace."
                )
        if not found.focused:
            x, y = found.center
            self._act(api.click, x=x, y=y)
        if replace:
            self.runtime.get_actuator().press_keys(["ctrl", "a"])
        self._act(api.type_text, text)

        self.written.append(tidy(text))
        time.sleep(0.3)
        # localdive once said "done" when the text was wrong, so compare it ourselves.
        if not any(tidy(text) in tidy(e.value) for e in self._items() if e.value):
            raise Refused("I wrote it, but the text on screen is not the same. Look before going on.")
        return self._with_screen("Written, and checked word for word.")

    def press(self, key):
        if key not in KEYS:
            raise Refused(f"only these keys are allowed: {', '.join(KEYS)}.")
        self._front()
        if key == "enter":
            self._ask_before_overwriting("enter")
        return self._with_screen(self._act(api.press_keys, key.split("+")))

    def news(self):
        return self._remember(lookup.news(), "news stories")

    def search(self, query):
        return self._remember(lookup.search(query), "search results")

    def read_page(self, address):
        return self._remember(lookup.read_page(address), "page")

    def ask_user(self, question):
        return "The user said yes." if self.ask(question) else "The user said no."

    # ---- sources ----

    def _remember(self, found, what):
        first = len(self.found) + 1
        self.found += found
        happened = f"Found {len(found)} {what}, numbered from [{first}]."
        return self._with_screen(happened) if self.opened else happened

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
        """The front window, but only if Munshi opened that program for this task."""
        window = self.runtime.windows.target()
        if window is None or not (window.pid in self.opened or window.id in self.opened_windows):
            raise Refused("the window in front is not one I opened. Open the app you need first.")
        self._check_private(window)
        self._remember_window(window)  # Store apps change their program number while they start
        return window

    def _remember_window(self, window):
        self.opened.add(window.pid)
        self.opened_windows.add(window.id)

    def _check_private(self, window):
        self._check_private_name(f"{window.app} {window.title}")

    def _check_private_name(self, name):
        if any(word in name.lower() for word in PRIVATE):
            raise Refused("this is a private app, and I can't work in those yet.")

    def _allow(self, question):
        """localdive calls this before anything risky. Some things are never allowed."""
        if any(reason in question for reason in BLOCKED):
            self.blocked = True
            return False
        return self.ask(question)

    def _act(self, action, *arguments, **named):
        """Do something with localdive, asking first where its rules say so."""
        self.blocked = False
        with api._with_task_confirmer(self._allow):
            result = action(*arguments, **named)
        if self.blocked:
            raise Refused("paying, deleting, installing and shutting down are never allowed.")
        if not result["ok"]:
            raise Refused(result.get("error") or "it did not work.")
        return result.get("summary", "Done.")

    def _ask_before_overwriting(self, item):
        if item.strip().lower() in ("no", "cancel", "close"):
            return
        if any(warning in e.name.lower() for e in self._items() for warning in overwrite_warning()):
            if not self.ask("A file with this name already exists. Replace it?"):
                raise Refused("the user does not want to replace the existing file.")

    def _someone_elses_text(self, box):
        left = tidy(box.value)
        for text in self.written:
            left = left.replace(text, "")
        return bool(left.strip())

    # ---- the screen ----

    def _items(self):
        """What is in the front window. Browser tabs and bookmarks are left out."""
        window = self._front()
        for _ in range(3):  # some apps answer the first question with nothing
            found = self.runtime.get_elements().snapshot(
                max_elements=600, timeout_s=5, window=window
            ).elements
            if found:
                break
            time.sleep(0.7)
        browser = any(name in window.app.lower() for name in BROWSERS)
        found = [*found, *missing_items(window, found, page_only=browser)]
        if browser:
            page = page_area(window)
            if page is None:
                raise Refused("I can't tell the page from the browser's tabs, so I didn't read it.")
            found = [e for e in found if inside(e, page)]
        return [e for e in found if e.visible]

    def _with_screen(self, happened):
        """What happened, followed by what is on screen now."""
        try:
            window, items = self._front(), self._items()
        except Refused as reason:
            return f"{happened}\nSCREEN NOW: can't be read, because {reason}"
        lines = dict.fromkeys(self._describe(item) for item in items)
        lines.pop("", None)
        this = (window.pid, window.app)
        others = "".join(f"\n{app}\n{text}" for (pid, app), text in self.left.items() if (pid, app) != this)
        self.left[this] = "\n".join([line for line in lines if line.startswith("text: ")][:MOST_LEFT])
        title = "" if any(b in window.app.lower() for b in BROWSERS) else f" ({window.title})"
        screen = f"{happened}\nSCREEN NOW: {window.app}{title}\n" + "\n".join(list(lines)[:200])
        return screen + (f"\nOTHER WINDOWS, as you left them:{others}" if others else "")

    def _describe(self, item):
        name = PERSONAL.sub("(hidden)", " ".join(item.name.split())[:120])
        if item.role in ("textbox", "combobox"):
            if self._someone_elses_text(item):
                state = "has text that is not mine"
            else:
                state = "has my text" if tidy(item.value) else "empty"
            return f"{item.role}: {name or 'no name'} [{state}{', cursor here' if item.focused else ''}]"
        if not name:
            return ""
        state = "on" if item.checked else "chosen" if item.selected else ""
        if not item.enabled:
            state = "greyed out"
        return f"{item.role}: {name}" + (f" [{state}]" if state else "")
