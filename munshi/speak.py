"""Speak: reads text aloud with Sarvam's Bulbul."""

import base64
import io
import os
import re
import wave

import requests
import sounddevice as sd
from dotenv import load_dotenv

from munshi.listen import KEY_FILE, PROBLEMS

SARVAM_URL = "https://api.sarvam.ai/text-to-speech"
MODEL = "bulbul:v4-flash"
VOICES = {  # the names in the menu, and what Sarvam calls them
    "Roopa": "roopa_hi_narration",
    "Simran": "simran_hi_conversation",
    "Shreya": "shreya_hi_conversational",
    "Kabir": "kabir_hi_conversational",
    "Rahul": "rahul_hi_conversational",
}
USUAL_VOICE = "Roopa"
VOICE_FILE = KEY_FILE.with_name("voice.txt")  # remembers the choice. Git ignores it
HELLO = "नमस्ते, मैं मुंशी हूँ।"  # what a newly chosen voice says
PACE = 0.9  # 1 is normal. A little slower is easier to follow
LANGUAGES = {f"{code}-IN" for code in "bn en gu hi kn ml mr od pa ta te".split()}
USUAL_LANGUAGE = "hi-IN"

# Sarvam charges for every letter (2 rupees for 1,000), so there is a limit on one reading.
# Each part is paid for only when its turn comes, so stopping early also saves credits.
MOST_LETTERS = 2500
PART = 500


class SpeakError(Exception):
    """Something went wrong. The message is simple enough to show the user."""


def chosen_voice():
    """The name of the voice that the user chose in the menu."""
    try:
        name = VOICE_FILE.read_text("utf-8").strip()
    except OSError:  # nothing was chosen yet
        return USUAL_VOICE
    return name if name in VOICES else USUAL_VOICE


def choose_voice(name):
    VOICE_FILE.write_text(name, "utf-8")


def speak(text, language=USUAL_LANGUAGE, stopped=lambda: False):
    """Read the text aloud, and return when it is finished.

    stopped is asked many times a second. When it says True, the voice stops at once.
    Returns how many letters were not read, so 0 means that everything was.
    """
    parts = split(text)
    left = sum(len(part) for part in parts)
    room = MOST_LETTERS
    for part in parts:
        if stopped() or len(part) > room:
            break
        if not play(to_sound(part, language), stopped):
            break
        room -= len(part)
        left -= len(part)
    return left


def spoken_form(message, language=USUAL_LANGUAGE):
    """What to say of a message on the screen, or "" when it is better left silent."""
    text = re.sub(r"\s*(\([^()]*\)|\[[\d, ]+\])", "", message)  # the sources are only shown
    text = re.sub(r"^\s*- ", "", text, flags=re.M).strip()
    # Bulbul reads Hindi in Roman letters badly. Our own fixed messages are written like that.
    own_letters = re.search(r"[\u0900-\u0dff]", text)  # Devanagari and the other Indian scripts
    return text if own_letters or language == "en-IN" else ""


def split(text):
    """Cut the text into parts of at most PART letters, at the end of a sentence if possible."""
    parts = [""]
    for sentence in re.split(r"(?<=[.!?।])\s+|\n+", text.strip()):
        for start in range(0, len(sentence), PART):  # a very long sentence is cut where it must be
            piece = sentence[start : start + PART]
            if len(parts[-1]) + 1 + len(piece) <= PART:
                parts[-1] = f"{parts[-1]} {piece}".strip()
            else:
                parts.append(piece)
    return [part for part in parts if part.strip()]


def to_sound(text, language=USUAL_LANGUAGE):
    """Send the text to Bulbul and return its voice as WAV sound. This is what costs credits.

    It never tries again by itself, because the same text could then be charged twice.
    """
    load_dotenv(KEY_FILE)
    key = os.getenv("SARVAM_API_KEY", "").strip()
    if not key:
        raise SpeakError("Sarvam ki API key nahi mili. .env mein SARVAM_API_KEY likhiye.")

    try:
        reply = requests.post(
            SARVAM_URL,
            headers={"api-subscription-key": key},
            json={
                "text": text,
                "language_code": language if language in LANGUAGES else USUAL_LANGUAGE,
                "model": MODEL,
                "speaker": VOICES[chosen_voice()],
                "pace": PACE,
                "enable_preprocessing": True,  # says numbers and dates the way people do
            },
            timeout=30,
        )
    except requests.RequestException as error:
        raise SpeakError("Internet nahi chal raha, isliye bol nahi paya.") from error

    if reply.status_code != 200:
        problem = PROBLEMS.get(reply.status_code, "Kuch gadbad ho gayi, isliye bol nahi paya.")
        raise SpeakError(f"{problem} (code {reply.status_code})")
    return base64.b64decode(reply.json()["audios"][0])


def play(sound, stopped=lambda: False):
    """Play WAV sound through the speakers. Returns False if it was stopped before the end."""
    try:
        with wave.open(io.BytesIO(sound)) as wav, sd.RawOutputStream(
            samplerate=wav.getframerate(), channels=wav.getnchannels(), dtype="int16"
        ) as speakers:
            tenth = wav.getframerate() // 10  # a tenth of a second at a time, so it can stop quickly
            while piece := wav.readframes(tenth):
                if stopped():
                    speakers.abort()  # silent at once, without playing what is waiting
                    return False
                speakers.write(piece)
    except sd.PortAudioError as error:
        raise SpeakError("Speaker nahi chal raha. Check karke phir se boliye.") from error
    return True
