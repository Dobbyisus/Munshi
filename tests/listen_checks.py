"""Automatic checks for Listen. They use a pretend microphone and pretend replies,
so nothing is recorded, sent or charged. Run them from the project folder:

    .venv/bin/python -m unittest tests.listen_checks         (Mac)
    .venv\\Scripts\\python -m unittest tests.listen_checks     (Windows)
"""

import io
import time
import unittest
import wave
from unittest.mock import Mock, patch

import requests
import sounddevice as sd

from munshi import listen, window
from munshi.listen import Heard, ListenError


class PretendStream:
    """Stands in for the microphone."""

    def __init__(self, callback, **settings):
        self.callback = callback
        self.active = False

    def start(self):
        self.active = True

    def stop(self):
        self.active = False

    def close(self):
        pass

    def hear(self, seconds):
        for _ in range(seconds * 10):  # a tenth of a second at a time
            if not self.active:
                return
            try:
                self.callback(b"\x01\x02" * 1600, 1600, None, None)
            except sd.CallbackStop:
                self.active = False


class RecorderChecks(unittest.TestCase):
    def record(self, seconds):
        """Return how many seconds end up in the recording."""
        with patch.object(sd, "RawInputStream", PretendStream):
            recorder = listen.Recorder()
            recorder.start()
            recorder._stream.hear(seconds)
            recording = recorder.stop()
        with wave.open(io.BytesIO(recording)) as wav:
            self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (1, 2, 16000))
            return wav.getnframes() / wav.getframerate()

    def test_keeps_everything_said(self):
        self.assertEqual(self.record(5), 5)

    def test_stops_before_sarvams_limit(self):
        self.assertEqual(self.record(60), 29)


class SarvamChecks(unittest.TestCase):
    def ask(self, code=200, answer=None, error=None, key="pretend-key"):
        reply = Mock(status_code=code, json=lambda: answer)
        with patch.dict("os.environ", SARVAM_API_KEY=key):
            with patch.object(requests, "post", return_value=reply, side_effect=error):
                return listen.to_english(b"sound")

    def test_returns_text_and_language(self):
        heard = self.ask(answer={"transcript": " Show me ", "language_code": "hi-IN"})
        self.assertEqual(heard, Heard("Show me", "hi-IN", "Show me"))

    def test_problems_give_a_message(self):
        cases = {
            "sunai nahi": dict(answer={"transcript": ""}),
            "credits": dict(code=402),
            "API key nahi maani": dict(code=403),
            "zyada requests": dict(code=429),
            "gadbad": dict(code=500),
            "Internet": dict(error=requests.ConnectionError()),
            "API key nahi mili": dict(key=""),
        }
        for words, case in cases.items():
            with self.subTest(words), self.assertRaisesRegex(ListenError, words):
                self.ask(**case)


class WindowChecks(unittest.TestCase):
    def setUp(self):
        self.heard = []
        self.window = window.MunshiButton(on_heard=self.heard.append)
        self.window.recorder = Mock(is_recording=True)
        self.addCleanup(self.close_window)

    def close_window(self):
        self.window.show(window.READY)  # let the flower stop moving first
        time.sleep(0.1)
        self.window.root.update()
        self.window.close()

    def wait_for(self, state):
        end = time.monotonic() + 5
        while self.window.state != state and time.monotonic() < end:
            self.window.root.update()
            time.sleep(0.01)
        self.assertEqual(self.window.state, state)

    def test_press_speak_press_shows_the_text(self):
        answer = Heard("Show me the recipe", "hi-IN", "Mujhe recipe dikhao")
        with patch.object(window, "to_english", return_value=answer):
            self.window.press()
            self.assertEqual(self.window.state, window.LISTENING)
            self.window.press()
            self.assertEqual(self.window.state, window.THINKING)
            self.window.press()  # must be ignored while thinking
            self.assertEqual(self.window.state, window.THINKING)
            self.wait_for(window.READY)
        self.assertEqual(self.window.message, "Mujhe recipe dikhao")  # never the English
        self.assertEqual(self.heard, [answer])

    def test_time_limit_finishes_without_a_press(self):
        with patch.object(window, "to_english", return_value=Heard("Hello", "en-IN")):
            self.window.press()
            self.window.recorder.is_recording = False  # the recorder stopped by itself
            self.wait_for(window.READY)
        self.window.recorder.stop.assert_called_once()

    def test_a_problem_is_shown_and_not_passed_on(self):
        with patch.object(window, "to_english", side_effect=ListenError("Phir se boliye.")):
            self.window.press()
            self.window.press()
            self.wait_for(window.READY)
        self.assertEqual(self.window.message, "Phir se boliye.")
        self.assertEqual(self.heard, [])

    def test_dragging_moves_it_without_recording(self):
        def mouse(x, y):
            return Mock(x_root=x, y_root=y)

        self.window.root.update()
        self.window.mouse_down(mouse(500, 100))
        self.window.mouse_drag(mouse(400, 200))
        self.window.mouse_up(mouse(400, 200))
        self.assertEqual(self.window.state, window.READY)
        self.window.mouse_down(mouse(400, 200))
        self.window.mouse_drag(mouse(402, 201))  # a shaky click still counts
        self.window.mouse_up(mouse(402, 201))
        self.assertEqual(self.window.state, window.LISTENING)

    def test_no_microphone(self):
        self.window.recorder.start.side_effect = sd.PortAudioError("none")
        self.window.press()
        self.assertEqual(self.window.state, window.READY)
        self.assertIn("Microphone", self.window.message)


if __name__ == "__main__":
    unittest.main()
