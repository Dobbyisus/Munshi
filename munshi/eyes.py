"""Munshi's eyes: a quick reader for what is visible in a window.

It comes from the list that Windows keeps for screen readers (UI Automation). localdive reads
the whole list, and a chat app can have 20,000 items in it, nearly all of them out of sight.
We go through it level by level and leave out every branch that can't be seen. In our test
WhatsApp took 0.3 seconds instead of 16.

localdive uses this reader too, for its own looks before and after every click.
"""

import os
import re
import time
from ctypes.wintypes import POINT
from dataclasses import replace
from urllib.parse import unquote, urlsplit

import win32gui
import win32process
from localdive.a11y.base import clean_name, clip
from localdive.a11y.types import Element
from localdive.a11y.uia import UiaSource

from munshi.lookup import FILE

# Kinds that localdive leaves out, by Windows' own numbers.
TEXT, DOCUMENT, ROW = 50020, 50030, 50029  # ROW is a line in a table, or a chat in WhatsApp
AREAS = {50026, 50006, 50025}  # group, image and custom: a big empty one is a place to draw
BIG = 0.05  # an area is at least this share of its window
TEXT_PATTERN = 10014  # how Windows gives us the text inside a text area
NAME, PASSWORD, READ_ONLY, SCROLL_PATTERN = 30005, 30019, 30046, 10017
MOST_TEXT = 20_000  # characters
MOST_SECONDS = 5
CAN_SCROLL_TO = 30035
CONTROLS = {50000, 50002, 50005, 50007, 50013, 50019, 50024}  # button, checkbox, link, list item, radio, tab, tree item
CLICKABLE = CONTROLS | {50003, 50004, 50011, 50031}  # and drop-down list, text box, menu item, split button
MOST_PARENTS = 15
TAB_MEMORY = re.compile(r" - [^-]+[-–:] ?[\d.,]+\s?[KMG]B$")  # some browsers show how much memory a tab uses
FURTHER_SECONDS, MOST_FURTHER = 0.3, 40


def open_menus(window):
    """Windows draws open menus and lists of choices as small windows of their own, above the app."""
    found = []

    def look(handle, _):
        if handle == window.id:
            return False  # the rest is behind the app
        if win32gui.IsWindowVisible(handle):
            classic = win32gui.GetClassName(handle) == "#32768"
            same_app = win32process.GetWindowThreadProcessId(handle)[1] == window.pid
            if win32gui.GetWindow(handle, 4) == window.id or (classic and same_app):  # 4 asks for its owner
                left, top, right, bottom = win32gui.GetWindowRect(handle)
                if right - left > 20 and bottom - top > 20:
                    found.append(replace(window, id=handle, box=(left, top, right - left, bottom - top)))
        return True

    try:
        win32gui.EnumWindows(look, None)
    except win32gui.error:
        pass  # it says this when we stop early
    return found


class QuickEyes(UiaSource):
    def look(self, window):
        """Everything visible in the window, also plain text."""
        return self._worker.submit(self._all, window).result()

    def further(self, window):
        """Names of items that are out of sight, but can be scrolled to."""
        return self._worker.submit(self._out_of_sight, window).result()

    def bring_into_view(self, window, name):
        """Scroll to an item that is further down or up. True if there was one with this name."""
        return self._worker.submit(self._scroll_to, window, name).result()

    def covering(self, item):
        """The name of what is on top of this item, or "" when a click would really reach it."""
        return self._worker.submit(self._on_top_of, item).result()

    def _on_top_of(self, item):
        """A list or a question inside a page covers the buttons behind it, but Windows still lists those as
        visible. A click on one of them once ticked a person in the list in front, so ask what is there."""
        x, y = item.center
        try:
            hit = node = self._automation.ElementFromPoint(POINT(x, y))
            if hit.CurrentProcessId == os.getpid():
                return ""  # our own flower, and clicks go through that
            walker, top = self._automation.RawViewWalker, ""
            for _ in range(MOST_PARENTS):
                if not node:
                    break
                name = clean_name(node.CurrentName)
                if name == item.name:
                    return ""  # the item itself, or a part of it
                if not top and name and node.CurrentControlType in CLICKABLE:
                    top = name
                node = walker.GetParentElement(node)
            # Some apps only name the big part that the item is in.
            if hit.FindFirst(4, self._automation.CreatePropertyConditionEx(NAME, item.name[:60], 2)):  # 2 is a part of the name
                return ""
            return top
        except Exception:
            return ""  # we can't tell, so do as before

    def _read(self, window, budget):
        """localdive calls this for its own looks. It needs the controls, not the plain text."""
        return [e for e in self._all(window) if e.role not in ("text", "area")], ""

    def _all(self, window):
        """The items of an open menu, if there is one, and then those of the window itself."""
        menus = [replace(e, window="menu") for menu in open_menus(window) for e in self._visible(menu)]
        known = {(e.role, e.box, e.name) for e in menus}
        return menus + [e for e in self._visible(window) if (e.role, e.box, e.name) not in known]

    def _out_of_sight(self, window):
        details = self._cache_request()
        details.AddProperty(CAN_SCROLL_TO)
        names = {}
        waiting = [self._automation.ElementFromHandleBuildCache(window.id, details)]
        end = time.monotonic() + FURTHER_SECONDS  # a chat has thousands, so stop early
        while waiting and time.monotonic() < end and len(names) < MOST_FURTHER:
            try:
                children = self._children(waiting.pop(0), details)
            except Exception:
                continue
            for item in children:
                try:
                    name = clean_name(item.CachedName)
                    if item.CachedIsOffscreen and name and item.CachedControlType in CONTROLS:
                        if item.GetCachedPropertyValue(CAN_SCROLL_TO):
                            names[name] = None
                except Exception:
                    continue
            waiting += children
        return list(names)

    def _scroll_to(self, window, name):
        top = self._automation.ElementFromHandle(window.id)
        for how in (1, 3):  # the exact name, then as a part of the name. Both ignore big and small letters
            wanted = self._automation.CreatePropertyConditionEx(NAME, name, how)
            found = top.FindAll(4, wanted)  # 4 means everything in the window
            for number in range(min(found.Length, 20)):
                item = found.GetElement(number)
                if not item.CurrentIsOffscreen:
                    continue
                try:
                    pattern = item.GetCurrentPattern(SCROLL_PATTERN)
                    if pattern:
                        pattern.QueryInterface(self._definitions.IUIAutomationScrollItemPattern).ScrollIntoView()
                        return True
                except Exception:
                    continue
        return False

    def _visible(self, window):
        details = self._cache_request()  # fetch the details together with the items
        details.AddPattern(TEXT_PATTERN)
        details.AddProperty(READ_ONLY)
        details.AddProperty(PASSWORD)
        found = {}
        # (item, the part of the screen it can be seen in, whether it is in the title bar)
        waiting = [(self._automation.ElementFromHandleBuildCache(window.id, details), window.box, False)]
        end = time.monotonic() + MOST_SECONDS
        while waiting and time.monotonic() < end:
            parent, area, title_bar = waiting.pop()
            try:
                children = self._children(parent, details)
            except Exception:
                continue  # it disappeared while we looked
            if not children:
                place = self._drawing_area(parent, area, window)
                if place:
                    found[("area", place.box, place.name)] = place
            inside = []
            for item in children:
                try:
                    box = self._box(item)
                    has_size = box[2] > 0 and box[3] > 0
                    seen = clip(box, area)
                    if has_size and not (seen[2] and seen[3]):
                        seen = clip(box, window.box)  # an open menu lies outside the item it belongs to
                    if has_size and (item.CachedIsOffscreen or not (seen[2] and seen[3])):
                        continue  # out of sight, and so is everything in it
                    in_title_bar = title_bar or self._is_title_bar(item)
                    element = self._describe(item, len(found), box, seen if has_size else area, title_bar)
                except Exception:
                    continue
                inside.append((item, seen if has_size else area, in_title_bar))
                if element:
                    # Some apps list everything twice. Notepad has one text area per tab, all in
                    # the same place, so keep the one in use.
                    key = (element.role, box, "" if element.role == "textbox" else element.name)
                    if key not in found or element.focused:
                        found[key] = element
            waiting += reversed(inside)  # so that we read from top to bottom
        return list(found.values())

    def _drawing_area(self, item, seen, window):
        """A big item with nothing in it is a place to draw or drag, such as the canvas in Paint."""
        big = seen[2] * seen[3] >= BIG * window.box[2] * window.box[3]
        if not big or item.CachedControlType not in AREAS:
            return None
        return Element(-1, "area", clean_name(item.CachedName) or "Empty area", None, seen)

    def _describe(self, item, number, box, area, title_bar):
        """Turn one of Windows' items into localdive's kind of element, or None to leave it out."""
        kind, name = item.CachedControlType, clean_name(item.CachedName)
        if not (box[2] > 0 and box[3] > 0):
            return None
        if kind == TEXT or kind == ROW:
            role = "text" if kind == TEXT else "listitem"
            enabled = bool(item.CachedIsEnabled)
            whole = str(item.CachedName or "")[:MOST_TEXT].strip()  # the name is cut after 120 letters
            return Element(number, role, name, whole if len(whole) > len(name) else None, box, enabled=enabled) if name else None
        if kind == DOCUMENT:
            if item.GetCachedPropertyValueEx(READ_ONLY, True) is True:
                # A web page. What is on it has items of its own, but a PDF is one that can be downloaded.
                address = str(self._property(item, "UIA_ValueValuePropertyId") or "")
                path = urlsplit(address).path
                if address.startswith("http") and FILE.search(path):
                    return Element(number, "link", f"The file that is open here: {unquote(path).split('/')[-1]}", address, box)
                return None
            text = _text(item)
            if text is None:
                return None  # nothing we can check, so nothing we should write in
            focused = bool(item.CachedHasKeyboardFocus)
            return Element(number, "textbox", name or "Text area", text, box, focused=focused)
        element = self._element(item, number, box, area, in_title_bar=title_bar)
        if element and item.GetCachedPropertyValueEx(PASSWORD, True) is True:
            return replace(element, value="")  # never read a password
        if element and element.role == "textbox" and not element.value:
            # Some boxes only give their text this way.
            element = replace(element, value=_text(item) or element.value)
        if element and element.role == "textbox" and only_a_hint(element.value, name):
            element = replace(element, value="")
        if element and element.role == "tab":
            element = replace(element, name=TAB_MEMORY.sub("", element.name))
        if element and element.role == "link":  # where it leads
            element = replace(element, value=self._property(item, "UIA_ValueValuePropertyId") or None)
        if element and element.role == "button":  # some buttons stay on, such as a tool in Paint
            on = self._property(item, "UIA_ToggleToggleStatePropertyId", ignore_default=True)
            element = replace(element, checked=on == 1)
        return element


def only_a_hint(value, name):
    """An empty box in WhatsApp gives its own hint, "Search or start a new chat", as if it were text.
    Then Munshi thought that the user had written it, and left the box alone."""
    value, name = " ".join((value or "").split()).lower(), name.lower()
    return bool(value) and (value == name or len(value.split()) > 1 and name.startswith(value))


def _text(item):
    from comtypes.gen import UIAutomationClient as uia  # localdive makes this when it starts

    pattern = item.GetCachedPattern(TEXT_PATTERN)
    if not pattern:
        return None
    return pattern.QueryInterface(uia.IUIAutomationTextPattern).DocumentRange.GetText(MOST_TEXT)
