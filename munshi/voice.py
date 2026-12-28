"""Munshi by voice: click the flower, speak, and Munshi does the task.

This joins two halves: the button (munshi/window.py) and the loop that does tasks
(munshi/agent.py). start.bat runs it. You can also run it from the project folder:

    .venv\\Scripts\\python -m munshi.voice                (Windows, real tasks)
    .venv/bin/python -m munshi.voice --pretend          (Mac, a pretend task)
"""

import logging
import queue
import sys
import threading
import time
from types import SimpleNamespace

from munshi.window import BUBBLE, CHECK_EVERY, READY, SPEAKING, WORKING, MunshiButton, words_of

USUAL_LANGUAGE = "hi-IN"  # when Sarvam can't tell which language was spoken
WELCOME = """
==============================  MUNSHI  ==============================
Look for the orange flower at the top right of your screen. Click it,
ask for something in Hindi or Hinglish, and click it again.

- While the flower is green, Munshi is working. Keep your hands off the
  mouse and keyboard.
- Press Escape twice quickly to stop it. If you move the mouse, it
  waits until you are done.
- It can use any app, and it asks before anything hard to undo, such
  as paying, deleting or sending.
- Your voice and the text of the windows it uses are sent to Sarvam, and
  sometimes the names of your installed apps. When it is stuck, it also
  sends a picture of the window. Close anything private first.
- Keep this window open. You can minimise it. Right-click the flower to
  choose another voice or to exit Munshi.
- To type instead of speaking, double-click start-typing.bat.
======================================================================
"""


class Voice:
    """do_task gets the request in English and the user's language.
    It returns something with worked (True or False), message (for the user) and label (a few words).
    say gets that message and the language, and returns when it is over: True if it was said."""

    def __init__(self, do_task, say=None):
        self.do_task = do_task
        self.say = say
        self.results = queue.Queue()  # how the background task hands its result back
        self.button = MunshiButton(on_heard=self.start_task)

    def start_task(self, heard):
        # Keep showing what was heard, so the user notices if Munshi misheard.
        self.button.show(WORKING, f"{words_of(heard)}\n{BUBBLE[WORKING]}".strip())
        # Do the task in the background, so the button doesn't freeze.
        threading.Thread(target=self.work, args=(heard,), daemon=True).start()
        self.button.root.after(CHECK_EVERY, self.check_result)

    def work(self, heard):
        """Runs in the background, so it must not touch the button."""
        language = heard.language or USUAL_LANGUAGE
        try:
            result = self.do_task(heard.text, language)
            said = getattr(result, "said", False)
            label = "" if said else getattr(result, "label", "")  # after reading aloud, nothing is left to show
            if self.say and result.message and not said:
                self.results.put((SPEAKING, label))
                said = self.say(result.message, language)
            # What was said needs no text, only the label. Otherwise the user has to read the message.
            self.results.put((result.worked, label if said else result.message or ("Kaam ho gaya." if result.worked else "")))
        except Exception:  # whatever went wrong, the user must be able to try again
            logging.exception("The task crashed")
            self.results.put((False, "Kuch gadbad ho gayi. Phir se boliye."))

    def check_result(self):
        try:
            worked, message = self.results.get_nowait()
        except queue.Empty:
            self.button.root.after(CHECK_EVERY, self.check_result)
            return
        if worked == SPEAKING:  # still busy, so that a click doesn't record Munshi's own voice
            self.button.show(SPEAKING, message)
            self.button.root.after(CHECK_EVERY, self.check_result)
        elif worked:
            self.button.show(READY, message)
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
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")  # the loop prints its steps, sometimes in Hindi
    say = None
    if "--pretend" in sys.argv:
        do_task = pretend_task
    elif sys.platform == "win32":
        from munshi.__main__ import problem_with_setup
        from munshi.agent import run as do_task, say  # only loads on Windows
        problem = problem_with_setup()  # better now than after the user has spoken
        if problem:
            print(problem)
            return 1
        print(WELCOME)
    else:
        print("Real tasks need a Windows PC. To try the button, add --pretend")
        return 1
    Voice(do_task, say).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
