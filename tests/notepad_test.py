"""Test 1: can localdive open Notepad and type a line, in English and in Hindi?

It uses no AI model. It types into a throwaway file, saves it, then compares the
file on disk with what we asked for. Run it from the project folder:

    .venv\\Scripts\\python -m tests.notepad_test
"""

import ctypes
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from localdive import api

from munshi.hands import make_runtime

ROUNDS = 5  # each round types every line below once
LINES = [
    "Take 2 cups of flour and 3 boiled potatoes, then add salt.",
    "Aloo ko achhe se mash karo aur namak daalo.",
    "दो कप आटा लें और तीन उबले आलू मैश करें।",
]
# A whole recipe note, written in one go like in the demo.
NOTE = """आलू पराठा

सामग्री:
- 2 कप आटा
- 3 उबले आलू
- 1 छोटा चम्मच नमक

Steps:
1. Aloo ko achhe se mash karo.
2. आटा गूंथकर 10 मिनट ढक दें।
3. Tawa garam karo aur dono taraf sek lo."""
FILE_NAME = "munshi-test"


def front_window():
    """The window that would receive our typing right now."""
    return api._get_runtime().windows.target()


def our_file_is_in_front():
    window = front_window()
    return window is not None and FILE_NAME in window.title and "notepad" in window.title.lower()


def wait_until(check, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return True
        time.sleep(0.2)
    return False


def user_says_ok():
    """Typing goes to whatever window is in front, so ask before taking over."""
    message = (
        "Munshi will open Notepad and type by itself for about a minute.\n\n"
        "Please don't touch the mouse or keyboard until it finishes.\n\nStart now?"
    )
    ok_cancel, on_top, ok = 0x1, 0x40000, 1
    return ctypes.windll.user32.MessageBoxW(0, message, "Munshi test", ok_cancel | on_top) == ok


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # so Hindi prints correctly
    if not user_says_ok():
        print("Cancelled. Nothing was typed.")
        return 1

    api.use_runtime(make_runtime())  # no models set up: plain commands only

    # Part 1: localdive opens Notepad.
    opened = api.open("Notepad")
    print("Open Notepad:", "PASS" if opened["ok"] else "FAIL", "-", opened.get("summary"))

    # Part 2: open our throwaway file, so we never type into your own notes.
    path = Path(tempfile.mkdtemp()) / f"{FILE_NAME}.txt"
    path.write_text("", encoding="utf-8")
    subprocess.Popen(["notepad.exe", str(path)])
    if not wait_until(our_file_is_in_front):
        print("FAIL: the test file did not come to the front. In front:", front_window())
        return 1

    # Part 3: type every line several times, then the whole note at once.
    expected, times = [], []
    for text in LINES * ROUNDS + [NOTE]:
        if not our_file_is_in_front():
            print("STOPPED: another window came to the front, so I did not type.")
            return 1
        started = time.monotonic()
        result = api.type_text(text + "\n")
        times.append(time.monotonic() - started)
        expected.extend(text.splitlines())
        if not result["ok"]:
            print("localdive reported a problem:", result.get("error"))

    # Part 4: save, then check the file itself.
    if not our_file_is_in_front():
        print("STOPPED before saving: another window came to the front.")
        return 1
    api.press_keys(["ctrl", "s"])
    wait_until(lambda: path.stat().st_size > 0, seconds=5)
    time.sleep(0.5)
    saved = path.read_text(encoding="utf-8-sig").splitlines()

    good = 0
    for number, wanted in enumerate(expected):
        got = saved[number] if number < len(saved) else "(missing)"
        if got == wanted:
            good += 1
        else:
            print(f"Line {number + 1} is wrong.\n  wanted: {wanted}\n  got:    {got}")
    print(f"Lines typed correctly: {good} of {len(expected)}")
    print(f"Lines in the file: {len(saved)}")
    print(f"Seconds per text: average {sum(times) / len(times):.1f}, slowest {max(times):.1f}")
    print("Test file:", path)
    return 0 if opened["ok"] and good == len(expected) == len(saved) else 1


if __name__ == "__main__":
    sys.exit(main())
