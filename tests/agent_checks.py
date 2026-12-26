"""Automatic checks for the loop and its safety rules. They use a pretend screen and
pretend replies, so nothing is clicked, sent or charged. Run them from the project folder:

    .venv\\Scripts\\python -m unittest tests.agent_checks
"""

import json
import time
import unittest
from unittest.mock import Mock, patch

from localdive.a11y.types import Element, Snapshot
from localdive.perception.windows import Window
from localdive.safety import policy

from munshi import agent, apps, choose, lookup, tools


def item(role, name, value=None, **more):
    return Element(1, role, name, value, more.pop("box", (10, 300, 50, 20)), **more)


class SafetyChecks(unittest.TestCase):
    def setUp(self):
        self.ask = Mock(return_value=True)
        self.computer = tools.Computer("a task", ask=self.ask)
        self.computer.opened = {7}
        nothing_missing = patch.object(tools, "missing_items", return_value=[])
        for name, value in (("page_area", (0, 173, 900, 900)), ("overwrite_warning", ["already exists"])):
            pretend = patch.object(tools, name, return_value=value)
            pretend.start()
            self.addCleanup(pretend.stop)
        nothing_missing.start()
        self.addCleanup(nothing_missing.stop)
        self.runtime = self.computer.runtime = Mock()
        self.look(Window(1, "Notes", "Notepad", 7))

    def look(self, window, *items):
        self.runtime.windows.target.return_value = window
        self.runtime.get_elements().snapshot.return_value = Snapshot("", "", items or (item("button", "Save"),), "uia")

    def test_only_reads_windows_it_opened(self):
        self.look(Window(2, "My bank details", "Excel", 99), item("button", "Secret"))
        seen = self.computer.use("read_screen", {})
        self.assertIn("not one I opened", seen)
        self.assertNotIn("Secret", seen)

    def test_still_knows_its_window_when_the_program_number_changes(self):
        self.computer.use("read_screen", {})
        self.look(Window(1, "Notes", "Notepad", 55), item("button", "Later"))
        self.assertIn("Later", self.computer.use("read_screen", {}))

    def test_stays_out_of_private_apps(self):
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), item("button", "Papa"))
        seen = self.computer.use("read_screen", {})
        self.assertIn("private app", seen)
        self.assertNotIn("Papa", seen)

    def test_never_shows_or_overwrites_the_users_text(self):
        self.look(Window(1, "Notes", "Notepad", 7), item("textbox", "Editor", "my private diary", focused=True))
        self.assertNotIn("diary", self.computer.use("read_screen", {}))
        with patch.object(tools.api, "type_text") as typed:
            self.assertIn("NOT DONE", self.computer.use("write", {"text": "hello"}))
        typed.assert_not_called()

    def test_emails_and_phone_numbers_are_hidden(self):
        self.look(Window(1, "Settings", "Settings", 7), item("button", "Asha asha.r@example.com"), item("text", "+91 98765 43210"), item("text", "Display is 540"))
        seen = self.computer.use("read_screen", {})
        for hidden in ("asha.r", "98765"):
            self.assertNotIn(hidden, seen)
        self.assertIn("540", seen)

    def test_browser_tabs_are_left_out(self):
        self.look(
            Window(1, "Private tab title", "Brave Browser", 7),
            item("tab", "Other tab", box=(5, 5, 9, 9)), item("button", "Bookmark", box=(5, 140, 9, 9)), item("link", "Weather"),
        )
        seen = self.computer.use("read_screen", {})
        self.assertIn("Weather", seen)
        for hidden in ("Other tab", "Bookmark", "Private tab title"):
            self.assertNotIn(hidden, seen)

    def test_paying_and_deleting_are_blocked_without_asking(self):
        for reason in (policy._PAY, policy._DELETE):
            def risky(**place):
                return {"ok": tools.api._task_confirmer.get()(f'Click "it"? {reason}'), "error": "no"}
            with self.subTest(reason), patch.object(tools.api, "click", risky):
                self.assertIn("never allowed", self.computer.use("click", {"items": "Save"}))
        self.ask.assert_not_called()

    def test_sending_asks_and_no_means_no(self):
        self.ask.return_value = False
        def risky(**place):
            yes = tools.api._task_confirmer.get()(f'Click "Send"? {policy._SEND}')
            return {"ok": yes, "error": "You said no, so nothing was done."}
        with patch.object(tools.api, "click", risky):
            self.assertIn("You said no", self.computer.use("click", {"items": "Save"}))
        self.ask.assert_called_once()

    def test_replacing_a_file_asks_first(self):
        self.ask.return_value = False
        self.look(Window(1, "Save", "Notepad", 7), item("text", "news.txt already exists."), item("button", "Yes"))
        with patch.object(tools.api, "click") as clicked:
            self.assertIn("does not want to replace", self.computer.use("click", {"items": "Yes"}))
        clicked.assert_not_called()

    def test_wrong_text_is_not_called_a_success(self):
        self.look(Window(1, "Notes", "Notepad", 7), item("textbox", "Editor", "", focused=True))
        with patch.object(tools.api, "type_text", return_value={"ok": True}):  # says ok, wrote nothing
            self.assertIn("NOT DONE", self.computer.use("write", {"text": "hello"}))

    def test_greyed_out_items_are_not_swapped_for_another(self):
        self.look(Window(1, "Calc", "Calc", 7), item("button", "Clear", enabled=False), item("button", "Functions"))
        with patch.object(tools.api, "click") as clicked:
            self.assertIn("greyed out", self.computer.use("click", {"items": "Clear"}))
        clicked.assert_not_called()

    def test_does_not_write_the_same_text_twice(self):
        self.computer.written = ["hello"]
        self.look(Window(1, "Notes", "Notepad", 7), item("textbox", "Editor", "hello", focused=True))
        with patch.object(tools.api, "type_text") as typed:
            self.assertIn("already there", self.computer.use("write", {"text": "hello"}))
        typed.assert_not_called()

    def test_clicks_a_list_and_stops_when_the_screen_changes(self):
        self.look(Window(1, "Calc", "Calc", 7), item("button", "Four"), item("button", "Five"))
        with patch.object(tools.api, "click", return_value={"ok": True, "summary": "Clicked."}) as clicked:
            happened = self.computer.use("click", {"items": ["Four", "Five", "Pay", "Four"]})
        self.assertEqual(clicked.call_count, 2)
        self.assertIn("Stopped before 'Pay'", happened)

    def test_remembers_what_the_last_app_showed(self):
        self.computer.opened = {7, 8}
        self.look(Window(1, "Calc", "Calculator", 7), item("text", "Display is 540"))
        self.computer.use("read_screen", {})
        self.look(Window(2, "Notes", "Notepad", 8), item("textbox", "Editor", ""))
        seen = self.computer.use("read_screen", {})
        self.assertIn("SCREEN NOW: Notepad", seen)
        self.assertIn("OTHER WINDOWS, as you left them:\nCalculator\ntext: Display is 540", seen)

    def test_a_failure_still_shows_the_screen(self):
        self.look(Window(1, "Calc", "Calc", 7), item("button", "Four", enabled=False))
        happened = self.computer.use("click", {"items": ["Four"]})
        self.assertTrue(happened.startswith("NOT DONE"))
        self.assertIn("button: Four", happened)

    def test_other_keys_are_refused(self):
        with patch.object(tools.api, "press_keys") as pressed:
            self.assertIn("NOT DONE", self.computer.use("press", {"key": "alt+f4"}))
        pressed.assert_not_called()


class SourceChecks(unittest.TestCase):
    def setUp(self):
        self.computer = tools.Computer("a task", ask=Mock())
        self.computer.found = [lookup.Found("BBC Hindi, 5:41 PM", "It rained."), lookup.Found("The Hindu, 6 PM", "It snowed.")]

    def test_numbers_become_names(self):
        self.assertEqual(self.computer.with_sources("- It rained. [1]"), "- It rained. (BBC Hindi, 5:41 PM)")

    def test_refuses_a_made_up_number(self):
        with self.assertRaises(tools.Refused):
            self.computer.with_sources("- It rained. [9]")

    def test_other_text_is_left_alone(self):
        self.computer.found = []
        self.assertEqual(self.computer.with_sources("Buy milk [2]"), "Buy milk [2]")


class LookupChecks(unittest.TestCase):
    def test_only_public_websites(self):
        for address in ("http://127.0.0.1", "http://192.168.1.1", "file:///C:/secret.txt", "http://localhost"):
            with self.subTest(address), self.assertRaises(lookup.LookupFailed):
                lookup.check_public(address)

    def test_only_stories_from_the_last_day(self):
        now = time.gmtime()
        old = time.gmtime(time.time() - 3 * 86400)
        entries = [{"title": "New", "published_parsed": now}, {"title": "Old", "published_parsed": old}, {"title": "No time"}]
        found = lookup.newest_stories("X", [Entry(e) for e in entries])
        self.assertEqual([f.text for f in found], ["New. "])


class Entry(dict):
    """feedparser's stories can be read both ways: entry["title"] and entry.title."""

    __getattr__ = dict.get


class AppChecks(unittest.TestCase):
    def find(self, wanted, names, scores=()):
        """scores are what Prism would say: {name: probability}."""
        def prism(question, options, about):
            chances = [(n, dict(scores).get(option, 0.0)) for n, option in enumerate(options)]
            return sorted(chances, key=lambda pair: pair[1], reverse=True)
        with patch.object(apps, "rank", side_effect=prism) as asked:
            return *apps.find_app(wanted, names), asked.call_count

    def test_an_exact_name_needs_no_ai_in_any_language(self):
        for wanted, name in (("photos", "Photos"), ("Rechner", "Rechner"), ("कैलकुलेटर", "कैलकुलेटर"), ("paint app", "Paint")):
            with self.subTest(wanted):
                self.assertEqual(self.find(wanted, ["Other", name]), (name, [], 0))

    def test_offers_names_instead_of_guessing(self):
        name, closest, _ = self.find("music", ["Paint", "Player", "Radio"], {"Player": 0.5, "Radio": 0.4})
        self.assertIsNone(name)
        self.assertEqual(closest[:2], ["Player", "Radio"])

    def test_works_with_any_number_of_apps(self):
        many = [f"App {n}" for n in range(1200)]
        self.assertEqual(self.find("the last one", many, {"App 1199": 0.9})[0], "App 1199")

    def test_leaves_out_what_is_not_an_app(self):
        found = apps.real_apps([("Paint", "a!b"), ("Site", "https://x.com"), ("Help", "x.chm"), ("Uninstall Paint", "c"), ("Paint", "second")])
        self.assertEqual(found, {"Paint": "a!b"})

    def test_knows_an_apps_window_but_not_a_page_about_it(self):
        window = lambda title: Window(1, title, "", 1)
        self.assertTrue(apps.is_window_of(window("Letter - Word"), "Word"))
        self.assertFalse(apps.is_window_of(window("How to use Word - Firefox"), "Word"))


class ChooseChecks(unittest.TestCase):
    def test_exact_name_needs_no_ai(self):
        with patch.object(choose, "choose") as prism:
            found, _ = choose.find_item("save", [item("button", "Save"), item("button", "Open")], "")
        self.assertEqual(found.name, "Save")
        prism.assert_not_called()

    def test_clicks_nothing_when_prism_says_none(self):
        with patch.object(choose, "choose", side_effect=lambda q, options, a: (len(options) - 1, 0.9)):
            found, _ = choose.find_item("New", [item("button", "File"), item("button", "Edit")], "")
        self.assertIsNone(found)

    def test_clicks_nothing_when_unsure(self):
        with patch.object(choose, "choose", return_value=(0, 0.4)):
            found, _ = choose.find_item("the thing", [item("button", "A"), item("button", "B")], "")
        self.assertIsNone(found)


class LoopChecks(unittest.TestCase):
    def run_with(self, *calls, happened="ok\nSCREEN NOW: x", done=0.9, left=0.0):
        replies = [
            {"tool_calls": [{"id": str(n), "type": "function",
                             "function": {"name": name, "arguments": json.dumps(arguments)}}]}
            for n, (name, arguments) in enumerate(calls)
        ]
        turns = iter(replies)
        answer = lambda *arguments: next(turns)
        with patch.object(agent, "think", answer), patch.object(agent, "closing_message", answer), patch.object(agent, "watch_escape"), \
             patch.object(agent, "nothing_left", return_value=left), patch.object(agent, "looks_done", return_value=done), patch.object(agent, "Computer") as computer:
            computer.return_value.use.return_value = happened
            computer.return_value.with_sources = lambda text: text
            return agent.run("a task", show=lambda line: None)

    def test_finishes(self):
        result = self.run_with(("open", {"name": "Notepad"}), ("finish", {"worked": True, "message": "Ho gaya"}))
        self.assertEqual(result, agent.Result(True, "Ho gaya", 2))

    def test_stops_at_once_when_nothing_is_left(self):
        calls = (("open", {"name": "Notepad"}), ("finish", {"worked": True, "message": "Ho gaya"}))
        self.assertEqual(self.run_with(*calls, left=0.9), agent.Result(True, "Ho gaya", 1))

    def test_goes_on_when_prism_doubts_the_message(self):
        calls = (("open", {"name": "Notepad"}), ("finish", {"worked": True, "message": "Ho gaya"}),
                 ("finish", {"worked": False, "message": "Nahi hua"}))
        self.assertEqual(self.run_with(*calls, left=0.9, done=0.1).message, "Nahi hua")

    def test_a_plain_answer_is_a_finish(self):
        self.assertEqual(agent.read_reply({"content": " 540 "}), ("finish", {"worked": True, "message": "540"}))

    def test_asks_again_without_a_tool(self):
        finish = {"id": "1", "type": "function", "function": {"name": "finish", "arguments": '{"worked": false, "message": "ok"}'}}
        with patch.object(agent, "think", side_effect=[{"content": ""}, {"tool_calls": [finish]}]), \
             patch.object(agent, "watch_escape"), patch.object(agent, "Computer"):
            self.assertEqual(agent.run("a task", show=lambda line: None).message, "ok")

    def test_never_claims_success_without_doing_anything(self):
        finish = ("finish", {"worked": True, "message": "Ho gaya"})
        self.assertFalse(self.run_with(finish, finish, finish).worked)

    def test_never_claims_success_when_prism_disagrees(self):
        finish = ("finish", {"worked": True, "message": "Ho gaya"})
        self.assertFalse(self.run_with(("open", {"name": "Notepad"}), finish, finish, finish, done=0.1).worked)

    def test_stops_when_stuck(self):
        result = self.run_with(*[("click", {"items": ["x"]})] * 5, happened="NOT DONE: no")
        self.assertEqual((result.worked, result.steps), (False, 3))

    def test_the_question_has_the_steps_and_the_screen(self):
        asked = agent.question("a task", "hi-IN", [("open", {"name": "X"}, "X is open.")], "X is open.\nSCREEN NOW: X\nbutton: Go")
        for part in ("TASK: a task", "X is open.", "button: Go", "hi-IN"):
            self.assertIn(part, str(asked))


if __name__ == "__main__":
    unittest.main()
