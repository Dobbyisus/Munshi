"""Record 5 seconds from the microphone and play it back.

Nothing is saved or sent anywhere. Run it from the project folder:

    .venv/bin/python -m tests.listen_test         (Mac)
    .venv\\Scripts\\python -m tests.listen_test     (Windows)
"""

import array
import io
import time
import wave

import sounddevice as sd

from munshi.listen import Recorder

SECONDS = 5


def play(wav_bytes):
    with wave.open(io.BytesIO(wav_bytes)) as wav:
        sound = wav.readframes(wav.getnframes())
        with sd.RawOutputStream(samplerate=wav.getframerate(), channels=1, dtype="int16") as speaker:
            speaker.write(sound)
    return sound


def main():
    print("Microphone:", sd.query_devices(kind="input")["name"])
    input("Press Enter, then speak for 5 seconds... ")

    recorder = Recorder()
    recorder.start()
    print("Recording. Speak now!")
    time.sleep(SECONDS)
    recording = recorder.stop()

    print("Playing it back...")
    sound = play(recording)

    loudest = max((abs(sample) for sample in array.array("h", sound)), default=0)
    if loudest == 0:
        print("FAIL: only silence was recorded. Check the microphone and its permission.")
    else:
        print(f"Recorded sound. Loudest point: {loudest / 32768:.0%}")
        print("PASS if you heard your voice clearly.")


if __name__ == "__main__":
    main()
