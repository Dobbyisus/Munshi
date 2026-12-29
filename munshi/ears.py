"""Ears: hears when someone says "Munshi", and records what they say to it. Only while the user has this on.

A small model on this PC (Silero, which most voice projects use) notices speech. It can't understand
words, so Sarvam checks for the name. To send little, only the first 2 seconds of what someone says are
sent. While Munshi works or speaks, other sound may hide the start, so then it checks as long as it lasts.
Nothing is saved.
"""

import logging
import queue
import re
import threading
import time
from collections import deque
from pathlib import Path

import numpy as np
import sounddevice as sd

from munshi.listen import KEY_FILE, MAX_SECONDS, SAMPLE_RATE, ListenError, hear, make_wav

SETTING = KEY_FILE.with_name("listening.txt")  # remembers whether the user turned this on. Git ignores it
MODEL = Path(__file__).with_name("silero_vad.onnx")  # MIT licence, https://github.com/snakers4/silero-vad
NAME = re.compile(r"(m(u|oo)n(sh|s)(i|ee|y)(ji)?|unshi)", re.I)  # "Unshi" when the first sound is lost. Mansi and Mumbai are something else
CALLS = {"hey", "hi", "hello", "ok", "okay", "oh", "o", "oye", "are", "arey", "arre", "suno", "sun", "listen", "please", "ji", "haan", "han", "yes", "aur", "and"}
BLOCK = 512  # samples, the size that Silero wants
PER_SECOND = SAMPLE_RATE / BLOCK
BEFORE = round(0.5 * PER_SECOND)  # keep this much from before the speech, so the first sound isn't lost
FIRST_CHECK = round(2 * PER_SECOND)  # look for the name in this much
NEXT_CHECK, OVERLAP = round(2.5 * PER_SECOND), round(1 * PER_SECOND)  # while busy. The name may lie between two parts
SHORTEST = round(0.25 * PER_SECOND)  # shorter than this is a click or a cough
SILENCE = round(1.0 * PER_SECOND)  # the user has finished. Many of our users speak slowly
PATIENCE = round(6 * PER_SECOND)  # after only "Munshi?", wait this long for the rest
LONGEST = round(MAX_SECONDS * PER_SECOND)
MOST_CHECKS = 200  # in an hour without a request, about 3 rupees. A TV must not use up the credits
AGAIN = 5  # seconds before trying the microphone again

LONGEST_BUSY = round(10 * PER_SECOND)  # with a TV or music on, it never gets silent
STOP_NOW = re.compile(r"(ruk(o|iye|ja|jao)?|roko|thah?ro|theher(o|iye)?|stop|cancel|band (kar|karo|kardo))\b", re.I)  # right after the name

HEARD_NAME, REQUEST, NOTHING, TOO_NOISY, STOPPED, BROKEN = "name", "request", "nothing", "too noisy", "stopped", "broken"


def remembered():
    """Whether to listen: True or False, or None when Munshi starts for the first time. Then it is on, and
    the user has to be told, because it sends speech to Sarvam without a click."""
    return SETTING.read_text("utf-8").strip() == "on" if SETTING.exists() else None


def remember(on):
    SETTING.write_text("on" if on else "off", "utf-8")


def split_name(words):
    """What was said before and after the name, or None when nobody called Munshi."""
    parts = re.findall(r"[^\W\d_]+", words)
    for n, part in enumerate(parts):
        if NAME.fullmatch(part):
            return parts[:n], parts[n + 1:]
    return None


def without_name(words):
    """"Hey Munshi, open Paint" without the call. The name stays when it is inside a sentence."""
    for number, word in enumerate(re.finditer(r"[^\W\d_]+", words)):
        if NAME.fullmatch(word[0]):
            rest = re.sub(r"^\W*(ji\b)?\W*", "", words[word.end():], flags=re.I)
            return rest[:1].upper() + rest[1:]
        if number == 2 or word[0].lower() not in CALLS:
            break
    return words


def meant_for_munshi(heard, busy, named):
    """What was said to Munshi, or None when it wasn't called after all. The name has to be in the whole
    sentence too, because the first 2 seconds can be misheard. named is False when the name came before."""
    if named and not (split_name(heard.said) or split_name(heard.text)):
        return None
    text = without_name(heard.text)
    called = re.search(rf"\b{NAME.pattern}\b", text, re.I) if busy else None
    if called:  # a TV or music can come before the name
        text = without_name(text[called.start():])
    return text.strip()


def is_speech():
    """A function that says for every block whether it is speech."""
    import sherpa_onnx  # only when the user turns this on, because it takes a moment

    config = sherpa_onnx.VadModelConfig()
    config.silero_vad.model = str(MODEL)
    config.silero_vad.threshold = 0.5
    config.silero_vad.min_speech_duration = 0.1
    config.silero_vad.min_silence_duration = 0.25
    config.sample_rate = SAMPLE_RATE
    model = sherpa_onnx.VadModel.create(config)
    return lambda block: model.is_speech(block)


class Hearing:
    """Decides what to do with every block of sound. It has no microphone of its own, so it can be tested
    with recordings. tell gets one of the words above. For a request it also gets the sound, whether the name is in
    it, and whether Munshi was busy then."""

    def __init__(self, tell, check=None, speech=None, busy=lambda: False):
        self.tell, self.busy = tell, busy
        self.check = check or (lambda sound: hear(sound, "translit"))  # sound -> words in Roman letters
        self.speech = speech or is_speech()
        self.answers = queue.Queue()
        self.checked = deque()  # when it asked Sarvam
        self.quiet_until = 0
        self.turn = 0  # counts what people said, so that a late answer doesn't count for the next one
        self.before = deque(maxlen=BEFORE)
        self.forget()

    def forget(self):
        self.turn += 1
        self.sound = []
        self.asked = 0  # how many blocks were checked for the name
        self.open = 0  # checks without an answer yet
        self.spoken = self.silent = self.waited = 0
        self.called = False  # whether it is for Munshi
        self.busy_then = False  # whether Munshi was busy when it was called
        self.only_name = False

    def feed(self, block):
        """One block of sound: 512 numbers from -1 to 1."""
        speaking = self.speech(block)
        self.read_answers()
        if self.only_name and not self.spoken:  # "Munshi?" Now the request should come
            self.waited += 1
            if self.waited > PATIENCE:
                self.forget()
                return self.tell(NOTHING)
        if not self.sound and not speaking:
            self.before.append(block)
            return
        if not self.sound:
            self.sound = list(self.before)
            self.before.clear()
        self.sound.append(block)
        self.spoken += speaking
        self.silent = 0 if speaking else self.silent + 1
        ended = self.silent >= SILENCE or len(self.sound) >= LONGEST
        if self.called:
            if ended or self.busy_then and len(self.sound) >= LONGEST_BUSY:
                self.finish()
            return
        part = NEXT_CHECK if self.busy() else FIRST_CHECK
        due = len(self.sound) - self.asked >= part if self.asked and self.busy() else not self.asked and len(self.sound) >= part
        if (due or ended and not self.asked) and self.spoken >= SHORTEST:
            self.ask(max(0, self.asked - OVERLAP))
        if ended and not self.open:
            self.forget()
        elif not self.called and len(self.sound) >= LONGEST:
            self.sound = self.sound[-NEXT_CHECK:]  # talk that isn't for us can go on for long
            self.asked = max(1, self.asked - (LONGEST - NEXT_CHECK))

    def ask(self, start):
        """Send this part to Sarvam in the background, because an answer takes a moment."""
        now = time.monotonic()
        self.asked = len(self.sound)
        if now < self.quiet_until:
            return
        while self.checked and now - self.checked[0] > 3600:
            self.checked.popleft()
        if len(self.checked) >= MOST_CHECKS and not self.busy():
            self.quiet_until = self.checked[0] + 3600
            return self.tell(TOO_NOISY)
        self.checked.append(now)
        self.open += 1
        sound, turn = to_wav(self.sound[start:]), self.turn

        def work():
            try:
                self.answers.put((turn, start, self.check(sound)))
            except ListenError as problem:
                logging.warning("Could not check for the name: %s", problem)
                self.answers.put((turn, start, None))
            except Exception:
                logging.exception("Could not check for the name")
                self.answers.put((turn, start, None))

        threading.Thread(target=work, daemon=True).start()

    def read_answers(self):
        while not self.answers.empty():
            turn, start, words = self.answers.get()
            if words is None:  # no internet or no credits: leave Sarvam alone for a while
                self.quiet_until = time.monotonic() + 20
            if turn != self.turn:
                continue
            self.open -= 1
            found = split_name(words or "")
            if self.called or found is None:
                continue
            after = [w for w in found[1] if w.lower() not in CALLS]
            if self.busy() and STOP_NOW.match(" ".join(after)):  # don't wait for the end of the sentence
                self.forget()
                self.tell(STOPPED)
                continue
            self.called, self.busy_then = True, self.busy()
            self.checked.clear()  # somebody really is here, so the count starts again
            self.sound = self.sound[start:]
            over = self.silent >= SILENCE // 2
            self.only_name = over and not after
            self.tell(HEARD_NAME)
            if self.only_name:
                self.sound, self.spoken, self.silent, self.waited = [], 0, 0, 0

    def finish(self):
        """The user has stopped speaking, or clicked the flower."""
        sound, called, busy, named = self.sound, self.called, self.busy_then, not self.only_name
        enough = self.spoken >= SHORTEST
        self.forget()
        if called:
            self.tell(REQUEST, to_wav(sound), named, busy) if enough else self.tell(NOTHING)


def to_wav(blocks):
    sound = np.clip(np.concatenate(blocks), -1, 1) if blocks else np.zeros(0, np.float32)
    return make_wav((sound * 32767).astype(np.int16).tobytes())


class Ears:
    """The microphone for Hearing. tell is called from another thread."""

    def __init__(self, tell, busy):
        self.tell, self.busy = tell, busy
        self.deaf = False  # while the user speaks after a click, or Munshi says its own name
        self._on = threading.Event()
        self._finish = threading.Event()

    @property
    def on(self):
        return self._on.is_set()

    def start(self):
        if not self.on:
            self._on = threading.Event()
            self._on.set()
            threading.Thread(target=self._listen, args=(self._on,), daemon=True).start()

    def stop(self):
        self._on.clear()

    def finish(self):
        """The user clicked, so don't wait for silence."""
        self._finish.set()

    def _listen(self, on):
        hearing = None
        while on.is_set():
            try:
                hearing = hearing or Hearing(self.tell, busy=self.busy)
                blocks = queue.Queue(maxsize=round(20 * PER_SECOND))
                with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", blocksize=BLOCK,
                                    callback=lambda sound, *_: blocks.full() or blocks.put(sound[:, 0].copy())):
                    while on.is_set():
                        block = blocks.get(timeout=3)  # Empty when the microphone was unplugged
                        if self._finish.is_set():
                            self._finish.clear()
                            hearing.finish()
                        if self.deaf:
                            if hearing.sound or hearing.called:
                                hearing.forget()
                            hearing.before.clear()
                        else:
                            hearing.feed(block)
            except (sd.PortAudioError, queue.Empty):
                if hearing and hearing.called:  # nobody must wait for a request that can't come
                    hearing.forget()
                    self.tell(NOTHING)
                time.sleep(AGAIN)  # it may come back
            except Exception:
                logging.exception("Could not listen for the name")
                on.clear()
                self.tell(BROKEN)
