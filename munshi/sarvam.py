"""One place that talks to the models on Sarvam's API."""

import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

ADDRESS = "https://api.sarvam.ai/v2/"
# Chooses every step. In our live test Gemma 4 was faster and steadier than "sarvam-105b",
# which also works here.
STEP_MODEL = os.getenv("MUNSHI_STEP_MODEL", "gemma4")
THINKING = {"glm5.3-flash": "low"}  # it always thinks first, so keep that short
MESSAGE_MODEL = "sarvam-105b-conversations"  # writes the closing message to the user
KEY_FILE = Path(__file__).parent.parent / ".env"
WAITS = [2, 6]  # seconds before the second and third try
BUSY = {429, 500, 502, 503}  # worth trying again
line = requests.Session()  # stays connected between questions, which saves about 0.3 seconds each


class SarvamError(Exception):
    """Sarvam could not answer."""


def call(path, body):
    load_dotenv(KEY_FILE)
    key = os.getenv("SARVAM_API_KEY", "").strip()
    if not key:
        raise SarvamError("SARVAM_API_KEY is missing from .env")

    for wait in [*WAITS, None]:
        try:
            reply = line.post(
                ADDRESS + path, headers={"api-subscription-key": key}, json=body, timeout=60
            )
        except requests.RequestException as error:
            problem = f"no connection ({type(error).__name__})"
        else:
            if reply.status_code == 200:
                return reply.json()
            problem = f"code {reply.status_code}: {reply.text[:200]}"
            if reply.status_code not in BUSY:
                break
        if wait is not None:
            time.sleep(wait)
    raise SarvamError(problem)


SHORT, LONG = 1500, 4000  # tokens for one answer


def think(messages, tools, room=LONG):
    """Ask the step model what to do next. It answers with at most one tool call."""
    return _chat(STEP_MODEL, messages, tools, room, tool_choice="auto")


def closing_message(messages, tools):
    """Ask Sarvam's fast 105B for the last message to the user. There is nothing to decide."""
    return _chat(MESSAGE_MODEL, messages, tools, SHORT, tool_choice="required")


def _chat(model, messages, tools, room, tool_choice):
    effort = {"reasoning_effort": THINKING[model]} if model in THINKING else {}
    answer = call(
        "chat/completions",
        {
            **effort,
            "model": model,
            "messages": messages,
            "tools": tools,
            "tool_choice": tool_choice,
            "parallel_tool_calls": False,
            "max_tokens": room,
            "temperature": 0.1,  # low, so it does the same thing more often
        },
    )
    return answer["choices"][0]["message"]


def rank(question, options, about):
    """Ask Prism to compare the options. Returns (position, probability) pairs, best first."""
    answer = call(
        "systemone",
        {
            "model": "sarvam-prism",
            "state": about,
            "questions": {
                "pick": {
                    "type": "choice",
                    "instructions": question,
                    "criteria": {str(number): text for number, text in enumerate(options)},
                }
            },
        },
    )["answers"]["pick"]["probabilities"]
    return sorted(((int(n), p) for n, p in answer.items()), key=lambda pair: pair[1], reverse=True)


def choose(question, options, about):
    """Ask Prism to pick one of the options. Returns its position and its probability."""
    return rank(question, options, about)[0]
