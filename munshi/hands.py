"""Munshi's hands: localdive's mouse and keyboard, except that text is pasted.

localdive types one key at a time, and Notepad on Windows 11 loses or mixes up
letters when it does. In our test 0 of 15 lines came out right. Pasting got every
line right, including Hindi.
"""

import time

import win32clipboard
import win32con
from localdive.actions.input import PynputActuator
from localdive.api import Runtime
from localdive.safety.killswitch import KillSwitch

TEXT = win32con.CF_UNICODETEXT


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
        win32clipboard.SetClipboardData(TEXT, text)
    finally:
        win32clipboard.CloseClipboard()


class PastingHands(PynputActuator):
    """Clicks and presses keys like localdive, but pastes text instead of typing it."""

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


def make_runtime(config=None):
    """localdive with our hands. We will plug in Prism and 105B here later."""
    stop = KillSwitch()  # shared, so stopping localdive also stops our hands
    return Runtime(config or {}, stop=stop, actuator=PastingHands(stop=stop, cursor_speed=0.1))
