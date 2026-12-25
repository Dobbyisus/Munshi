"""Speak a Hindi or Hinglish sentence and see it in English.

This sends the recording to Sarvam and uses a few credits, so don't say anything
private. Run it from the project folder:

    .venv/bin/python -m tests.english_test         (Mac)
    .venv\\Scripts\\python -m tests.english_test     (Windows)
"""

import time

from munshi.listen import ListenError, Recorder, to_english

SECONDS = 6


def main():
    print("Your recording will be sent to Sarvam. Try: Aloo paratha ki recipe dikhao aur likh lo")
    input(f"Press Enter, then speak for {SECONDS} seconds... ")

    recorder = Recorder()
    recorder.start()
    print("Recording. Speak now!")
    time.sleep(SECONDS)
    recording = recorder.stop()

    print("Asking Sarvam...")
    started = time.monotonic()
    try:
        heard = to_english(recording)
    except ListenError as problem:
        print("FAIL:", problem)
        return
    print("English: ", heard.text)
    print("Language:", heard.language)
    print(f"Took {time.monotonic() - started:.1f} seconds. PASS if the English is right.")


if __name__ == "__main__":
    main()
