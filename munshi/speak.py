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
VOICES = {  # the names in the menu, and what Sarvam calls them. They are made for Hindi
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
USUAL_LANGUAGE = "hi-IN"
DEEP = {"Kabir", "Rahul"}  # measured. In another language, a deep voice is replaced by a deep one
LANGUAGES = {  # what Bulbul can speak: the name, and a higher and a deeper voice made for it. Hindi has the menu
    "hi-IN": ("Hindi",),
    "en-IN": ("English", "roopa_en_conversational", "shubh_en_narration"),
    "bn-IN": ("Bengali", "roopa_bn_conversational", "arnab_bn_conversation"),
    "gu-IN": ("Gujarati", "pooja_gu_conversational", "bhavik_gu_conversation"),
    "kn-IN": ("Kannada", "chaitra_kn_conversation", "chetan_kn_conversation"),
    "ml-IN": ("Malayalam", "anagha_ml_companion", "midhun_ml_companion"),
    "mr-IN": ("Marathi", "ishita_mr_conversational", "nilesh_mr_conversation"),
    "od-IN": ("Odia", "rashmita_or_companion", "niranjan_or_companion"),
    "pa-IN": ("Punjabi", "harpreet_pa_narration", "anand_pa_conversation"),  # Sarvam has only deep ones
    "ta-IN": ("Tamil", "meenakshi_ta_narration", "gokul_ta_narration"),
    "te-IN": ("Telugu", "kavitha_te_conversation", "tarun_te_narration"),
}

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


def voice_for(language):
    """The user's own choice for Hindi, and a voice like it that is made for any other language."""
    name = chosen_voice()
    _, *voices = LANGUAGES.get(language, LANGUAGES[USUAL_LANGUAGE])
    return voices[name in DEEP] if voices else VOICES[name]


def answer_in(language):
    """The language to answer in: the one that was spoken, or Hindi when Bulbul can't speak that one. Saaras
    also understands Maithili, Urdu, Nepali and others, but nobody would hear an answer in them."""
    return language if language in LANGUAGES else USUAL_LANGUAGE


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
                "language_code": answer_in(language),
                "model": MODEL,
                "speaker": voice_for(language),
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
