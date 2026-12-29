"""Munshi by voice: click the flower, speak, and Munshi does the task.

This joins two halves: the button (munshi/window.py) and the loop that does tasks
(munshi/agent.py). start.bat runs it. You can also run it from the project folder:

    .venv\\Scripts\\python -m munshi.voice                (Windows, real tasks)
    .venv/bin/python -m munshi.voice --pretend          (Mac, a pretend task)
"""

import logging
import queue
import re
import sys
import threading
import time
from functools import partial
from types import SimpleNamespace

from munshi.ears import BROKEN, HEARD_NAME, NOTHING, REQUEST, STOPPED, TOO_NOISY, Ears, meant_for_munshi, remember, remembered
from munshi.listen import ListenError, to_english
from munshi.steering import STOP, Steering
from munshi.window import BUBBLE, CHECK_EVERY, LISTENING, READY, RED, SPEAKING, THINKING, WORKING, MunshiButton, words_of

USUAL_LANGUAGE = "hi-IN"  # when Sarvam can't tell which language was spoken
UNDERSTOOD = "understood"
STILL_ABOUT_IT = 60  # seconds after a task in which a request can be about it
OWN_NAME = re.compile(r"munshi|मुंशी|मुन्शी", re.I)
HEARS_NOW = "Mic on hai. Bas “Munshi” boliye."  # for a few seconds. The menu says where the speech goes
WELCOME = """
==============================  MUNSHI  ==============================
Look for the orange flower at the top right of your screen. Say
"Munshi, Notepad kholo". Or click it, speak, and click it again.

- While the flower is green, Munshi is working. Keep your hands off the
  mouse and keyboard.
- Press Escape twice quickly to stop it. If you move the mouse, it
  waits until you are done.
- It can use any app, and it asks before anything hard to undo, such
  as paying, deleting or sending.
- Your voice, bits of speech near the PC while it listens for its name,
  and the text of the windows it uses are sent to Sarvam, and
  sometimes the names of your installed apps. When it is stuck, it also
  sends a picture of the window. Close anything private first.
- Say its name while it works to change the task, or "Munshi, ruk jao" to
  stop it.
- Keep this window open. You can minimise it. Right-click the flower to
  choose another voice, to turn listening off, or to exit Munshi.
======================================================================
"""



class Voice:
    """do_task gets the request in English and the user's language.
    It returns something with worked (True or False), message (for the user) and label (a few words).
    say gets that message and the language, and returns when it is over: True if it was said.
    steering takes new directions to a task that is running."""

    def __init__(self, do_task, say=None, steering=None):
        self.do_task = do_task
        self.say = say
        self.steering = steering or Steering()
        self.quiet = threading.Event()  # the user interrupts what Munshi says
        self.results = queue.Queue()  # how the background task hands its result back
        self.job = 0  # counts the tasks, so that the end of an old one doesn't count for a new one
        self.last = None  # the last request and what came of it, in case the next one is about it
        self.sounds = queue.Queue()  # what the ears heard
        self.before_name = None  # what the flower showed when the user called
        self.says_name = self.cut_off = False
        self.button = MunshiButton(on_heard=self.start_task)
        self.ears = Ears(lambda *what: self.sounds.put(what), busy=lambda: self.button.state in (WORKING, SPEAKING))

    # ---- A task ----

    def start_task(self, heard):
        # Keep showing what was heard, so the user notices if Munshi misheard.
        self.job += 1
        self.button.show(WORKING, f"{words_of(heard)}\n{BUBBLE[WORKING]}".strip())
        # Do the task in the background, so the button doesn't freeze.
        threading.Thread(target=self.work, args=(heard, self.job), daemon=True).start()
        self.button.root.after(CHECK_EVERY, self.check_result, self.job)

    def work(self, heard, job):
        """Runs in the background, so it must not touch the button."""
        language, request = heard.language or USUAL_LANGUAGE, heard.text
        try:
            result = self.do_task(request, language)
            while late := self.steering.take():  # said just when the task ended
                request = after(request, result.message, " ".join(late))
                result = self.do_task(request, language)
            self.last = (time.monotonic(), request, result.message)
            said = getattr(result, "said", False)
            label = "" if said else getattr(result, "label", "")  # after reading aloud, nothing is left to show
            if self.say and result.message and not said:
                self.results.put((job, SPEAKING, label))
                self.quiet.clear()
                self.says_name = bool(OWN_NAME.search(result.message))  # it must not wake itself
                said = self.say(result.message, language)
                self.says_name = False
            # What was said needs no text, only the label. Otherwise the user has to read the message.
            self.results.put((job, result.worked, label if said else result.message or ("Kaam ho gaya." if result.worked else "")))
        except Exception:  # whatever went wrong, the user must be able to try again
            logging.exception("The task crashed")
            self.says_name = False
            self.results.put((job, False, "Kuch gadbad ho gayi. Phir se boliye."))

    def check_result(self, watched):
        try:
            job, worked, message = self.results.get_nowait()
        except queue.Empty:
            if watched == self.job:
                self.button.root.after(CHECK_EVERY, self.check_result, watched)
            return
        if job != self.job:  # the end of a task that the user has interrupted
            self.button.root.after(CHECK_EVERY, self.check_result, watched)
        elif worked == SPEAKING:  # still busy, so that a click doesn't record Munshi's own voice
            self.show_later_or_now(SPEAKING, message)
            self.button.root.after(CHECK_EVERY, self.check_result, watched)
        elif worked:
            self.show_later_or_now(READY, message)
        else:
            self.show_later_or_now(READY, message or "Yeh kaam nahi ho paya.", RED)

    def show_later_or_now(self, *what):
        """While the user speaks to Munshi, the flower keeps listening. Afterwards it shows this."""
        if self.before_name:
            self.before_name = what
        else:
            self.button.show(*what)

    # ---- Its name ----

    def offer_hearing(self):
        """Put the choice in the menu, and listen unless the user has turned it off."""
        self.button.change_hearing = self.change_hearing
        chosen = remembered()
        if chosen is None:
            self.change_hearing(True)  # the first start. This also tells the user
        else:
            self.button.hears = chosen
            if chosen:
                self.ears.start()
            self.button.show(READY)
        self.check_ears()

    def change_hearing(self, on):
        remember(on)
        self.button.hears = on
        if on:
            self.ears.start()
        else:
            self.ears.stop()
        if self.button.state == READY:
            self.button.show(READY, HEARS_NOW if on else "Ab sirf click karne par sununga.")

    def check_ears(self):
        """Many times a second, on the main thread."""
        state = self.button.state
        by_click = state == LISTENING and not self.before_name
        self.ears.deaf = self.says_name or by_click or state == THINKING
        while not self.sounds.empty():
            what, *more = self.sounds.get()
            if what == HEARD_NAME:
                self.called()
            elif what == REQUEST and self.before_name:
                self.button.show(THINKING)
                threading.Thread(target=self.understand, args=more, daemon=True).start()
            elif what == STOPPED:
                self.quiet.set()
                self.steering.stop()  # the task then says so itself
            elif what == NOTHING:
                self.go_back()
            elif what == UNDERSTOOD:
                self.answer(*more)
            elif what == BROKEN:
                self.button.hears = False
                self.go_back()
                self.button.show_problem("Main apna naam nahi sun pa raha. Click karke boliye.")
            elif what == TOO_NOISY and state == READY:
                self.button.show_problem("Yahan bahut baatein ho rahi hain. Thodi der click karke boliye.")
        self.button.root.after(CHECK_EVERY // 2, self.check_ears)

    def called(self):
        """Somebody said "Munshi". Whatever it is doing, it stops and listens."""
        if self.button.state in (LISTENING, THINKING):
            return
        print("   (heard its name)")
        self.before_name = (self.button.state, self.button.message)
        self.cut_off = self.button.state == SPEAKING
        self.steering.hold()
        self.quiet.set()
        self.button.finish_hands_free = self.ears.finish
        self.button.show(LISTENING)

    def understand(self, sound, named, busy):
        """Runs in the background."""
        try:
            heard = to_english(sound)
            self.sounds.put((UNDERSTOOD, heard._replace(text=meant_for_munshi(heard, busy, named) or "")))
        except ListenError as problem:
            self.sounds.put((UNDERSTOOD, problem))
        except Exception:
            logging.exception("Unexpected problem while asking Sarvam")
            self.sounds.put((UNDERSTOOD, ListenError("Kuch gadbad ho gayi. Phir se boliye.")))

    def answer(self, heard):
        """What the user said after the name: a new task, or a new direction for the one that is running."""
        if isinstance(heard, ListenError):
            problem = None if self.steering.working else str(heard)
            self.go_back()
            if problem:
                self.button.show_problem(problem)
            return
        if not heard.text.strip(" .,!?"):
            return self.go_back()
        was = self.before_name[0] if self.before_name else READY
        self.stop_listening()
        if self.steering.working:
            self.steering.add(heard.text)
            self.button.show(WORKING, f"{words_of(heard)}\n{BUBBLE[WORKING]}".strip())
            return
        self.steering.release()
        if STOP.fullmatch(heard.text.strip(" .,!?")):  # it only had to be quiet
            return self.button.show(READY)
        if was != READY and self.last and time.monotonic() - self.last[0] < STILL_ABOUT_IT:
            heard = heard._replace(text=after(self.last[1], self.last[2], heard.text))
        self.start_task(heard)

    def go_back(self):
        """It was nothing, so go on as if nobody had called."""
        if self.before_name:
            print("   (it was nothing, going on)")
            before = self.before_name
            self.stop_listening()
            self.steering.release()
            # The rest of what Munshi was saying isn't heard any more, so show it.
            self.button.show(READY, self.last[2]) if self.cut_off else self.button.show(*before)

    def stop_listening(self):
        self.before_name = self.button.finish_hands_free = None

    def run(self):
        try:
            self.button.run()
        finally:
            self.ears.stop()


def after(request, message, words):
    """A new request that may be about the one before: "and now save it"."""
    return (f"{words}\n(This may be about what the user asked just before. They asked: {request.splitlines()[0]} "
            f"You told them: {message[:300]} That is over, so do again only what the new request needs.)")


def pretend_task(request, language):
    """Stands in for a real task, so the button can be tried on a Mac."""
    print(f"Pretending to do: {request} ({language})")
    time.sleep(5)
    return SimpleNamespace(worked=True, message="Pretend kaam ho gaya.")


def main():
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")  # the loop prints its steps, sometimes in Hindi
    say, steering = None, Steering()
    if "--pretend" in sys.argv:
        do_task = pretend_task
    elif sys.platform == "win32":
        from munshi.__main__ import problem_with_setup
        from munshi import agent  # only loads on Windows
        do_task = partial(agent.run, steering=steering)
        say = lambda message, language: agent.say(message, language, quiet=voice.quiet.is_set)
        problem = problem_with_setup()  # better now than after the user has spoken
        if problem:
            print(problem)
            return 1
        print(WELCOME)
    else:
        print("Real tasks need a Windows PC. To try the button, add --pretend")
        return 1
    voice = Voice(do_task, say, steering)
    voice.offer_hearing()
    voice.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
