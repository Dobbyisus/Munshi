"""Run Munshi from the keyboard: type a request and watch it work.

    .venv\\Scripts\\python -m munshi

To speak instead of typing, run munshi/voice.py.
"""

import sys
import time

EXAMPLES = [
    "Calculator mein 1275 guna 16 karo, phir jawab Notepad mein likh do",
    "मुझे आज की news बताओ और points में लिख दो",
    "Settings mein text ka size badhane wali jagah kholo, par kuch badalna mat",
    "Notepad mein ek naya note banao: kal subah 9 baje doctor ke paas jaana hai",
]
WELCOME = """
==============================  MUNSHI  ==============================
Ask for something in Hindi, Hinglish or English. Munshi works out the
steps and does them on your screen.

NOTE: This window is for typing. To speak instead, close it and run this
in the Munshi folder: .venv\\Scripts\\python -m munshi.voice

- While it works, keep your hands off the mouse and keyboard.
- Press Escape twice quickly to stop it. If you move the mouse, it
  waits until you are done.
- It can use any app, and it asks before anything hard to undo, such
  as paying, deleting or sending.
- The text of the windows it uses is sent to Sarvam, and sometimes the
  names of your installed apps. When it is stuck, it also sends a
  picture of the window. Close anything private first.
======================================================================
"""


def problem_with_setup():
    """Return what is wrong, in simple words, or None when Munshi can start."""
    if sys.platform != "win32":
        return "Munshi controls Windows apps, so it needs a Windows PC."
    from munshi.sarvam import SarvamError, choose

    try:  # one tiny question, to find a missing or wrong key before the first task
        choose("Is this a test?", ["yes", "no"], "This is a test.")
    except SarvamError as error:
        if "403" in str(error) or "missing" in str(error):
            return "Your Sarvam API key is missing or wrong. Put it in the file .env, then start again."
        return f"Sarvam did not answer. Check your internet, then start again.\n({error})"
    return None


def ask_for_request():
    """Return what the user typed, the example they chose, or None to quit."""
    print("\nType a request, or a number to try an example:")
    for number, example in enumerate(EXAMPLES, 1):
        print(f"  {number}. {example}")
    try:
        typed = input("\nYour request (or q to quit): ").strip()
    except (EOFError, KeyboardInterrupt):
        return None
    if typed.lower() in ("q", "quit", "exit"):
        return None
    if typed.isdigit() and 1 <= int(typed) <= len(EXAMPLES):
        return EXAMPLES[int(typed) - 1]
    return typed


def do(request):
    from munshi import agent

    print(f"\nWorking on: {request}\nHands off the mouse and keyboard, please.\n")
    time.sleep(2)
    started = time.monotonic()
    result = agent.run(request)
    print(f"\n{'DONE' if result.worked else 'NOT DONE'}: {result.message}")
    print(f"({result.steps} steps, {time.monotonic() - started:.0f} seconds)")


def main():
    for stream in (sys.stdin, sys.stdout):
        stream.reconfigure(encoding="utf-8")  # so Hindi shows correctly
    print(WELCOME)
    problem = problem_with_setup()
    if problem:
        print(problem)
        return 1
    while (request := ask_for_request()) is not None:
        if not request:
            continue
        try:
            do(request)
        except Exception as error:  # keep going, so one bad task doesn't end the program
            print(f"\nNOT DONE: something went wrong ({type(error).__name__}: {error})")
    print("\nPhir milenge!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
