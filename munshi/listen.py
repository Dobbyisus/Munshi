"""Listen: turns the user's voice into English text, and into their own words to show."""

import io
import os
import threading
import wave
from pathlib import Path
from typing import NamedTuple

import requests
import sounddevice as sd
from dotenv import load_dotenv

SAMPLE_RATE = 16_000  # samples per second. Sarvam's speech model works best at this
BYTES_PER_SAMPLE = 2  # 16-bit sound
MAX_SECONDS = 29  # Sarvam accepts at most 30 seconds, so stop just before that
MAX_BYTES = MAX_SECONDS * SAMPLE_RATE * BYTES_PER_SAMPLE

OWN_WORDS_SECONDS = 2  # how long to wait for the user's own words after the English is there

SARVAM_URL = "https://api.sarvam.ai/speech-to-text"
KEY_FILE = Path(__file__).parent.parent / ".env"

# What to tell the user when Sarvam refuses, by the number it replies with.
PROBLEMS = {
    402: "Sarvam ke credits khatam ho gaye hain.",
    403: "Sarvam ne API key nahi maani. .env mein SARVAM_API_KEY dekhiye.",
    429: "Abhi bahut zyada requests hain. Thodi der baad phir boliye.",
}


class ListenError(Exception):
    """Something went wrong. The message is simple enough to show the user."""


class Heard(NamedTuple):
    text: str  # what the user said, in English
    language: str | None  # what they spoke, such as "hi-IN", or None if Sarvam can't tell
    said: str = ""  # their own words in Roman letters, to show. Empty if that didn't work


class Recorder:
    """Records the microphone between start() and stop().

    The sound stays in memory. It is never saved as a file.
    """

    def __init__(self):
        self._sound = bytearray()
        self._stream = None

    @property
    def is_recording(self):
        """False before start(), after stop(), or once the time limit is reached."""
        return self._stream is not None and self._stream.active

    def start(self):
        if self._stream is not None:
            raise RuntimeError("Already recording. Call stop() first.")
        self._sound = bytearray()
        stream = sd.RawInputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="int16", callback=self._add_sound
        )
        try:
            stream.start()
        except Exception:
            stream.close()
            raise
        self._stream = stream

    def _add_sound(self, new_sound, frames, time, status):
        """The microphone calls this many times a second with the newest bit of sound."""
        space_left = MAX_BYTES - len(self._sound)
        self._sound += bytes(new_sound)[:space_left]
        if len(self._sound) >= MAX_BYTES:
            raise sd.CallbackStop  # time limit reached, so stop listening

    def stop(self):
        """Turn the microphone off and return the recording as WAV sound."""
        if self._stream is None:
            raise RuntimeError("Not recording. Call start() first.")
        try:
            self._stream.stop()
        finally:
            self._stream.close()
            self._stream = None
        return make_wav(bytes(self._sound))


def make_wav(sound):
    """Pack raw sound as a WAV, so other programs know how to play it."""
    file = io.BytesIO()  # a file that exists only in memory
    with wave.open(file, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(BYTES_PER_SAMPLE)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(sound)
    return file.getvalue()


def to_english(recording):
    """Send a WAV recording to Sarvam and return what was said, in English and in the user's own words.

    Saaras gives one of them at a time, so we ask for both at once. The task needs only the English.
    """
    key = find_key()
    own_words = []
    writing = threading.Thread(target=write_own_words, args=(recording, key, own_words), daemon=True)
    writing.start()
    answer = ask_saaras(recording, key, "translate")
    text = (answer.get("transcript") or "").strip()
    if not text:
        raise ListenError("Kuch sunai nahi diya. Phir se boliye.")
    writing.join(OWN_WORDS_SECONDS)
    return Heard(text, answer.get("language_code"), "".join(own_words))


def find_key():
    load_dotenv(KEY_FILE)
    key = os.getenv("SARVAM_API_KEY", "").strip()
    if not key:
        raise ListenError("Sarvam ki API key nahi mili. .env mein SARVAM_API_KEY likhiye.")
    return key


def hear(recording, mode):
    """Only the words, in one way of writing. Empty when nobody said anything."""
    return (ask_saaras(recording, find_key(), mode).get("transcript") or "").strip()


def write_own_words(recording, key, own_words):
    """Runs in the background. When it fails, the task goes on without it."""
    try:
        own_words.append((ask_saaras(recording, key, "translit").get("transcript") or "").strip())
    except ListenError:
        pass


def ask_saaras(recording, key, mode):
    """mode is "translate" for English, or "translit" for the same words in Roman letters."""
    try:
        reply = requests.post(
            SARVAM_URL,
            headers={"api-subscription-key": key},
            files={"file": ("speech.wav", recording, "audio/wav")},
            data={"model": "saaras:v4", "mode": mode, "language_code": "unknown"},
            timeout=30,
        )
    except requests.RequestException as error:
        raise ListenError("Internet nahi chal raha. Check karke phir se boliye.") from error

    if reply.status_code != 200:
        problem = PROBLEMS.get(reply.status_code, "Kuch gadbad ho gayi. Phir se boliye.")
        raise ListenError(f"{problem} (code {reply.status_code})")
    return reply.json()
