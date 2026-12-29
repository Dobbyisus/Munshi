"""Automatic checks for the loop and its safety rules. They use a pretend screen and
pretend replies, so nothing is clicked, sent or charged. Run them from the project folder:

    .venv\\Scripts\\python -m unittest tests.agent_checks
"""

import itertools
import json
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from localdive.a11y.types import Element
from localdive.perception.windows import Window
from localdive.safety import policy
from PIL import Image, ImageDraw

from munshi.steering import Steering
from munshi import agent, apps, choose, eyes, lookup, shapes, tools


def item(role, name, value=None, **more):
    return Element(1, role, name, value, more.pop("box", (10, 300, 50, 20)), **more)


class SafetyChecks(unittest.TestCase):
    def setUp(self):
        self.ask = Mock(return_value=True)
        self.computer = tools.Computer("a task", ask=self.ask)
        for name, value in (("overwrite_warning", ["already exists"]), ("zoom", 1), ("wait_until_still", None), ("WRITE_SECONDS", 0), ("NEXT_SECONDS", 0), ("on_top", True)):
            pretend = patch.object(tools, name, 0) if value == 0 else patch.object(tools, name, return_value=value)
            pretend.start()
            self.addCleanup(pretend.stop)
        self.runtime = self.computer.runtime = Mock()
        self.hands = self.runtime.get_actuator()
        self.runtime.get_elements().further.return_value = []
        self.runtime.get_elements().covering.return_value = ""
        changes = patch.object(tools.Computer, "_touch", lambda computer, act: act() or True)
        changes.start()
        self.addCleanup(changes.stop)
        self.look(Window(1, "Notes", "Notepad", 7))

    def look(self, window, *items):
        self.runtime.windows.target.return_value = window
        self.runtime.get_elements().look.return_value = items or (item("button", "Save"),)

    def test_can_use_any_window_and_chat_app(self):
        for title, app in (("Report", "Excel"), ("WhatsApp", "WhatsApp"), ("Inbox", "Brave Browser")):
            self.look(Window(2, title, app, 99), item("button", "Papa"))
            with self.subTest(app):
                self.assertIn("Papa", self.computer.use("read_screen", {}))
        self.ask.assert_not_called()

    def test_a_bank_page_is_used_only_if_the_user_agrees(self):
        self.ask.return_value = False
        self.look(Window(3, "My Bank", "Brave", 7), item("button", "Balance 500"))
        for _ in range(2):
            self.assertNotIn("Balance", self.computer.use("read_screen", {}))
        self.ask.assert_called_once()

    def test_adds_to_the_users_text_without_replacing_it(self):
        self.look(Window(1, "Notes", "Notepad", 7), item("textbox", "Editor", "my diary", focused=True))
        self.assertIn("not yours: my diary", self.computer.use("read_screen", {}))
        self.computer.use("write", {"text": "hello"})
        self.runtime.get_actuator().press_keys.assert_called_once_with(["ctrl", "end"])

    def test_replacing_a_page_of_the_users_text_asks_first(self):
        self.ask.return_value = False
        self.look(Window(1, "Notes", "Notepad", 7), item("textbox", "Editor", "one\ntwo", focused=True))
        self.assertIn("wants to keep", self.computer.use("write", {"text": "hello", "replace": True}))
        self.hands.type_text.assert_not_called()

    def test_a_file_name_is_not_a_website(self):
        """"news.txt" was refused again and again, because there is no such website."""
        self.look(Window(1, "Save as", "Notepad", 7), item("combobox", "File name:", "news.txt", focused=True))
        with patch.object(lookup.socket, "getaddrinfo", side_effect=OSError):
            self.assertIn("Written", self.computer.use("write", {"text": "news.txt", "box": "File name:", "replace": True}))
            for address in ("https://news.txt", "news.txt/today"):  # these can only be websites
                with self.subTest(address):
                    self.assertIn("does not exist", self.computer.use("write", {"text": address}))
        with patch.object(lookup.socket, "getaddrinfo", return_value=[(0, 0, 0, "", ("192.168.1.1", 0))]):
            self.assertIn("only public websites", self.computer.use("write", {"text": "router.home"}))

    def test_an_old_message_with_the_same_words_is_not_the_new_one(self):
        old = "Kal milte hain, " * 10
        bubble = item("text", old[:120], old, box=(10, 100, 40, 10))  # smaller than the box
        empty = item("textbox", "Type a message to Papa", "", focused=True)
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), bubble, empty)
        self.assertIn("NOT DONE", self.computer.use("write", {"text": "Kal milte hain"}))
        filled = item("textbox", "Type a message to Papa", "Kal milte hain", focused=True)
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), bubble, filled)
        self.assertIn("Written", self.computer.use("write", {"text": "Kal milte hain"}))
        self.assertEqual(self.computer.draft, ("Type a message to Papa", "Kal milte hain"))

    def test_sending_shows_the_message_and_the_chat(self):
        box = item("textbox", "Type a message to Papa", "Kal milte hain", focused=True)
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), box)
        self.computer.use("write", {"text": "Kal milte"})
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), box, item("button", "Send"))
        self.computer.use("click", {"items": "Send"})
        for shown in ("Kal milte hain", "Papa"):
            self.assertIn(shown, self.ask.call_args[0][0])

    def test_sending_a_file_shows_its_name_and_the_chat(self):
        self.computer.draft = ("Search", "Rahul")  # what it wrote before, to find the chat
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), item("textbox", "Type a message to Papa", "", focused=True), item("button", "Send"))
        with patch.object(tools.files, "find", return_value=[Path("C:/Users/x/Documents/salary.pdf")]):
            self.computer.use("attach", {"file": "salary.pdf"})
        self.assertIn("salary.pdf", self.ask.call_args[0][0])  # a file that Munshi didn't just download asks first
        self.computer.use("click", {"items": "Send"})
        shown = self.ask.call_args[0][0]
        self.assertIn("Type a message to Papa", shown)
        self.assertIn("salary.pdf", shown)
        self.assertNotIn("Rahul", shown)

    def test_sending_shows_everyone_who_is_ticked_or_says_that_it_cannot_tell(self):
        """A file once went to a group as well, because the question named only a text box."""
        group, me = item("checkbox", "Family group", checked=True), item("checkbox", "Asha (You)", checked=True)
        self.look(Window(2, "WhatsApp", "Brave", 7), group, me, item("checkbox", "Ravi"), item("button", "Send"))
        self.computer.use("click", {"items": "Send"})
        shown = self.ask.call_args[0][0]
        self.assertIn("Family group", shown)
        self.assertIn("Asha (You)", shown)
        self.assertNotIn("Ravi", shown)
        self.look(Window(2, "WhatsApp", "Brave", 7), item("button", "Send"))
        self.computer.use("click", {"items": "Send"})
        self.assertIn("CAN'T TELL", self.ask.call_args[0][0])

    def test_a_yes_to_the_old_plan_does_not_count_after_new_directions(self):
        """"Not to him!" was said while "Send?" was open, and then the user pressed Yes."""
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), item("button", "Send"), item("textbox", "Type a message to Papa", "hi"))
        self.computer.changed = lambda: True
        self.assertIn("new directions", self.computer.use("click", {"items": "Send"}))
        self.hands.click.assert_not_called()

    def test_never_clicks_a_button_that_something_covers(self):
        self.look(Window(2, "WhatsApp", "Brave", 7), item("button", "Send document"))
        self.runtime.get_elements().covering.return_value = "Family group"
        self.assertIn("'Family group' is on top", self.computer.use("click", {"items": "Send document"}))
        self.hands.click.assert_not_called()
        self.ask.assert_not_called()

    def test_a_program_is_downloaded_only_if_the_user_agrees(self):
        self.ask.return_value = False
        with patch.object(tools.files, "save", side_effect=lambda address, allow, check: allow("setup.exe")), patch.object(tools.lookup, "check_public"):
            self.assertIn("does not want", self.computer.use("download", {"link": "https://example.com"}))
        self.ask.assert_called_once()

    def test_clicks_the_link_and_not_the_wide_row_around_it(self):
        row, link = item("listitem", "Class 6", box=(0, 0, 1000, 40)), item("link", "Class 6", box=(10, 10, 60, 20))
        self.look(Window(1, "Books", "Brave", 7), row, link)
        for name in ("Class 6", "link: Class 6"):
            self.computer.use("click", {"items": name})
            self.assertEqual(self.hands.click.call_args[0], link.center)

    def test_a_risky_click_asks_even_when_localdive_sees_another_button(self):
        self.ask.return_value = False
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), item("button", "Send"), item("button", "Voice message"))
        self.assertIn("said no", self.computer.use("click", {"items": "Send"}))
        self.hands.click.assert_not_called()

    def test_throwing_work_away_asks_however_it_is_written(self):
        self.ask.return_value = False
        for name in ("Don't save", "Don\u2019t save"):
            self.ask.reset_mock()
            self.look(Window(1, "Paint", "Paint", 7), item("button", name))
            with self.subTest(name):
                self.assertIn("NOT DONE", self.computer.use("click", {"items": name}))
                self.ask.assert_called_once()
        self.hands.click.assert_not_called()

    def test_never_sends_on_a_screen_the_model_has_not_seen(self):
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), item("button", "Send"), item("textbox", "Type a message to Papa", "hi", focused=True))
        for step in (("click", {"items": ["Send"]}), ("press", {"key": "enter"})):
            with self.subTest(step[0]):
                self.assertIn("look at the screen first", self.computer.use(*step, ahead=True))
        self.ask.assert_not_called()
        self.hands.click.assert_not_called()

    def test_does_not_add_to_the_users_text_unseen(self):
        self.look(Window(1, "Notes", "Notepad", 7), item("textbox", "Editor", "my diary", focused=True))
        self.assertIn("not yours", self.computer.use("write", {"text": "hello"}, ahead=True))
        self.hands.type_text.assert_not_called()

    def test_clicking_by_picture_asks_once_when_windows_knows_no_name(self):
        self.look(Window(1, "Spotify", "Spotify", 7, (0, 0, 1000, 1000)), item("button", "Close", box=(900, 0, 50, 50)))
        for _ in range(2):
            self.assertIn("Clicked the spot", self.computer.use("click_spot", {"what": "the play button", "x": 500, "y": 900}))
        self.ask.assert_called_once()
        self.computer.use("click_spot", {"what": "Buy now", "x": 500, "y": 500})
        self.assertIn("Buy now", self.ask.call_args[0][0])

    def test_the_same_key_twice_in_a_row_is_fine(self):
        self.look(Window(1, "Calc", "Calc", 7), item("button", "Two"), item("button", "Zero"), item("button", "Multiply by"))
        happened = self.computer.use("click", {"items": ["Two", "Zero", "Zero", "Multiply"]})
        self.assertTrue(happened.startswith("Clicked Two. Clicked Zero. Clicked Zero. Clicked Multiply by."), happened)

    def test_notices_a_question_that_comes_up(self):
        before = (1, "Paint", [item("button", "Pencil")])
        asks = (1, "Paint", [item("button", "Pencil"), item("button", "Save"), item("button", "Don\u2019t save"), item("button", "Cancel")])
        self.assertEqual(tools.question_in(before, asks), ["Save", "Don\u2019t save", "Cancel"])
        self.assertEqual(tools.question_in(before, (1, "Paint", [item("button", "Pencil"), item("button", "Save")])), [])

    def test_a_yes_counts_for_one_click_only(self):
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), item("button", "Send"))
        for _ in range(2):
            self.computer.use("click", {"items": "Send"})
        self.assertEqual(self.ask.call_count, 2)

    def use_mouse(self, *svg, share=1):
        self.look(Window(1, "Untitled", "Paint", 7), item("area", "Canvas", box=(100, 200, 400, 300)))
        with patch.object(tools, "share_changed", return_value=share):
            return self.computer.use("mouse", {"shapes": list(svg)})

    def test_the_mouse_follows_shapes_inside_the_area(self):
        self.assertIn("area: Canvas (400 x 300)", self.use_mouse('<rect x="0" y="0" width="10" height="20"/>', '<path d="M 5 5"/>'))
        hands = self.runtime.get_actuator()
        hands.trace.assert_called_once_with([(100, 200), (110, 200), (110, 220), (100, 220), (100, 200)])
        hands.click.assert_called_once_with(105, 205)

    def test_the_mouse_never_leaves_the_area(self):
        self.assertIn("400 x 300", self.use_mouse('<line x1="0" y1="0" x2="900" y2="5"/>'))
        self.runtime.get_actuator().trace.assert_not_called()

    def test_says_when_the_mouse_changed_nothing(self):
        self.assertIn("NOT DONE", self.use_mouse('<circle cx="50" cy="50" r="10"/>', share=0))

    def test_measures_how_much_of_a_drawing_really_appeared(self):
        empty, half = Image.new("RGB", (100, 100), "white"), Image.new("RGB", (100, 100), "white")
        ImageDraw.Draw(half).line([(10, 10), (90, 10)], fill="black")
        shot = lambda image: Mock(image=image, scale=1, origin=(0, 0))
        lines = [[(10, 10), (90, 10)], [(10, 80), (90, 80)]]
        self.assertEqual(tools.share_changed(shot(empty), shot(half), lines), 0.5)

    def test_reads_every_kind_of_shape(self):
        svg = '<line x1="1" y1="1" x2="9" y2="9"/><circle cx="50" cy="50" r="10"/><polygon points="1,1 5,1 5,5"/><path d="M1 1 H 9 V 9 C 9 20 1 20 1 9 Z M 20 20 Q 30 10 40 20"/>'
        found = shapes.lines(svg)
        self.assertEqual([len(line) for line in found], [2, 25, 4, 16, 13])
        self.assertEqual((found[3][-1], found[4][-1]), ((1, 1), (40, 20)))

    def test_reads_arcs_and_small_letters(self):
        circle = shapes.lines('<path d="M 10 50 A 40 40 0 1 1 90 50 a 40 40 0 1 1 -80 0"/>')[0]
        self.assertTrue(all(abs((x - 50) ** 2 + (y - 50) ** 2 - 1600) < 1 for x, y in circle))
        self.assertAlmostEqual(min(y for _, y in circle), 10)
        self.assertAlmostEqual(max(y for _, y in circle), 90)
        self.assertEqual(shapes.lines('<path d="m 10 10 l 5 0 v 5 z"/>'), [[(10, 10), (15, 10), (15, 15), (10, 10)]])

    def test_says_what_it_cannot_draw(self):
        for svg in ("<text>Hi</text>", '<path d="M 1 1 L 5"/>', "<rect"):
            with self.subTest(svg), self.assertRaises(ValueError):
                shapes.lines(svg)

    def test_brackets_make_a_different_name(self):
        """In WhatsApp, "You" is the user's profile and "Asha (You)" is their own chat."""
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), item("button", "You", box=(10, 900, 50, 50)), item("listitem", "Asha (You) Message yourself", box=(80, 300, 500, 60)))
        self.assertTrue(self.computer.use("click", {"items": ["(You)"]}).startswith("Clicked Asha (You)"))
        self.assertTrue(self.computer.use("click", {"items": ["You"]}).startswith("Clicked You."))

    def test_a_chat_is_found_by_its_name_alone(self):
        row = [item("listitem", "Papa 10:42 Photo", box=(80, 300, 500, 80)), item("listitem", "Papa 10:42", box=(200, 310, 300, 30))]
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), item("listitem", "Mom 9:15 Ok", box=(80, 200, 500, 80)), *row)
        with patch.object(choose, "choose") as prism:
            self.assertTrue(self.computer.use("click", {"items": "Papa"}).startswith("Clicked Papa 10:42 Photo."))
        prism.assert_not_called()

    def test_never_guesses_between_two_people(self):
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), item("listitem", "Ravi Mehra 10:42", box=(80, 200, 500, 80)), item("listitem", "Ravi Kumar 9:15", box=(80, 300, 500, 80)))
        happened = self.computer.use("click", {"items": "Ravi"})
        for part in ("NOT DONE", "Ravi Mehra", "Ravi Kumar", "ask_user"):
            self.assertIn(part, happened)
        self.hands.click.assert_not_called()

    def test_the_hint_in_an_empty_box_is_not_text(self):
        self.assertTrue(eyes.only_a_hint("Search or start a new chat", "Search or start a new chat"))
        self.assertTrue(eyes.only_a_hint("Type a message\n", "Type a message to Papa"))
        for text, name in (("", "Search"), ("Kal milte hain", "Type a message to Papa"), ("Type", "Type a message to Papa"), ("\n", "Editor")):
            with self.subTest(text):
                self.assertFalse(eyes.only_a_hint(text, name))

    def test_says_what_a_step_led_to(self):
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), item("button", "You"))
        self.computer.use("read_screen", {})
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), item("button", "You"), item("text", "Profile"))
        self.assertIn("New on the screen: text: Profile.", self.computer.use("press", {"key": "tab"}).split(agent.SCREEN)[0])
        self.assertIn("same as before", self.computer.use("press", {"key": "tab"}).split(agent.SCREEN)[0])

    def test_says_exactly_which_argument_is_wrong(self):
        self.look(Window(1, "Notes", "Notepad", 7), item("textbox", "Editor", "hello", focused=True))
        self.assertIn("Written", self.computer.use("write", {"text": "hello", "textbox": "Editor"}))  # it means box
        self.computer.written.clear()
        happened = self.computer.use("write", {"text": "hello", "colour": "red"})  # one word too many
        self.assertIn("no 'colour' in this tool", happened)
        self.assertIn("Written", happened)
        self.assertIn("text is missing", self.computer.use("write", {"box": "Editor"}))

    def test_calling_asks_first(self):
        self.ask.return_value = False
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), item("button", "Voice call"))
        self.assertIn("NOT DONE", self.computer.use("click", {"items": "Voice call"}))
        self.hands.click.assert_not_called()

    def test_emails_and_phone_numbers_are_hidden(self):
        self.look(Window(1, "Settings", "Settings", 7), item("button", "Asha asha.r@example.com"), item("text", "+91 98765 43210"), item("text", "Display is 540"))
        seen = self.computer.use("read_screen", {})
        for hidden in ("asha.r", "98765"):
            self.assertNotIn(hidden, seen)
        self.assertIn("540", seen)

    def test_what_cannot_be_undone_asks_and_no_means_no(self):
        self.ask.return_value = False
        for name in ("Pay now", "Delete", "Uninstall", "Restart now", "Send", "भेजें"):
            self.ask.reset_mock()
            self.look(Window(1, "Shop", "Brave", 7), item("button", name))
            with self.subTest(name):
                self.assertIn("said no", self.computer.use("click", {"items": name}))
                self.ask.assert_called_once()
        self.hands.click.assert_not_called()

    def test_closing_a_window_does_not_ask_but_losing_work_does(self):
        """The app asks about unsaved work itself, and then the user decides about "Don't save"."""
        self.look(Window(1, "Notes", "Notepad", 7), item("button", "Close", closes_window=True), item("button", "Close Tab"))
        for step in (("click", {"items": "Close"}), ("click", {"items": "Close Tab"}), ("press", {"key": "alt+f4"})):
            with self.subTest(step):
                self.assertNotIn("NOT DONE", self.computer.use(*step))
        self.ask.assert_not_called()
        self.look(Window(1, "Notes", "Notepad", 7), item("button", "Don't save", closes_window=True))
        self.computer.use("click", {"items": "Don't save"})
        self.ask.assert_called_once()

    def test_an_address_from_the_model_must_exist(self):
        page = "https://en.wikipedia.org/wiki/History_of_Minecraft"
        with patch.object(lookup, "check_public"), patch.object(tools.Computer, "_open_website", return_value="Opened it.") as opened:
            with patch.object(lookup, "exists", return_value=False):
                self.assertIn("no page at this address", self.computer.use("open", {"name": page}))
            opened.assert_not_called()
            with patch.object(lookup, "exists", return_value=True):
                self.assertIn("Opened it.", self.computer.use("open", {"name": page}))

    def test_enter_in_a_chat_asks_but_not_in_a_search(self):
        self.look(Window(2, "WhatsApp", "WhatsApp", 7), item("textbox", "Type a message to Papa", "hi", focused=True))
        self.computer.use("press", {"key": "enter"})
        self.ask.assert_called_once()
        self.ask.reset_mock()
        self.look(Window(1, "Shop", "Brave", 7), item("textbox", "Search", "shoes", focused=True))
        self.computer.use("press", {"key": "enter"})
        self.ask.assert_not_called()

    def test_replacing_a_file_asks_first(self):
        self.ask.return_value = False
        self.look(Window(1, "Save", "Notepad", 7), item("text", "news.txt already exists."), item("button", "Yes"))
        self.assertIn("does not want to replace", self.computer.use("click", {"items": "Yes"}))
        self.hands.click.assert_not_called()

    def test_wrong_text_is_not_called_a_success(self):
        self.look(Window(1, "Notes", "Notepad", 7), item("textbox", "Editor", "", focused=True))
        self.assertIn("NOT DONE", self.computer.use("write", {"text": "hello"}))

    def test_greyed_out_items_are_not_swapped_for_another(self):
        self.look(Window(1, "Calc", "Calc", 7), item("button", "Clear", enabled=False), item("button", "Functions"))
        self.assertIn("greyed out", self.computer.use("click", {"items": "Clear"}))
        self.hands.click.assert_not_called()

    def test_does_not_write_the_same_text_twice(self):
        self.computer.written = ["hello"]
        self.look(Window(1, "Notes", "Notepad", 7), item("textbox", "Editor", "hello", focused=True))
        self.assertIn("already there", self.computer.use("write", {"text": "hello"}))
        self.hands.type_text.assert_not_called()

    def test_clicks_a_list_and_stops_when_the_screen_changes(self):
        self.look(Window(1, "Calc", "Calc", 7), item("button", "Four"), item("button", "Five"))
        with patch.object(choose, "choose", side_effect=lambda q, options, a: (len(options) - 1, 0.9)):  # none of these
            happened = self.computer.use("click", {"items": ["Four", "Five", "Pay", "Four"]})
        self.assertEqual(self.hands.click.call_count, 2)
        self.assertIn("Stopped before 'Pay'", happened)

    def test_only_harmless_clicks_in_the_middle_of_a_list_are_quick(self):
        self.look(Window(1, "Calc", "Calc", 7), *[item("button", name) for name in ("Four", "Five", "Delete", "Equals")])
        with patch.object(tools.Computer, "_touch", return_value=True) as careful:
            self.computer.use("click", {"items": ["Four", "Five", "Delete", "Equals"]})
        self.assertEqual(careful.call_count, 3)  # the first, the risky one and the last
        self.hands.click.assert_called_once()

    def test_remembers_what_the_last_app_showed(self):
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

    def test_any_key_can_be_pressed(self):
        self.computer.use("press", {"key": "ctrl+shift+t"})
        self.hands.press_keys.assert_called_once_with(["ctrl", "shift", "t"])


class ReadAloudChecks(unittest.TestCase):
    LONG = "Yeh ek lambi khabar hai. " * 10

    def setUp(self):
        self.computer = tools.Computer("a task")
        self.runtime = self.computer.runtime = Mock()
        self.runtime.stop.stopped = self.runtime.stop.paused = False
        self.runtime.get_elements().further.return_value = []
        self.look(item("text", self.LONG[:120].strip(), self.LONG), item("text", "Namaste"), item("button", "Share"))
        speaking = patch.object(tools, "speak", return_value=0)
        self.speak = speaking.start()
        self.addCleanup(speaking.stop)

    def look(self, *items):
        self.runtime.windows.target.return_value = Window(1, "News", "Brave", 7)
        self.runtime.get_elements().look.return_value = items

    def read(self, *lines, **more):
        return self.computer.use("read_aloud", {"lines": list(lines), "language": "hi-IN"}, **more)

    def spoken(self):
        return self.speak.call_args[0][0]

    def test_a_long_line_is_read_to_its_end(self):
        seen = self.computer.use("read_screen", {})
        self.assertNotIn(self.LONG.strip(), seen)  # the model sees only the start
        line = next(line for line in seen.splitlines() if "lambi khabar" in line)
        self.assertIn("Read it aloud", self.read(line, "text: Namaste"))
        self.assertEqual(self.spoken(), f"{self.LONG.strip()}\nNamaste")

    def test_a_short_part_is_not_made_longer(self):
        self.computer.use("read_screen", {})
        self.read("Yeh ek lambi khabar hai.")
        self.assertEqual(self.spoken(), "Yeh ek lambi khabar hai.")

    def test_reads_only_what_the_model_has_seen(self):
        self.assertIn("look at the screen first", self.read("Namaste", ahead=True))
        self.speak.assert_not_called()

    def test_hidden_numbers_stay_hidden(self):
        self.look(item("text", ("Mera number 98765 43210 hai. " + self.LONG)[:120], "Mera number 98765 43210 hai. " + self.LONG))
        seen = self.computer.use("read_screen", {})
        self.read(next(line for line in seen.splitlines() if "Mera number" in line))
        self.assertIn("lambi khabar", self.spoken())
        self.assertNotIn("98765", self.spoken())
        self.assertNotIn("hidden", self.spoken())

    def test_never_pays_twice_for_the_same_text(self):
        self.read("Namaste")
        self.assertIn("already", self.read("Namaste"))
        self.speak.assert_called_once()

    def test_one_task_has_a_limit(self):
        self.read("a" * tools.MOST_LETTERS)
        self.assertIn("enough", self.read("Namaste"))
        self.speak.assert_called_once()

    def test_says_what_was_left_out_and_what_went_wrong(self):
        self.speak.return_value = 300
        self.assertIn("last 300 letters", self.read("Namaste"))
        self.speak.side_effect = tools.SpeakError("Speaker nahi chal raha.")
        self.assertIn("NOT DONE: the voice did not work. Tell the user: Speaker", self.read("Aur kuch"))

    def test_stopping_the_voice_ends_the_task(self):
        self.runtime.stop.wait.side_effect = agent.StoppedError
        with self.assertRaises(agent.StoppedError):
            self.read("Namaste")
        self.runtime.stop.stopped = True
        self.assertTrue(self.speak.call_args.kwargs["stopped"]())

    def test_the_model_can_choose_it(self):
        self.assertIn("read_aloud", json.dumps(agent.DO_STEPS))
        self.assertIn("Brave", self.computer.use("read_screen", {}))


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

    def test_a_page_without_text_is_opened_in_the_browser(self):
        """Many modern pages build their text there. "Try another page" sent Munshi to the wrong websites."""
        with patch.object(lookup, "download", return_value=b"<html><body><div id='root'></div></body></html>"):
            with self.assertRaisesRegex(lookup.LookupFailed, "Use open with the same address"):
                lookup.read_page("https://example.com/jobs")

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
    read_out = []  # what was read aloud in the pretend task

    def run_with(self, *calls, happened="ok\nSCREEN NOW: x", done=0.9, left=0.0):
        replies = [
            {"tool_calls": [{"id": str(n), "type": "function",
                             "function": {"name": name, "arguments": json.dumps(arguments)}}]}
            for n, (name, arguments) in enumerate(calls)
        ]
        turns = itertools.chain(replies, itertools.repeat(replies[-1]))  # the last answer stays the same
        self.used = []
        answer = lambda *arguments: next(turns)
        with patch.object(agent, "think", answer), patch.object(agent, "closing_message", answer), patch.object(agent, "watch_escape"), \
             patch.object(agent, "watch_mouse"), patch.object(agent, "nothing_left", return_value=left), patch.object(agent, "looks_done", return_value=done), \
             patch.object(agent, "second_look", return_value="it was not opened"), patch.object(agent, "Computer") as computer:
            computer.return_value.use.side_effect = lambda name, arguments, ahead=False, more=False: self.used.append((name, ahead)) or happened
            computer.return_value.picture.return_value = None
            computer.return_value.came_up = []
            computer.return_value.with_sources = lambda text: text
            computer.return_value.read_out = self.read_out
            return agent.run("a task", show=lambda line: None)

    def test_finishes(self):
        result = self.run_with(("open", {"name": "Notepad"}), ("finish", {"worked": True, "message": "Ho gaya"}))
        self.assertEqual(result, agent.Result(True, "Ho gaya", 1))

    def test_remembers_that_something_was_read_aloud(self):
        self.read_out = ["a story"]
        self.assertTrue(self.run_with(("open", {"name": "Notepad"}), ("finish", {"worked": True, "message": "Ho gaya"})).said)

    def test_the_voice_can_be_stopped_and_never_breaks_the_reply(self):
        with patch.object(agent, "speak") as speak, patch.object(agent, "watch_escape") as escape:
            agent.say("हो गया।", "hi-IN", show=lambda line: None)
            stopped = speak.call_args.kwargs["stopped"]
            self.assertFalse(stopped())
            escape.call_args[0][0].stop()  # what pressing Escape twice does
            self.assertTrue(stopped())
            speak.side_effect = ValueError("no sound")
            agent.say("हो गया।", "hi-IN", show=lambda line: None)
            self.assertEqual(escape.return_value.stop.call_count, 2)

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
        with patch.object(agent, "think", side_effect=[{"content": ""}, *[{"tool_calls": [finish]}] * 2]), \
             patch.object(agent, "watch_escape"), patch.object(agent, "watch_mouse"), patch.object(agent, "Computer"):
            self.assertEqual(agent.run("a task", show=lambda line: None).message, "ok")

    def test_never_claims_success_without_doing_anything(self):
        finish = ("finish", {"worked": True, "message": "Ho gaya"})
        self.assertFalse(self.run_with(finish, finish, finish).worked)

    def test_never_claims_success_when_prism_disagrees(self):
        finish = ("finish", {"worked": True, "message": "Ho gaya"})
        self.assertFalse(self.run_with(("open", {"name": "Notepad"}), finish, finish, finish, done=0.1).worked)

    def test_the_model_judges_a_drawing_because_prism_only_reads_text(self):
        calls = (("mouse", {"shapes": []}), ("finish", {"worked": True, "message": "Ghar ban gaya"}))
        self.assertEqual(self.run_with(*calls, left=0.9, done=0.1).message, "Ghar ban gaya")

    def test_remembers_its_own_thoughts(self):
        """Without them it understood that a click was wrong, forgot it, and clicked there again."""
        history = [("thought", {}, "I need my own chat."), ("click", {"items": ["You"]}, "Clicked You. New on the screen: text: Profile."),
                   ("thought", {}, "That was my profile, not the chat."), ("note", {}, "Take another way.")]
        asked = str(agent.question("a task", "hi-IN", history, ""))
        for part in ("You thought: I need my own chat.", "1. click", "text: Profile", "You thought: That was my profile", "NOTE: Take another way."):
            self.assertIn(part, asked)
        self.assertEqual(agent.count_steps(history), 1)
        self.assertEqual(len(agent.what_was_done(history)), 1)  # Prism judges what was done, not what was thought

    def test_does_not_give_up_after_the_first_way(self):
        no = ("finish", {"worked": False, "message": "Nahi hua"})
        result = self.run_with(("click", {"items": ["x"]}), no, ("open", {"name": "X"}), ("finish", {"worked": True, "message": "Ho gaya"}))
        self.assertEqual((result.message, len(self.used)), ("Ho gaya", 2))
        self.assertEqual(self.run_with(("click", {"items": ["x"]}), no).message, "Nahi hua")  # it may give up the second time

    def test_a_new_direction_reaches_the_model_and_drops_the_old_plan(self):
        steering, asked = Steering(), []
        steering.add("Not in Notepad, in Word.")
        finish = {"tool_calls": [{"id": "1", "type": "function", "function": {"name": "finish", "arguments": '{"worked": false, "message": "ok"}'}}]}
        with patch.object(agent, "think", side_effect=lambda messages, *_: asked.append(messages[1]["content"]) or finish), \
             patch.object(agent, "watch_escape"), patch.object(agent, "watch_mouse"), patch.object(agent, "Computer"):
            agent.run("a task", show=lambda line: None, steering=steering)
        self.assertIn("Not in Notepad, in Word.", asked[0])
        self.assertFalse(steering.working)

    def test_a_no_from_the_user_is_final(self):
        calls = (("click", {"items": ["Send"]}), ("finish", {"worked": False, "message": "Theek hai"}), ("open", {"name": "X"}))
        self.assertEqual(self.run_with(*calls, happened="NOT DONE: the user said no, so nothing was done.").message, "Theek hai")
        self.assertEqual(len(self.used), 1)

    def test_stops_when_stuck(self):
        result = self.run_with(*[("click", {"items": ["x"]})] * 9, happened="NOT DONE: no")
        self.assertEqual((result.worked, len(self.used)), (False, 6))  # a hint after three, and the end after six

    def test_notices_every_kind_of_circle(self):
        pause, play, other = ("click", "Pause", "s1"), ("click", "Play", "s2"), ("open", "x", "s3")
        self.assertEqual(agent.going_in_circles([pause, play, pause, play]), 2)
        self.assertEqual(agent.going_in_circles([other, pause, play, other, pause, play]), 3)
        self.assertEqual(agent.going_in_circles([pause, play, other, play]), 0)
        self.assertEqual(agent.going_in_circles([("scroll", "", "page 1"), ("scroll", "", "page 2"), ("scroll", "", "page 3")]), 0)
        self.assertEqual(agent.without_numbers("0:08 of 3:42"), agent.without_numbers("0:31 of 3:42"))

    def test_runs_several_steps_from_one_answer(self):
        steps = [{"do": "open", "name": "Notepad"}, {"do": "write", "text": "hi"}, {"do": "finish", "worked": True, "message": "Ho gaya"}]
        self.assertTrue(self.run_with(("do_steps", {"reason": "", "steps": steps})).worked)
        self.assertEqual(self.used, [("open", False), ("write", True)])  # the second was chosen ahead

    def test_drops_the_rest_after_a_failure_or_a_step_that_finds_something_out(self):
        rest = [{"do": "write", "text": "956"}, {"do": "finish", "worked": True, "message": "Ho gaya"}]
        stop = ("finish", {"worked": False, "message": "Nahi hua"})
        self.run_with(("do_steps", {"steps": [{"do": "read_screen"}, *rest]}), stop)
        self.assertEqual(self.used, [("read_screen", False)])
        self.run_with(("do_steps", {"steps": [{"do": "click", "items": ["x"]}, *rest]}), stop, happened="NOT DONE: no")
        self.assertEqual(self.used, [("click", False)])

    def test_opens_an_app_at_once_only_when_that_is_all(self):
        for said, wanted in (("Open Calculator", "Calculator"), ("Munji, can you open the Clock app for me?", "Clock"), ("Open Paint and draw a house", None), ("What is open now?", None)):
            with self.subTest(said), patch.object(agent, "named_app", side_effect=lambda name: name in ("Calculator", "Clock", "Paint")):
                computer = Mock(use=Mock(return_value="It is open."))
                done = agent.instant(said, computer, lambda line: None)
                self.assertEqual(bool(done), wanted is not None)
                if wanted:
                    computer.use.assert_called_once_with("open", {"name": wanted})

    def test_the_question_has_the_steps_and_the_screen(self):
        asked = agent.question("a task", "hi-IN", [("open", {"name": "X"}, "X is open.")], "X is open.\nSCREEN NOW: X\nbutton: Go")
        for part in ("TASK: a task", "X is open.", "button: Go", "language they spoke: Hindi"):
            self.assertIn(part, str(asked))


if __name__ == "__main__":
    unittest.main()
