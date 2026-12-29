"""Automatic checks for joining the voice button to the tasks. They use a pretend task,
so nothing is recorded, sent, clicked or charged. Run them from the project folder:

    .venv/bin/python -m unittest tests.voice_checks         (Mac)
    .venv\\Scripts\\python -m unittest tests.voice_checks     (Windows)
"""

import logging
import sys
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from munshi import ears, voice, window
from munshi.listen import Heard
from munshi.voice import Voice
from munshi.window import LISTENING, READY, RED, SPEAKING, WORKING


class VoiceChecks(unittest.TestCase):
    def setUp(self):
        self.asked = []  # what the pretend task was given
        self.finish = threading.Event()  # the pretend task waits for this
        self.result = SimpleNamespace(worked=True, message="Ho gaya.")
        self.voice = Voice(self.pretend_task)
        self.button = self.voice.button
        self.button.recorder = Mock(is_recording=True)
        self.addCleanup(self.close_button)

    def pretend_task(self, request, language):
        self.asked.append((request, language))
        self.assertIsNot(threading.current_thread(), threading.main_thread())
        self.finish.wait(5)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result

    def close_button(self):
        self.finish.set()
        self.button.show(READY)  # let the flower stop moving first
        self.keep_going(0.15)
        self.button.close()

    def keep_going(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.button.root.update()
            time.sleep(0.01)

    def wait_for(self, state):
        end = time.monotonic() + 5
        while self.button.state != state and time.monotonic() < end:
            self.keep_going(0.02)
        self.assertEqual(self.button.state, state)

    def speak(self, text="Open Calculator", language="hi-IN"):
        """Click, speak, click, and wait until the task has started."""
        with patch.object(window, "to_english", return_value=Heard(text, language, "Calculator kholo")):
            self.button.press()
            self.button.press()
            self.wait_for(WORKING)

    def test_a_spoken_request_gets_done(self):
        self.speak()
        self.assertIn("Calculator kholo", self.button.message)
        self.assertNotIn("Open Calculator", self.button.message)
        self.finish.set()
        self.wait_for(READY)
        self.assertEqual(self.asked, [("Open Calculator", "hi-IN")])
        self.assertEqual(self.button.message, "Ho gaya.")

    def test_the_answer_is_said_and_only_its_label_is_shown(self):
        self.result = SimpleNamespace(worked=True, message="Ho gaya.", label="Calculator khul gaya")
        talking, quiet = threading.Event(), threading.Event()
        self.voice.say = Mock(side_effect=lambda *what: talking.set() or quiet.wait(5))
        self.speak()
        self.finish.set()
        while not talking.is_set() or self.button.message != "Calculator khul gaya":
            self.keep_going(0.02)
        self.button.press()  # it must not record its own voice
        self.assertEqual(self.button.state, SPEAKING)
        quiet.set()
        self.wait_for(READY)
        self.voice.say.assert_called_once_with("Ho gaya.", "hi-IN")
        self.assertEqual(self.button.message, "Calculator khul gaya")

    def test_an_answer_that_could_not_be_said_is_shown(self):
        self.voice.say = Mock(return_value=False)
        self.speak()
        self.finish.set()
        self.wait_for(READY)
        self.assertEqual(self.button.message, "Ho gaya.")

    def test_what_was_read_aloud_already_is_not_said_again(self):
        self.voice.say = Mock()
        self.result = SimpleNamespace(worked=True, message="Padh diya.", said=True)
        self.speak()
        self.finish.set()
        self.wait_for(READY)
        self.voice.say.assert_not_called()

    def test_the_button_keeps_moving_and_ignores_clicks_while_working(self):
        self.speak()
        moves = self.button.moves
        self.button.press()
        self.keep_going(0.3)
        self.assertEqual(self.button.state, WORKING)
        self.assertGreater(self.button.moves, moves)
        self.assertEqual(len(self.asked), 1)

    def test_a_failed_task_is_shown_in_red(self):
        self.result = SimpleNamespace(worked=False, message="App nahi mila.")
        self.speak()
        self.finish.set()
        with patch.object(self.button, "show", wraps=self.button.show) as show:
            self.wait_for(READY)
        show.assert_called_once_with(READY, "App nahi mila.", RED)

    def test_after_a_crash_the_user_can_try_again(self):
        self.result = ValueError("pretend crash")
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        self.speak()
        self.finish.set()
        self.wait_for(READY)
        self.assertIn("Phir se boliye", self.button.message)
        self.result = SimpleNamespace(worked=True, message="Ab ho gaya.")
        self.speak("Open Notepad")
        self.wait_for(READY)
        self.assertEqual(self.button.message, "Ab ho gaya.")

    def test_unknown_language_becomes_hindi(self):
        self.speak(language=None)
        self.assertEqual(self.asked, [("Open Calculator", "hi-IN")])

    def test_no_message_still_tells_the_user(self):
        self.result = SimpleNamespace(worked=True, message="")
        self.speak()
        self.finish.set()
        self.wait_for(READY)
        self.assertEqual(self.button.message, "Kaam ho gaya.")

    def call(self, what, *more):
        """The ears heard something."""
        self.voice.sounds.put((what, *more))
        self.voice.check_ears()

    def test_calling_it_while_it_works_pauses_the_task_and_adds_to_it(self):
        self.speak()
        task = Mock(stopped=False)
        self.voice.steering.attach(task)
        self.call(ears.HEARD_NAME)
        self.assertEqual(self.button.state, LISTENING)
        task.pause.assert_called_once()
        self.call(voice.UNDERSTOOD, Heard("Add eggs too", "hi-IN", "Munshi, ande bhi jodo"))
        self.assertEqual((self.button.state, self.voice.steering.take()), (WORKING, ["Add eggs too"]))
        task.resume.assert_called_once()
        self.assertEqual(len(self.asked), 1)  # the same task goes on

    def test_a_false_alarm_changes_nothing(self):
        self.speak()
        before = self.button.message
        self.call(ears.HEARD_NAME)
        self.call(ears.NOTHING)
        self.assertEqual((self.button.state, self.button.message, self.voice.steering.held), (WORKING, before, False))

    def test_only_its_own_name_wakes_it(self):
        self.assertEqual(ears.meant_for_munshi(Heard("Hey Munshi, open Paint", None, "Are Munshi, Paint kholo"), False, True), "Open Paint")
        self.assertIsNone(ears.meant_for_munshi(Heard("Mansi told me to come", None, "Mansi ne bola aana"), True, True))
        self.assertEqual(ears.meant_for_munshi(Heard("I go to Mumbai. Munshi, stop", None, "Mumbai jaana hai. Munshi, ruko"), True, True), "Stop")

    def test_can_listen_again_afterwards(self):
        self.speak()
        self.finish.set()
        self.wait_for(READY)
        self.button.press()
        self.assertEqual(self.button.state, LISTENING)



@unittest.skipUnless(sys.platform == "win32", "real tasks need Windows")
class StartChecks(unittest.TestCase):
    def start(self, problem):
        with patch.object(sys, "argv", ["voice"]), patch.object(sys, "stdout", Mock()), patch.object(voice, "Voice") as flower:
            with patch("munshi.__main__.problem_with_setup", return_value=problem):
                return voice.main(), flower().run.called

    def test_a_wrong_key_is_found_before_the_user_speaks(self):
        self.assertEqual(self.start("Your key is wrong."), (1, False))

    def test_the_flower_opens_when_all_is_well(self):
        self.assertEqual(self.start(None), (0, True))


if __name__ == "__main__":
    unittest.main()
