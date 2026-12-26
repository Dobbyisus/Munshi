"""Munshi by voice: click the flower, speak, and Munshi does the task.

This joins two halves: the button (munshi/window.py) and the loop that does tasks
(munshi/agent.py). Run it from the project folder:

    .venv\\Scripts\\python -m munshi.voice                (Windows, real tasks)
    .venv/bin/python -m munshi.voice --pretend          (Mac, a pretend task)
"""

import logging
import queue
import sys
import threading
import time
from types import SimpleNamespace

from munshi.window import BUBBLE, CHECK_EVERY, READY, WORKING, MunshiButton

USUAL_LANGUAGE = "hi-IN"  # when Sarvam can't tell which language was spoken


class Voice:
    """do_task gets the request in English and the user's language.
    It returns something with worked (True or False) and message (for the user)."""

    def __init__(self, do_task):
        self.do_task = do_task
        self.results = queue.Queue()  # how the background task hands its result back
        self.button = MunshiButton(on_heard=self.start_task)

    def start_task(self, heard):
        # Keep showing what was heard, so the user notices if Munshi misheard.
        self.button.show(WORKING, f"{heard.text}\n{BUBBLE[WORKING]}")
        # Do the task in the background, so the button doesn't freeze.
        threading.Thread(target=self.work, args=(heard,), daemon=True).start()
        self.button.root.after(CHECK_EVERY, self.check_result)

    def work(self, heard):
        """Runs in the background, so it must not touch the button."""
        try:
            result = self.do_task(heard.text, heard.language or USUAL_LANGUAGE)
            self.results.put((result.worked, result.message))
        except Exception:  # whatever went wrong, the user must be able to try again
            logging.exception("The task crashed")
            self.results.put((False, "Kuch gadbad ho gayi. Phir se boliye."))

    def check_result(self):
        try:
            worked, message = self.results.get_nowait()
        except queue.Empty:
            self.button.root.after(CHECK_EVERY, self.check_result)
            return
        if worked:
            self.button.show(READY, message or "Kaam ho gaya.")
        else:
            self.button.show_problem(message or "Yeh kaam nahi ho paya.")

    def run(self):
        self.button.run()


def pretend_task(request, language):
    """Stands in for a real task, so the button can be tried on a Mac."""
    print(f"Pretending to do: {request} ({language})")
    time.sleep(5)
    return SimpleNamespace(worked=True, message="Pretend kaam ho gaya.")


def main():
    if "--pretend" in sys.argv:
        do_task = pretend_task
    elif sys.platform == "win32":
        from munshi.agent import run as do_task  # only loads on Windows
    else:
        print("Real tasks need a Windows PC. To try the button, add --pretend")
        return 1
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")  # the loop prints its steps, sometimes in Hindi
    Voice(do_task).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
