"""Listen: turns the user's voice into English text."""

import io
import wave

import sounddevice as sd

SAMPLE_RATE = 16_000  # samples per second. Sarvam's speech model works best at this
BYTES_PER_SAMPLE = 2  # 16-bit sound
MAX_SECONDS = 29  # Sarvam accepts at most 30 seconds, so stop just before that
MAX_BYTES = MAX_SECONDS * SAMPLE_RATE * BYTES_PER_SAMPLE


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
