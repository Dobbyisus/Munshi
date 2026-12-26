"""Find and open any app that is in the Start menu, on any Windows 10 or 11 PC.

The list comes from Windows itself, so it is right for every PC and every language.
Asking Windows for the whole list is an idea from ZeroDive (MIT licence):
https://github.com/ZeroTheGOAT/zero-dive
"""

import functools
import re
import subprocess

import pythoncom
import win32com.client
from localdive.safety.policy import press_risk

from munshi.sarvam import rank

SURE = 0.8  # below this we open nothing, and offer the closest names instead. In our tests,
# wrong picks scored 0.68 or less
MOST = 250  # Prism takes at most 255 options at a time
CLOSEST = 5  # names to offer when we aren't sure
NOT_APPS = re.compile(r"^https?:|\.(html?|txt|pdf|chm|rtf)$", re.I)  # websites and manuals
ALL_APPS = "shell:AppsFolder"  # Windows' own folder of everything in the Start menu


@functools.cache  # reading the list takes about a second, so do it once
def installed_apps():
    """Return {name: id} for every app in the Start menu."""
    pythoncom.CoInitialize()  # needed once in every thread, and harmless when repeated
    folder = win32com.client.Dispatch("Shell.Application").NameSpace(ALL_APPS)
    return real_apps([(item.Name, item.Path) for item in folder.Items()])


def real_apps(entries):
    """Leave out websites, manuals, and anything that installs or removes something."""
    apps = {}
    for name, app_id in entries:
        if not NOT_APPS.search(app_id) and not press_risk(name):
            apps.setdefault(name, app_id)  # when a name is there twice, keep the first
    return apps


def words(name):
    return re.findall(r"\w+", name.lower())


def find_app(wanted, names):
    """Return (name, []), or (None, the closest names) when we can't be sure."""
    names = list(names)
    looking = [word for word in words(wanted) if word != "app"]
    for name in names:
        if words(name) == looking:
            return name, []

    # Not an exact name, so Prism compares the meaning. It knows that "gallery" can be Photos,
    # and it works across languages.
    while len(names) > MOST:  # too many for one question, so first find the best of each part
        parts = [names[start : start + MOST] for start in range(0, len(names), MOST)]
        names = [name for part in parts for name, _ in best_of(wanted, part)[:CLOSEST]]
    ranking = best_of(wanted, names)
    if ranking and ranking[0][1] >= SURE:
        return ranking[0][0], []
    return None, [name for name, _ in ranking[:CLOSEST]]


def best_of(wanted, names):
    """Return (name, probability) pairs, best first. Empty when nothing fits."""
    ranking = rank("Which installed app does the user mean?", [*names, "none of these"], wanted)
    if ranking[0][0] == len(names) and ranking[0][1] >= SURE:
        return []  # Prism is sure that none of them is meant
    return [(names[number], probability) for number, probability in ranking if number < len(names)]


def start(app_id):
    """Open an app the way the Start menu does."""
    subprocess.Popen(["explorer.exe", f"{ALL_APPS}\\{app_id}"])


def is_window_of(window, name):
    """Apps put their name at the end of the title, such as "Letter - Word"."""
    title, name = window.title.strip().lower(), name.lower()
    return name in (title, window.app.lower()) or bool(re.search(rf"[-–—|] {re.escape(name)}$", title))
