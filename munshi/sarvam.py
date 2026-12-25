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


class SarvamError(Exception):
    """Sarvam could not answer."""


def call(path, body):
    load_dotenv(KEY_FILE)
    key = os.getenv("SARVAM_API_KEY", "").strip()
    if not key:
        raise SarvamError("SARVAM_API_KEY is missing from .env")

    for wait in [*WAITS, None]:
        try:
            reply = requests.post(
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


def think(messages, tools):
    """Ask 105B what to do next. It answers with at most one tool call."""
    answer = call(
        "chat/completions",
        {
            "model": "sarvam-105b",
            "messages": messages,
            "tools": tools,
            "tool_choice": "auto",  # "required" makes it answer without thinking at all
            "parallel_tool_calls": False,
            "max_tokens": 4000,  # its hidden thinking counts too, so leave plenty of room
            "reasoning_effort": "medium",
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
