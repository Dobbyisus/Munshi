"""Try Munshi on real requests, in real apps. It asks before taking over the mouse.

It sends the text of the windows it opens to Sarvam and uses a few credits.
Run it from the project folder, with your own request or without one:

    .venv\\Scripts\\python -m tests.agent_test
    .venv\\Scripts\\python -m tests.agent_test "Calculator mein 45 guna 12 karke batao"
"""

import ctypes
import sys
import time

from munshi import agent

REQUESTS = [
    "Notepad mein nayi khaali file mein likho ki kal doodh, cheeni aur chai patti lani hai",
    "Calculator mein 45 guna 12 karke batao",
    "Settings mein text ka size badhane wali jagah kholo, par kuch badalna mat",
]


def user_says_ok(count):
    message = (
        f"Munshi will do {count} task(s) by itself, using the mouse and keyboard.\n\n"
        "Text from the windows it opens is sent to Sarvam. Please keep your hands off.\n"
        "Press Escape twice quickly to stop.\n\nStart now?"
    )
    ok_cancel, on_top, ok = 0x1, 0x40000, 1
    return ctypes.windll.user32.MessageBoxW(0, message, "Munshi test", ok_cancel | on_top) == ok


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    requests = sys.argv[1:] or REQUESTS
    if not user_says_ok(len(requests)):
        print("Cancelled. Nothing was done.")
        return
    for request in requests:
        print(f"\n=== {request}")
        started = time.monotonic()
        result = agent.run(request)
        print(f"{'WORKED' if result.worked else 'DID NOT WORK'}: {result.message}")
        print(f"{result.steps} steps, {time.monotonic() - started:.0f} seconds")


if __name__ == "__main__":
    main()
