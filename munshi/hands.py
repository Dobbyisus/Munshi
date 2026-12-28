"""Munshi's hands: localdive's mouse and keyboard, except that text is pasted.

localdive types one key at a time, and Notepad on Windows 11 loses or mixes up
letters when it does. In our test 0 of 15 lines came out right. Pasting got every
line right, including Hindi.
"""

import ctypes
import struct
import time

import win32clipboard
import win32con
from localdive.actions.input import PynputActuator
from localdive.api import Runtime
from localdive.safety.killswitch import KillSwitch

from munshi.eyes import QuickEyes

TEXT = win32con.CF_UNICODETEXT
STRIDE = 10  # pixels between two mouse positions while dragging. Faster than this, websites miss some
STEP = 0.008  # seconds between them
CATCH_UP = 8  # small moves at the end of a line
PAUSE = 0.08  # seconds, so that apps notice where a line starts and ends


def _open_clipboard():
    """Only one app can use the clipboard at a time, so wait briefly for our turn."""
    for _ in range(20):
        try:
            win32clipboard.OpenClipboard()
            return
        except win32clipboard.error:
            time.sleep(0.05)
    raise RuntimeError("Another app is using the clipboard, so nothing was written.")


def read_clipboard():
    """Return the copied text, or None when there is no text."""
    _open_clipboard()
    try:
        if win32clipboard.IsClipboardFormatAvailable(TEXT):
            return win32clipboard.GetClipboardData(TEXT)
        return None
    finally:
        win32clipboard.CloseClipboard()


def write_clipboard(text):
    _open_clipboard()
    try:
        win32clipboard.EmptyClipboard()
        # Not SetClipboardData: it takes a text such as "956" for the number of something in memory.
        win32clipboard.SetClipboardText(text, TEXT)
    finally:
        win32clipboard.CloseClipboard()


def slide(x, y):
    """Move the mouse the way a real one does. localdive only puts the pointer somewhere else, and
    apps don't see that as a movement: in Paint every line became a dot, and clicks in Notepad's
    menus did nothing."""
    user32 = ctypes.windll.user32
    left, top, width, height = (user32.GetSystemMetrics(n) for n in (76, 77, 78, 79))  # all screens
    moved, on_all_screens, absolute = 0x1, 0x4000, 0x8000
    across = round((x - left) * 65535 / (width - 1))  # Windows counts from 0 to 65535 here
    down = round((y - top) * 65535 / (height - 1))
    user32.mouse_event(moved | on_all_screens | absolute, across, down, 0, 0)


class PastingHands(PynputActuator):
    """Clicks and presses keys like localdive, but pastes text instead of typing it, and really
    moves the mouse."""

    def __init__(self, **settings):
        super().__init__(**settings)
        self.backend.move_to = slide

    def click(self, x, y, button="left", double=False):
        """Menus in newer Windows apps ignore a click unless the mouse has moved just before it. In
        our test "Save as" worked 0 of 3 times without this small move, and 3 of 3 with it."""
        self.move(x, y)
        for place in (x + 2, x):
            self._send(slide, place, y)
            time.sleep(0.03)
        super().click(x, y, button, double)

    def type_text(self, text):
        before = read_clipboard()
        # Windows apps expect \r\n at the end of a line.
        write_clipboard(text.replace("\r\n", "\n").replace("\n", "\r\n"))
        try:
            self.press_keys(["ctrl", "v"])
            time.sleep(0.3)  # the app needs a moment to read the clipboard
        finally:
            # Give the user back the text they had copied. A copied picture or file is lost.
            if before is not None:
                write_clipboard(before)


    def paste_file(self, path):
        """Copy a file as Explorer does, and paste it. Chats and mail then attach it."""
        before = read_clipboard()
        _open_clipboard()
        try:
            win32clipboard.EmptyClipboard()
            start = struct.pack("Iiiii", 20, 0, 0, 0, 1)  # the list of files begins after 20 bytes, in Windows' own letters
            win32clipboard.SetClipboardData(win32con.CF_HDROP, start + f"{path}\0\0".encode("utf-16-le"))
        finally:
            win32clipboard.CloseClipboard()
        try:
            self.press_keys(["ctrl", "v"])
            time.sleep(1)  # the app needs a moment to fetch the file
        finally:
            if before is not None:
                write_clipboard(before)

    def trace(self, points):
        """Hold the mouse button down and move through the points, as when drawing a line."""
        self.move(*points[0])
        with self._holding(self.backend.mouse_down, self.backend.mouse_up, "left", 1):
            time.sleep(PAUSE)
            for (x1, y1), (x2, y2) in zip(points, points[1:]):
                steps = max(1, round(max(abs(x2 - x1), abs(y2 - y1)) / STRIDE))
                for step in range(1, steps + 1):
                    self._check_while_pressed()  # so that Escape also stops a drawing
                    place = (round(x1 + (x2 - x1) * step / steps), round(y1 + (y2 - y1) * step / steps))
                    self._send(slide, *place)
                    self.pointer = place
                    time.sleep(STEP)
            # Some apps smooth a line, so their pen trails behind the mouse. Moving on the spot for
            # a moment lets it catch up, or the end of the line is missing.
            x, y = points[-1]
            for n in range(CATCH_UP):
                self._send(slide, x + n % 2, y)
                time.sleep(0.016)
        time.sleep(PAUSE / 2)


def make_runtime(config=None):
    """localdive with our eyes and hands."""
    stop = KillSwitch()  # shared, so stopping localdive also stops our hands
    hands = PastingHands(stop=stop, cursor_speed=0.1)
    return Runtime(config or {}, stop=stop, actuator=hands, elements=QuickEyes())
