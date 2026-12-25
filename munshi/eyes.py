"""What localdive misses on screen: plain text, some text areas (such as Notepad's) and open menus.

All of it comes from Windows itself, through the list that screen readers use (UI Automation).
"""

import comtypes
import comtypes.client
from localdive.a11y.types import Element

comtypes.client.GetModule("UIAutomationCore.dll")
from comtypes.gen import UIAutomationClient as uia  # noqa: E402  (made by the line above)

ROLES = {
    uia.UIA_EditControlTypeId: "textbox",
    uia.UIA_DocumentControlTypeId: "textbox",
    uia.UIA_MenuItemControlTypeId: "menuitem",
    uia.UIA_TextControlTypeId: "text",
}
MOST_TEXT = 20_000  # characters


def missing_items(window, seen, page_only=False):
    """Items in this window that are not in seen, which is localdive's own list.

    page_only is for browsers: only the text of the page, because localdive finds the rest.
    """
    known = {(e.role, e.box) for e in seen}
    names = {e.name for e in seen}
    found = {}
    try:
        comtypes.CoInitialize()  # needed once in every thread, and harmless when repeated
        windows = comtypes.client.CreateObject(uia.CUIAutomation, interface=uia.IUIAutomation)
        # Fetch these details together with the list. One by one takes seconds on a big page.
        details = windows.CreateCacheRequest()
        for detail in (
            uia.UIA_NamePropertyId, uia.UIA_BoundingRectanglePropertyId, uia.UIA_IsEnabledPropertyId,
            uia.UIA_IsOffscreenPropertyId, uia.UIA_HasKeyboardFocusPropertyId,
        ):
            details.AddProperty(detail)
        details.AddPattern(uia.UIA_TextPatternId)
        top = windows.ElementFromHandle(window.id)
        for kind, role in ROLES.items():
            if page_only and role != "text":
                continue
            wanted = windows.CreatePropertyCondition(uia.UIA_ControlTypePropertyId, kind)
            controls = top.FindAllBuildCache(uia.TreeScope_Descendants, wanted, details)
            for number in range(controls.Length):
                control = controls.GetElement(number)
                place = control.CachedBoundingRectangle
                box = (place.left, place.top, place.right - place.left, place.bottom - place.top)
                name = control.CachedName or ""
                if control.CachedIsOffscreen or (role, box) in known:
                    continue
                if role == "text" and (not name.strip() or name in names):
                    continue  # empty, or only the label of a button we already have
                text = _text(control) if role == "textbox" else None
                if role == "textbox" and text is None:
                    continue  # nothing we can check, so nothing we should write in
                focused = bool(control.CachedHasKeyboardFocus)
                # Notepad has one text area per tab, all in the same place. Keep the one in use.
                if role != "text" and (role, box) in found and not focused:
                    continue
                key = (role, box, name) if role == "text" else (role, box)
                found[key] = Element(
                    -1, role, name or "Text area", text, box,
                    enabled=bool(control.CachedIsEnabled), focused=focused,
                )
    except comtypes.COMError:
        pass  # the window changed while we looked, so use what we have
    return list(found.values())


def _text(control):
    pattern = control.GetCachedPattern(uia.UIA_TextPatternId)
    if not pattern:
        return None
    return pattern.QueryInterface(uia.IUIAutomationTextPattern).DocumentRange.GetText(MOST_TEXT)
