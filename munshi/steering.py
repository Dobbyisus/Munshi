"""New directions while Munshi works: "Munshi, not in Notepad, in Word".

The voice part puts them in, and the loop in munshi/agent.py takes them out between two steps. Voice
agents such as LiveKit's and coding agents such as Copilot work in the same way: pause as soon as the
user speaks, use what they said at the next safe moment, and go on if it was nothing.
"""

import re
import threading
import time

LONGEST_HOLD = 75  # seconds. Then the task goes on by itself, whatever happened to the voice part
STOP = re.compile(  # said alone, these end the task at once, without asking a model
    r"(please |ok(ay)? |no,? |just )*(stop|cancel|abort|quit|wait|halt|enough|leave it|forget it|never ?mind|stay still)"
    r"( it| this| that| now| please| there| here| the task| the work| working| doing (it|this|that)| everything| right now)*", re.I)


class Steering:
    def __init__(self):
        self._new = []
        self._lock = threading.Lock()
        self._held_since = None
        self._task = None  # localdive's switch of the task that runs now, which pauses the mouse too

    def attach(self, stop):
        """A task begins. None when it is over."""
        self._task = stop
        if stop and self.held:
            stop.pause()

    @property
    def held(self):
        return self._held_since is not None and time.monotonic() - self._held_since < LONGEST_HOLD

    def hold(self):
        """The user speaks, so keep still. Pausing the switch also stops a movement of the mouse."""
        self._held_since = time.monotonic()
        if self._task:
            self._task.pause()

    def release(self):
        self._held_since = None
        if self._task:
            self._task.resume()

    def stop(self):
        """End the task that runs now, as pressing Escape twice does."""
        if self._task:
            self._task.stop()

    def add(self, words):
        """What the user said. It counts from the next step on."""
        if self._task and STOP.fullmatch(words.strip(" .,!?")):
            self.stop()
        else:
            with self._lock:
                self._new.append(words.strip())
        self.release()

    @property
    def working(self):
        return self._task is not None

    @property
    def waiting(self):
        """Whether there is something new that nobody has taken yet."""
        return bool(self._new)

    def take(self):
        """Everything new, once."""
        with self._lock:
            new, self._new = self._new, []
        return new

    def wait(self):
        """Return when the user has finished speaking. Moving the mouse can end the pause of the switch,
        so this has its own."""
        while self.held and not (self._task and self._task.stopped):
            time.sleep(0.05)
        if self._task:
            self._task.wait()
