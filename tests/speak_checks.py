"""Automatic checks for Speak. They use pretend speakers and pretend replies,
so nothing is played, sent or charged. Run them from the project folder:

    .venv/bin/python -m unittest tests.speak_checks         (Mac)
    .venv\\Scripts\\python -m unittest tests.speak_checks     (Windows)
"""

import base64
import unittest
from unittest.mock import MagicMock, Mock, patch

import requests
import sounddevice as sd

from munshi import speak
from munshi.listen import make_wav
from munshi.speak import SpeakError

ONE_SECOND = make_wav(b"\x01\x02" * 16000)


class SplitChecks(unittest.TestCase):
    def test_short_text_stays_whole(self):
        self.assertEqual(speak.split("  नमस्ते। आप कैसे हैं?\n"), ["नमस्ते। आप कैसे हैं?"])

    def test_long_text_is_cut_after_a_sentence_and_nothing_is_lost(self):
        text = " ".join(f"यह वाक्य {number} है।" for number in range(200))
        parts = speak.split(text)
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(len(part) <= speak.PART and part.endswith("।") for part in parts))
        self.assertEqual(" ".join(parts), text)

    def test_text_without_sentences_is_cut_too(self):
        parts = speak.split("a" * 1200)
        self.assertEqual("".join(parts), "a" * 1200)
        self.assertTrue(all(len(part) <= speak.PART for part in parts))

    def test_nothing_to_read(self):
        self.assertEqual(speak.split(" \n "), [])


class SpokenFormChecks(unittest.TestCase):
    def test_sources_and_dashes_are_only_shown(self):
        self.assertEqual(speak.spoken_form("- ठंड 29 दिसंबर से है (bbc.com; ndtv.in)।\n- कोहरा भी [1]"), "ठंड 29 दिसंबर से है।\nकोहरा भी")

    def test_hindi_in_roman_letters_stays_silent(self):
        self.assertEqual(speak.spoken_form("Calculator khul gaya hai."), "")
        self.assertEqual(speak.spoken_form("It gets cold on Tuesday.", "en-IN"), "It gets cold on Tuesday.")


class SpeakChecks(unittest.TestCase):
    def read(self, text, **pretend):
        with patch.object(speak, "to_sound", return_value=b"") as bought:
            with patch.object(speak, "play", **pretend):
                left = speak.speak(text)
        return left, bought.call_count

    def test_reads_everything(self):
        self.assertEqual(self.read("नमस्ते।", return_value=True), (0, 1))

    def test_empty_text_costs_nothing(self):
        self.assertEqual(self.read("  ", return_value=True), (0, 0))

    def test_stopping_does_not_pay_for_the_rest(self):
        left, bought = self.read("a" * 1500, side_effect=[True, False])
        self.assertEqual((left, bought), (1000, 2))

    def test_very_long_text_stops_at_the_limit(self):
        left, bought = self.read("a" * 10_000, return_value=True)
        self.assertEqual((left, bought), (7500, 5))


class PlayChecks(unittest.TestCase):
    def play(self, stopped):
        speakers = MagicMock()
        with patch.object(sd, "RawOutputStream") as stream:
            stream.return_value.__enter__.return_value = speakers
            stream.return_value.__exit__.return_value = False
            return speak.play(ONE_SECOND, stopped), speakers

    def test_plays_to_the_end(self):
        finished, speakers = self.play(lambda: False)
        self.assertTrue(finished)
        self.assertEqual(speakers.write.call_count, 10)

    def test_stops_at_once(self):
        finished, speakers = self.play(Mock(side_effect=[False, False, True]))
        self.assertFalse(finished)
        self.assertEqual(speakers.write.call_count, 2)
        speakers.abort.assert_called_once()

    def test_no_speakers(self):
        with patch.object(sd, "RawOutputStream", side_effect=sd.PortAudioError("none")):
            with self.assertRaisesRegex(SpeakError, "Speaker"):
                speak.play(ONE_SECOND)


@patch.object(speak, "load_dotenv", Mock())
@patch.dict("os.environ", {"SARVAM_API_KEY": "pretend"})
class SarvamChecks(unittest.TestCase):
    def ask(self, language="hi-IN", **pretend):
        with patch.object(speak.requests, "post", **pretend) as post:
            try:
                return speak.to_sound("नमस्ते", language), post
            finally:
                self.assertEqual(post.call_count, 1)  # never charged twice

    def test_returns_the_sound(self):
        reply = Mock(status_code=200, json=lambda: {"audios": [base64.b64encode(ONE_SECOND).decode()]})
        self.assertEqual(self.ask(return_value=reply)[0], ONE_SECOND)
        for asked, sent in (("ta-IN", "ta-IN"), ("fr-FR", "hi-IN"), (None, "hi-IN")):
            _, post = self.ask(asked, return_value=reply)
            self.assertEqual(post.call_args.kwargs["json"]["language_code"], sent)

    def test_problems_get_a_simple_message(self):
        with self.assertRaisesRegex(SpeakError, "credits"):
            self.ask(return_value=Mock(status_code=402))
        with self.assertRaisesRegex(SpeakError, "Internet"):
            self.ask(side_effect=requests.ConnectionError)

    def test_missing_key(self):
        with patch.dict("os.environ", {"SARVAM_API_KEY": ""}), self.assertRaisesRegex(SpeakError, "key"):
            speak.to_sound("नमस्ते")



class LanguageChecks(unittest.TestCase):
    def test_answers_in_the_spoken_language_with_a_voice_made_for_it(self):
        with patch.object(speak, "chosen_voice", return_value="Kabir"):  # a deep voice stays a deep one
            self.assertEqual((speak.answer_in("bn-IN"), speak.voice_for("bn-IN")), ("bn-IN", "arnab_bn_conversation"))
            self.assertEqual(speak.voice_for("hi-IN"), "kabir_hi_conversational")
        for unspoken in ("mai-IN", "ur-IN", None):  # understood, but Bulbul can't speak them
            self.assertEqual(speak.answer_in(unspoken), "hi-IN")


if __name__ == "__main__":
    unittest.main()
