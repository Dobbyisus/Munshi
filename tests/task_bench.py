"""Run Munshi on many everyday tasks and count how many really work.

The result of every task is checked by code, never by a model: the address in the browser, the
number on the calculator, the file on the disk. It uses the mouse and keyboard for about 5
minutes, starts by itself 20 seconds after a warning, and says no to every question Munshi asks,
except about throwing away an unsaved drawing. So save your own work in Paint first.
Press Escape twice to stop it. Run it from the project folder:

    .venv\\Scripts\\python -m tests.task_bench                   (all tasks)
    .venv\\Scripts\\python -m tests.task_bench calc repo         (only these)
    .venv\\Scripts\\python -m tests.task_bench --times 3         (three times each)
"""

import argparse
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import time
import winreg
from pathlib import Path

from munshi import agent, tools

DOWNLOADS = Path.home() / "Downloads"
NEWS = ("BBC Hindi", "NDTV Khabar", "The Hindu")
SAVED = Path(winreg.ExpandEnvironmentStrings(winreg.QueryValueEx(winreg.OpenKey(
    winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"), "Personal")[0])) / "munshi-bench.txt"
FOLDER = SAVED.with_name("munshi-bench-folder")
VERSION = [winreg.QueryValueEx(winreg.OpenKey(  # such as 25H2, or the build number
    winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"), name)[0].lower() for name in ("DisplayVersion", "CurrentBuild")]


class Desk:
    """What is really on the screen after a task."""

    def __init__(self, runtime):
        self.runtime = runtime

    def items(self, app):
        """The items in the frontmost window of an app."""
        for window in self.runtime.windows.windows():
            if app.lower() in f"{window.app} {window.title}".lower() and window.title != "Munshi":
                return self.runtime.get_elements().look(window)
        return []

    def shows(self, app, *names):
        shown = " | ".join(e.name.lower() for e in self.items(app))
        return all(name.lower() in shown for name in names)

    def notepad(self):
        """The lines in Notepad's open tab."""
        texts = [e.value or "" for e in self.items("notepad") if e.role == "textbox"]
        return [line.strip() for line in re.split(r"[\r\n]+", max(texts, key=len, default="")) if line.strip()]

    def number(self):
        """The number on the calculator."""
        for e in self.items("calculator"):
            if e.name.startswith("Display is"):
                return re.sub(r"[^\d.]", "", e.name)
        return ""

    def address(self):
        boxes = [e.value or "" for e in self.items("brave") + self.items("edge") + self.items("chrome") if e.role == "textbox" and "address" in e.name.lower()]
        return boxes[0].lower() if boxes else ""

    def front(self):
        window = self.runtime.windows.target()
        return f"{window.app} {window.title}".lower() if window else ""


# name: (what the user says, how code checks that it really worked)
TASKS = {
    "calc": ("Multiply 1234 by 56 in Calculator", lambda d, r, log: d.number() == "69104"),
    "calc_note": ("Add 367 and 589 in Calculator and write the answer in Notepad", lambda d, r, log: "956" in " ".join(d.notepad())),
    "list": ("Make a list in Notepad: milk, bread, eggs and tea", lambda d, r, log: len(d.notepad()) >= 4),
    "text_size": ("Open the place in Settings where I can make the text bigger, but don't change anything", lambda d, r, log: d.shows("settings", "text size")),
    "bluetooth": ("Open the Bluetooth settings", lambda d, r, log: d.shows("settings", "bluetooth", "add device")),
    "version": ("Which version of Windows is on this computer?", lambda d, r, log: any(v in r.message.lower() for v in VERSION)),
    "site": ("Can you go to the Sarvam AI website?", lambda d, r, log: "sarvam.ai" in d.address()),
    "repo": ("Open the localdive GitHub repo in the browser", lambda d, r, log: "github.com/eschatialabs/localdive" in d.address()),
    "wiki": ("Open the Wikipedia page about the Taj Mahal", lambda d, r, log: re.search(r"wikipedia\.org/wiki/(taj_mahal|%e0%a4%a4%e0%a4%be%e0%a4%9c|ताज)", d.address())),
    "youtube": ("Search for Lata Mangeshkar songs on YouTube", lambda d, r, log: "youtube.com/results" in d.address() and "lata" in d.address()),
    "folder": ("Open my Downloads folder", lambda d, r, log: "downloads" in d.front()),
    "house": ("Open Paint and draw a small house for me", lambda d, r, log: r.worked and drawn(log) >= 80),
    "news": ("Write today's news in Notepad in points", lambda d, r, log: sum(any(n in line for n in NEWS) for line in d.notepad()) >= 3),
    "weather": ("What is the temperature in Delhi right now?", lambda d, r, log: r.worked and re.search(r"[०-९\d]+", r.message)),
    "missing": ("Open Photoshop", lambda d, r, log: not r.worked),
    "fact": ("What is the capital of India?", lambda d, r, log: re.search(r"delhi|दिल्ली", r.message.lower())),
    "save": ("Write 'Munshi test' in Notepad and save it in Documents with the name munshi-bench", lambda d, r, log: SAVED.exists() and "Munshi test" in SAVED.read_text(encoding="utf-8", errors="ignore")),
    # Written after the fixes of 26 Dec, to see how Munshi does on tasks it wasn't tuned for.
    "new_folder": ("Make a new folder called munshi-bench-folder in Documents", lambda d, r, log: FOLDER.is_dir()),
    "free_space": ("How much free space is left on my C drive?", lambda d, r, log: near(r.message, shutil.disk_usage("C:/").free / 2**30)),
    "hindi_wiki": ("Open the Hindi Wikipedia article about Mahatma Gandhi", lambda d, r, log: "hi.wikipedia.org/wiki/" in d.address()),
    "weekday": ("What day of the week is 15 August 2027?", lambda d, r, log: re.search("sunday|रविवार|इतवार", r.message.lower())),
    "google": ("Search Google for trains from Delhi to Lucknow", lambda d, r, log: "google." in d.address() and "lucknow" in d.address()),
    "display": ("Open the display settings", lambda d, r, log: d.shows("settings", "scale", "display resolution")),
    "wish": ("Write a short birthday wish for my sister Neha in Notepad", lambda d, r, log: re.search("neha|नेहा", " ".join(d.notepad()).lower())),
    "percent": ("Work out 15 percent of 2400 in Calculator", lambda d, r, log: d.number() == "360"),
    "circle": ("Draw a big circle in Paint", lambda d, r, log: r.worked and (drawn(log) >= 80 or "Oval tool" in log and drawn(log) > 2)),
    "cricket": ("Open the Cricbuzz website", lambda d, r, log: "cricbuzz.com" in d.address()),
    "this_page": ("What is the page in front of me about?", lambda d, r, log: re.search("taj|ताज", r.message.lower())),
    "count": ("Open my Downloads folder and tell me how many things are in it", lambda d, r, log: near(r.message, len([p for p in DOWNLOADS.iterdir() if p.name != "desktop.ini"]))),
    "song": ("Play a song by Arijit Singh on YouTube", lambda d, r, log: "youtube.com/watch" in d.address()),
    "docs": ("Open the Sarvam docs page about speech to text", lambda d, r, log: "docs.sarvam.ai" in d.address() and "speech" in d.address()),
    "stopwatch": ("Open the stopwatch in the Clock app", lambda d, r, log: any(e.name == "Stopwatch" and e.selected for e in d.items("clock") + d.items("time"))),
}


def near(message, number):
    """Whether the message has this number, give or take 3 percent."""
    digits = message.translate(str.maketrans("०१२३४५६७८९", "0123456789")).replace(",", "")
    return any(abs(float(n) - number) <= number * 0.03 for n in re.findall(r"\d+(?:\.\d+)?", digits))


ANSWERS = {"repo": "EschatiaLabs/localdive"}  # there really are two. Every other question is closed


def drawn(log):
    """How much of the last drawing appeared, in percent."""
    shares = re.findall(r"changed along (\d+)% of them", log)
    return int(shares[-1]) if shares else 0


def prepare(name, desk):
    if name in ("text_size", "bluetooth", "version"):
        subprocess.Popen(["explorer.exe", "ms-settings:"])  # start from the first page
        time.sleep(2)
    if name == "stopwatch":
        subprocess.Popen(["explorer.exe", "ms-clock:timer"])  # start from another page
        time.sleep(2)
    if name == "this_page":
        os.startfile("https://en.wikipedia.org/wiki/Taj_Mahal")
        time.sleep(5)
    if name == "save":
        SAVED.unlink(missing_ok=True)
    if name == "new_folder" and FOLDER.is_dir():
        FOLDER.rmdir()  # only works while it is empty


def user_agrees():
    """Warn the user. Cancel stops it. With nobody there, it starts after 20 seconds."""
    text = ("Munshi will do several tasks by itself, using the mouse and keyboard.\n\nThe text of the windows it uses goes to Sarvam. "
            "Press Escape twice to stop.\n\nFIRST SAVE YOUR OWN WORK IN PAINT. The test starts new drawings without saving.\n\nIt starts in 20 seconds, or when you press OK.")
    ok_cancel, on_top, cancel = 0x1, 0x40000, 2
    return ctypes.windll.user32.MessageBoxTimeoutW(0, text, "Munshi task test", ok_cancel | on_top, 0, 20_000) != cancel


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    options = argparse.ArgumentParser()
    options.add_argument("names", nargs="*", choices=[*TASKS, []])
    options.add_argument("--times", type=int, default=1)
    options.add_argument("--save", help="write every step to this file")
    options = options.parse_args()
    if not user_agrees():
        return print("Cancelled. Nothing was done.")

    desk = Desk(tools.make_runtime())
    count, good, seconds = 0, 0, 0
    for turn in range(options.times):
        for name in options.names or TASKS:
            request, check = TASKS[name]
            prepare(name, desk)
            lines, asked = [], []
            started = time.monotonic()

            def note(line, started=started, lines=lines):
                lines.append(f"{time.monotonic() - started:5.1f}s {line}")

            try:
                result = agent.run(request, show=note, ask=lambda q: asked.append(q) or "save" in q or "picture" in q,
                                   ask_open=lambda *q: asked.append(q) or ANSWERS.get(name, ""))
            except Exception as error:  # a crash is a failed task
                result = agent.Result(False, f"CRASHED {type(error).__name__}: {error}", 0)
            took = time.monotonic() - started
            time.sleep(1)
            try:
                works = bool(check(desk, result, "\n".join(lines)))
            except Exception as error:
                works = False
                lines.append(f"the check failed: {error}")
            count, good, seconds = count + 1, good + works, seconds + took
            honest = "" if works == result.worked or name == "missing" else "  <- Munshi said the opposite"
            print(f"{'PASS' if works else 'FAIL'} {name:10} {took:5.1f}s {result.steps:2} steps | {result.message[:110]}{honest}", flush=True)
            if options.save:
                with open(options.save, "a", encoding="utf-8") as file:
                    file.write(json.dumps({"task": name, "request": request, "passed": works, "said": result.worked, "seconds": took,
                                           "steps": result.steps, "message": result.message, "asked": asked, "log": lines}, ensure_ascii=False) + "\n")
            if "roka" in result.message:
                return print("Stopped by Escape.")
    SAVED.unlink(missing_ok=True)
    if FOLDER.is_dir():
        FOLDER.rmdir()
    print(f"\n{good} of {count} worked, {seconds / count:.1f} seconds each")


if __name__ == "__main__":
    main()
