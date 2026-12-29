"""Munshi's floating button: a marigold with a small speech bubble under it.

Click it to speak, click again to finish. Drag it to move it. Right-click for the menu.
Run it from the project folder:

    .venv/bin/python -m munshi.window         (Mac)
    .venv\\Scripts\\python -m munshi.window     (Windows)
"""

import logging
import math
import queue
import sys
import threading
import tkinter as tk
from tkinter import font

import sounddevice as sd

from munshi.listen import ListenError, Recorder, to_english
from munshi.menu import Menu
from munshi.speak import HELLO, VOICES, SpeakError, choose_voice, chosen_voice, speak

READY, LISTENING, THINKING, WORKING, SPEAKING = "ready", "listening", "thinking", "working", "speaking"
BUBBLE = {
    READY: "Bolo",
    LISTENING: "Sun raha hoon…",
    THINKING: "Samajh raha hoon…",
    WORKING: "Kaam kar raha hoon…",
    SPEAKING: "",  # no bubble, the user is listening
}
CALL_ME = "“Munshi” boliye"  # when it listens for its name
# Flower colours in each state: outer petals, inner petals, middle.
PETALS = {
    READY: ("#F57C00", "#FF9800", "#E65100"),
    LISTENING: ("#D32F2F", "#EF5350", "#B71C1C"),
    THINKING: ("#757575", "#9E9E9E", "#424242"),
    WORKING: ("#2E7D32", "#66BB6A", "#1B5E20"),
    SPEAKING: ("#2E7D32", "#66BB6A", "#1B5E20"),
}
# How the flower pulses in each state: how much it grows, and how many seconds one pulse takes.
PULSE = {READY: (0.06, 2.8), LISTENING: (0.1, 1.1), THINKING: (0.05, 1.6), WORKING: (0.05, 2.0), SPEAKING: (0.09, 1.3)}
DARK, RED, WHITE = "#202124", "#C62828", "#FFFFFF"

# Sizes in pixels, before allowing for the screen's zoom.
WIDTH = 300
FLOWER = 32  # from the middle of the flower to the edge of its petals
FLOWER_Y = 38  # how far down the middle of the flower is
BUBBLE_TOP = 80
TEXT_SIZE = 17
EDGE = 24  # gap from the edge of the screen

CHECK_EVERY = 100  # milliseconds
FRAME = 40  # milliseconds between pictures of the flower
MOST_WORDS = 90  # letters of the user's own words to show
IS_WINDOWS = sys.platform == "win32"


def words_of(heard):
    """What the user said, in their own words, and never the English that Munshi works with."""
    return heard.said if len(heard.said) <= MOST_WORDS else heard.said[:MOST_WORDS].rsplit(" ", 1)[0] + "…"


class MunshiButton:
    """on_heard is called with what the user said. munshi/voice.py connects the tasks here."""

    def __init__(self, on_heard=None):
        self.on_heard = on_heard
        self.recorder = Recorder()
        self.answers = queue.Queue()  # how the background work hands its answer back
        self.hellos = queue.Queue()  # the same for a new voice that says hello
        self.hears = self.change_hearing = None  # whether it listens for its name, and how to change that
        self.finish_hands_free = None  # while it listens without a click, this ends it
        self.hide_timer = None
        self.moves = 0  # counts pictures, to make the flower move
        self.drag_from = None

        if IS_WINDOWS:
            use_sharp_pixels()
        self.root = tk.Tk()
        self.root.title("Munshi")
        self.zoom = self.root.winfo_fpixels("1i") / 96 if IS_WINDOWS else 1
        self.font = (font.nametofont("TkDefaultFont").actual("family"), -self.size(TEXT_SIZE), "bold")

        self.root.overrideredirect(True)  # no title bar or frame
        self.root.attributes("-topmost", True)  # stay above other windows
        self.canvas = tk.Canvas(self.root, bg=self.make_see_through(), highlightthickness=0, cursor="hand2")
        self.canvas.pack(fill="both", expand=True)
        self.x = self.root.winfo_screenwidth() - self.size(WIDTH) - self.size(EDGE)
        self.y = self.size(EDGE + 20)

        self.canvas.bind("<ButtonPress-1>", self.mouse_down)
        self.canvas.bind("<B1-Motion>", self.mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.mouse_up)
        self.menu = None
        for right_click in ("<Button-2>", "<Button-3>"):  # Mac and Windows number it differently
            self.canvas.bind(right_click, self.open_menu)

        self.show(READY)
        if IS_WINDOWS:
            self.root.update_idletasks()
            never_take_the_keyboard(int(self.root.wm_frame(), 16))
        self.move_flower()

    def size(self, pixels):
        return round(pixels * self.zoom)

    def make_see_through(self):
        """Hide the window's background. Returns the colour that is invisible."""
        if IS_WINDOWS:
            invisible = "#010203"  # any colour we never draw with
            self.root.attributes("-transparentcolor", invisible)
        else:
            invisible = "systemTransparent"
            self.root.attributes("-transparent", True)
        self.root.configure(bg=invisible)
        return invisible

    # ---- What the user sees ----

    def show(self, state, message="", colour=DARK):
        """Change the state. A message replaces the usual bubble text.
        When Munshi is ready, the message goes away by itself after a while."""
        if self.hide_timer:
            self.root.after_cancel(self.hide_timer)
            self.hide_timer = None
        self.state = state
        self.message = message
        self.draw_bubble(message or (CALL_ME if state == READY and self.hears else BUBBLE[state]), colour)
        self.draw_flower()
        if IS_WINDOWS:  # while Munshi works, its own clicks must reach the app under the flower
            let_clicks_through(int(self.root.wm_frame(), 16), state == WORKING)
        if message and state == READY:
            seconds = 5 + len(message.split()) * 0.4  # longer text stays longer
            self.hide_timer = self.root.after(int(seconds * 1000), lambda: self.show(READY))

    def show_problem(self, message):
        self.show(READY, message, colour=RED)

    def draw_bubble(self, text, colour):
        self.canvas.delete("bubble")
        if not text:
            self.place(self.size(BUBBLE_TOP))
            return
        pad, middle, top = self.size(16), self.size(WIDTH) // 2, self.size(BUBBLE_TOP)
        stop = self.size(28) if self.state == LISTENING else 0  # room for the stop sign
        words = self.canvas.create_text(
            middle - stop // 2, top + pad * 0.7, text=text, fill=colour, font=self.font,
            width=self.size(WIDTH) - 2 * pad - 4, anchor="n", justify="center", tags="bubble",
        )
        left, upper, right, lower = self.canvas.bbox(words)
        box = (left - pad, upper - pad * 0.7, right + pad + stop, lower + pad * 0.7)
        self.round_box(*box, radius=self.size(20))
        self.canvas.tag_raise(words)
        if stop:
            x, y, r = right + stop * 0.75, (upper + lower) / 2, self.size(12)
            self.canvas.create_oval(x - r, y - r, x + r, y + r, fill=DARK, outline="", tags="bubble")
            r = self.size(4)
            self.canvas.create_rectangle(x - r, y - r, x + r, y + r, fill=WHITE, outline="", tags="bubble")
        self.place(int(box[3]) + 4)

    def round_box(self, x1, y1, x2, y2, radius):
        """A white box with round corners: four corner circles, joined by straight sides."""
        r = min(radius, (y2 - y1) / 2)
        for colour, grow in (("#DADCE0", 1), (WHITE, 0)):  # a thin grey edge, then the white box
            left, top, right, bottom = x1 - grow, y1 - grow, x2 + grow, y2 + grow
            c = r + grow
            for x in (left, right - 2 * c):
                for y in (top, bottom - 2 * c):
                    self.canvas.create_oval(x, y, x + 2 * c, y + 2 * c, fill=colour, outline="", tags="bubble")
            self.canvas.create_rectangle(left + c, top, right - c, bottom, fill=colour, outline="", tags="bubble")
            self.canvas.create_rectangle(left, top + c, right, bottom - c, fill=colour, outline="", tags="bubble")

    def place(self, height):
        """Fit the window to the bubble, and keep all of it on the screen."""
        lowest = self.root.winfo_screenheight() - height
        y = max(0, min(self.y, lowest))
        self.root.geometry(f"{self.size(WIDTH)}x{height}+{self.x}+{y}")

    def draw_flower(self):
        self.canvas.delete("flower")
        outer, inner, centre = PETALS[self.state]
        x, y, r = self.size(WIDTH) / 2, self.size(FLOWER_Y), self.size(FLOWER)
        growth, seconds = PULSE[self.state]
        r *= 1 + growth * math.sin(self.moves * FRAME / 1000 * 2 * math.pi / seconds)  # gently grow and shrink
        turn = self.moves / 30 if self.state == WORKING else 0  # slowly turn round

        def circle(cx, cy, radius, colour):
            self.canvas.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                                    fill=colour, outline="", tags="flower")

        for petals, distance, radius, colour in ((12, 0.76, 0.24, outer), (10, 0.52, 0.22, inner)):
            circle(x, y, r * distance, colour)
            for n in range(petals):
                angle = 2 * math.pi * n / petals + turn
                circle(x + r * distance * math.cos(angle), y + r * distance * math.sin(angle), r * radius, colour)
        circle(x, y, r * 0.48, centre)

        if self.state in (THINKING, WORKING):
            for n in (-1, 0, 1):  # three dots that hop one after another
                hop = max(0, math.sin(self.moves / 3 - n - 1)) * r * 0.12
                circle(x + n * r * 0.24, y - hop, r * 0.08, WHITE)
        elif self.state == SPEAKING:
            for n in (-1.5, -0.5, 0.5, 1.5):  # four bars that dance like a voice
                tall = r * (0.13 + 0.11 * math.sin(self.moves / 2.5 + n * 2.1))
                self.canvas.create_line(x + n * r * 0.17, y - tall, x + n * r * 0.17, y + tall,
                                        width=r * 0.09, fill=WHITE, capstyle="round", tags="flower")
        else:
            self.draw_microphone(x, y, r * 0.3)

    def draw_microphone(self, x, y, s):
        line = dict(fill=WHITE, capstyle="round", tags="flower")
        self.canvas.create_line(x, y - s * 0.6, x, y - s * 0.05, width=s * 0.62, **line)
        self.canvas.create_arc(x - s * 0.6, y - s * 0.65, x + s * 0.6, y + s * 0.5, start=180, extent=180,
                               style="arc", outline=WHITE, width=s * 0.16, tags="flower")
        self.canvas.create_line(x, y + s * 0.5, x, y + s * 0.85, width=s * 0.16, **line)

    def move_flower(self):
        self.moves += 1
        self.draw_flower()
        self.root.after(FRAME, self.move_flower)

    # ---- Clicking and dragging ----

    def mouse_down(self, event):
        self.drag_from = (event.x_root, event.y_root, self.root.winfo_x(), self.root.winfo_y())
        self.dragged = False

    def mouse_drag(self, event):
        if not self.drag_from:
            return
        start_x, start_y, window_x, window_y = self.drag_from
        right, down = event.x_root - start_x, event.y_root - start_y
        if abs(right) + abs(down) > self.size(8):  # a shaky click is still a click
            self.dragged = True
        if self.dragged:
            self.x, self.y = max(0, window_x + right), max(0, window_y + down)
            self.root.geometry(f"+{self.x}+{self.y}")

    def mouse_up(self, event):
        if self.drag_from and not self.dragged:
            self.press()
        self.drag_from = None

    # ---- The menu ----

    def open_menu(self, event):
        if self.menu:
            self.menu.close(give_back=False)
        self.menu = Menu(self, event.x_root, event.y_root, VOICES, chosen_voice(), self.change_voice, self.close, self.hears, self.change_hearing)

    def change_voice(self, name):
        """Remember the voice, and let the user hear it when Munshi isn't busy."""
        choose_voice(name)
        if self.state == READY:
            self.show(SPEAKING, name)
            threading.Thread(target=self.say_hello, args=(name,), daemon=True).start()
            self.root.after(CHECK_EVERY, self.check_hello)

    def say_hello(self, name):
        """Runs in the background, so it must not touch the window."""
        try:
            speak(HELLO)
            self.hellos.put((name, DARK))
        except SpeakError as problem:
            self.hellos.put((str(problem), RED))

    def check_hello(self):
        try:
            message, colour = self.hellos.get_nowait()
        except queue.Empty:
            self.root.after(CHECK_EVERY, self.check_hello)
            return
        self.show(READY, message, colour)

    # ---- Listening ----

    def press(self):
        if self.state == READY:
            self.start_listening()
        elif self.state == LISTENING and self.finish_hands_free:
            self.finish_hands_free()
        elif self.state == LISTENING:
            self.finish_listening()
        # While thinking, working or speaking, a press does nothing.

    def start_listening(self):
        try:
            self.recorder.start()
        except sd.PortAudioError:
            self.show_problem("Microphone nahi mila. Use jodkar phir se boliye.")
            return
        self.show(LISTENING)
        self.root.after(CHECK_EVERY, self.check_time_limit)

    def check_time_limit(self):
        if self.state != LISTENING:
            return
        if self.recorder.is_recording:
            self.root.after(CHECK_EVERY, self.check_time_limit)
        else:  # the recorder stopped by itself
            self.finish_listening()

    def finish_listening(self):
        try:
            recording = self.recorder.stop()
        except sd.PortAudioError:
            self.show_problem("Microphone band ho gaya. Phir se boliye.")
            return
        self.show(THINKING)
        # Ask Sarvam in the background, so the button doesn't freeze while it waits.
        threading.Thread(target=self.ask_sarvam, args=(recording,), daemon=True).start()
        self.root.after(CHECK_EVERY, self.check_answer)

    def ask_sarvam(self, recording):
        """Runs in the background, so it must not touch the window."""
        try:
            self.answers.put(to_english(recording))
        except ListenError as problem:
            self.answers.put(problem)
        except Exception:
            logging.exception("Unexpected problem while asking Sarvam")
            self.answers.put(ListenError("Kuch gadbad ho gayi. Phir se boliye."))

    def check_answer(self):
        try:
            answer = self.answers.get_nowait()
        except queue.Empty:
            self.root.after(CHECK_EVERY, self.check_answer)
            return
        if isinstance(answer, ListenError):
            self.show_problem(str(answer))
            return
        self.show(READY, words_of(answer))
        if self.on_heard:
            self.on_heard(answer)

    def close(self):
        if self.state == LISTENING and not self.finish_hands_free:
            try:
                self.recorder.stop()  # never leave the microphone on
            except sd.PortAudioError:
                pass
        for waiting in self.root.tk.splitlist(self.root.tk.call("after", "info")):
            self.root.after_cancel(waiting)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# ---- Windows only ----


def use_sharp_pixels():
    """Without this, Windows stretches the button and it looks blurry on zoomed screens."""
    import ctypes

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass  # very old Windows: it still works, just less sharp


def never_take_the_keyboard(window):
    """Clicking Munshi must not take over from the app in use, such as Notepad.
    Otherwise Munshi would later type into itself."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32")
    get_style, set_style = user32.GetWindowLongW, user32.SetWindowLongW
    get_style.argtypes = (wintypes.HWND, ctypes.c_int)
    set_style.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.LONG)
    extended_style, no_activate = -20, 0x08000000
    set_style(window, extended_style, get_style(window, extended_style) | no_activate)


def let_clicks_through(window, on):
    """While this is on, a click on Munshi's button lands on whatever is under it."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32")
    get_style, set_style = user32.GetWindowLongW, user32.SetWindowLongW
    get_style.argtypes = (wintypes.HWND, ctypes.c_int)
    set_style.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.LONG)
    extended_style, click_through = -20, 0x20
    style = get_style(window, extended_style)
    set_style(window, extended_style, style | click_through if on else style & ~click_through)


if __name__ == "__main__":
    MunshiButton().run()
