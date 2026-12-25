"""Munshi's window: one big Bolo button, and the text of what was heard.

Run it from the project folder:

    .venv/bin/python -m munshi.window         (Mac)
    .venv\\Scripts\\python -m munshi.window     (Windows)
"""

import logging
import queue
import threading
import tkinter as tk
from tkinter import font

import sounddevice as sd

from munshi.listen import ListenError, Recorder, to_english

# What the button says and its colour in each state.
READY, LISTENING, THINKING = "ready", "listening", "thinking"
BUTTON = {
    READY: ("Bolo", "#1F7A4D"),
    LISTENING: ("Sun raha hoon…", "#C62828"),
    THINKING: ("Samajh raha hoon…", "#5F6368"),
}
HINT = {
    READY: "Button dabaiye aur boliye",
    LISTENING: "Bol lene ke baad phir se dabaiye",
    THINKING: "Ek second…",
}
CHECK_EVERY = 100  # milliseconds


class BoloWindow:
    """on_heard is called with what the user said. The Plan block will connect here."""

    def __init__(self, on_heard=None):
        self.on_heard = on_heard
        self.recorder = Recorder()
        self.answers = queue.Queue()  # how the background work hands its answer back

        self.root = tk.Tk()
        self.root.title("Munshi")
        self.root.geometry("560x560")
        self.root.minsize(420, 480)
        self.root.configure(bg="white")
        self.root.attributes("-topmost", True)  # stay above other windows, so it's easy to find
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        # A label, not a tk.Button, because a Mac ignores the colour of a tk.Button.
        family = font.nametofont("TkDefaultFont").actual("family")
        self.button = tk.Label(self.root, fg="white", font=(family, 36, "bold"), pady=50, cursor="hand2")
        self.button.pack(fill="x", padx=30, pady=(30, 10))
        self.button.bind("<Button-1>", self.press)
        self.root.bind("<space>", self.press)

        self.hint = tk.Label(self.root, bg="white", fg="#5F6368", font=(family, 18))
        self.hint.pack()
        self.message = tk.Label(self.root, bg="white", font=(family, 24), justify="left")
        self.message.pack(expand=True, fill="both", padx=30, pady=20)
        # Keep long text inside the window when its size changes.
        self.message.bind("<Configure>", lambda e: self.message.configure(wraplength=e.width - 10))

        self.show(READY)

    def show(self, state, message="", colour="#202124"):
        self.state = state
        text, background = BUTTON[state]
        self.button.configure(text=text, bg=background)
        self.hint.configure(text=HINT[state])
        self.message.configure(text=message, fg=colour)

    def show_problem(self, message):
        self.show(READY, message, colour="#C62828")

    def press(self, event=None):
        if self.state == READY:
            self.start_listening()
        elif self.state == LISTENING:
            self.finish_listening()
        # While thinking, a press does nothing.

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
        # Ask Sarvam in the background, so the window doesn't freeze while it waits.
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
        self.show(READY, f"Aapne kaha:\n{answer.text}")
        if self.on_heard:
            self.on_heard(answer)

    def close(self):
        if self.state == LISTENING:
            try:
                self.recorder.stop()  # never leave the microphone on
            except sd.PortAudioError:
                pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    BoloWindow().run()
