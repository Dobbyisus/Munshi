"""Listen: turns the user's voice into English text."""

import io
import os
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

SARVAM_URL = "https://api.sarvam.ai/speech-to-text"
KEY_FILE = Path(__file__).parent.parent / ".env"

# What to tell the user when Sarvam refuses, by the number it replies with.
PROBLEMS = {
    402: "The Sarvam credits have run out.",
    403: "Sarvam did not accept the API key. Check SARVAM_API_KEY in .env.",
    429: "Too many requests just now. Wait a moment and try again.",
}


class ListenError(Exception):
    """Something went wrong. The message is simple enough to show the user."""


class Heard(NamedTuple):
    text: str  # what the user said, in English
    language: str | None  # what they spoke, such as "hi-IN", or None if Sarvam can't tell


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
    """Send a WAV recording to Sarvam and return what was said, in English."""
    load_dotenv(KEY_FILE)
    key = os.getenv("SARVAM_API_KEY", "").strip()
    if not key:
        raise ListenError("The Sarvam API key is missing. Add SARVAM_API_KEY to .env.")

    try:
        reply = requests.post(
            SARVAM_URL,
            headers={"api-subscription-key": key},
            files={"file": ("speech.wav", recording, "audio/wav")},
            data={"model": "saaras:v4", "mode": "translate", "language_code": "unknown"},
            timeout=30,
        )
    except requests.RequestException as error:
        raise ListenError("Could not reach Sarvam. Check the internet and try again.") from error

    if reply.status_code != 200:
        problem = PROBLEMS.get(reply.status_code, "Sarvam could not process the recording. Try again.")
        raise ListenError(f"{problem} (code {reply.status_code})")

    answer = reply.json()
    text = (answer.get("transcript") or "").strip()
    if not text:
        raise ListenError("I didn't hear any words. Please try again.")
    return Heard(text, answer.get("language_code"))
