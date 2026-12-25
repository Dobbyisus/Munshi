"""One place that talks to Sarvam's 105B and Prism."""

import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

ADDRESS = "https://api.sarvam.ai/v2/"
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


SHORT, LONG = 1500, 4000  # tokens for one answer. Its hidden thinking counts too


def think(messages, tools, room=LONG, quick=False):
    """Ask 105B what to do next. It answers with at most one tool call.

    Now and then it thinks until its room is used up and answers nothing. With SHORT
    that costs about 3 seconds instead of 9. quick skips the thinking, for when there is
    nothing to decide.
    """
    answer = call(
        "chat/completions",
        {
            "model": "sarvam-105b",
            "messages": messages,
            "tools": tools,
            # "required" makes it answer without thinking at all
            "tool_choice": "required" if quick else "auto",
            "parallel_tool_calls": False,
            "max_tokens": room,
            "reasoning_effort": "low",
            "temperature": 0.3,  # low, so it does the same thing more often
        },
    )
    return answer["choices"][0]["message"]


def choose(question, options, about):
    """Ask Prism to pick one of the options. Returns its position and its probability."""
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
    )["answers"]["pick"]
    return int(answer["choice"]), answer["probabilities"][answer["choice"]]
