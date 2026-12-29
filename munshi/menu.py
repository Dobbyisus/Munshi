"""The small menu that opens with a right-click on Munshi's flower: choose a voice, or exit."""

import sys
import tkinter as tk

INK, GREY, LINE, WHITE = "#202124", "#80868B", "#ECEDEF", "#FFFFFF"
ORANGE, LIGHT = "#E65100", "#FFF3E0"  # the flower's own colours
WIDTH = 235  # pixels, before allowing for the screen's zoom


class Menu:
    """voices are the names to choose from. choose is called with the new one, and leave closes Munshi.
    hears is whether Munshi listens for its name, or None when it can't."""

    def __init__(self, button, x, y, voices, voice, choose, leave, hears=None, change_hearing=None):
        self.size, self.voices, self.voice, self.choose, self.leave = button.size, voices, voice, choose, leave
        self.hears, self.change_hearing = hears, change_hearing
        self.family = button.font[0]
        self.x, self.y = x, y
        self.window = tk.Toplevel(button.root, bg=WHITE)
        self.window.title("Munshi menu")
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True, "-alpha", 0)
        self.in_use = front_window()  # the app that gets the keyboard back afterwards
        self.show_start()
        round_corners(self.window)
        self.window.focus_force()
        self.window.bind("<Escape>", lambda e: self.close())
        self.window.bind("<FocusOut>", lambda e: self.close(give_back=False))  # the user clicked somewhere else
        self.fade_in()

    def fade_in(self, seen=0.25):
        if self.window.winfo_exists():
            self.window.attributes("-alpha", min(seen, 1))
            if seen < 1:
                self.window.after(20, self.fade_in, seen + 0.25)

    def close(self, give_back=True):
        if self.window.winfo_exists():
            self.window.destroy()
            if give_back and self.in_use:
                bring_to_front(self.in_use)

    # ---- The two pages ----

    def show_start(self):
        page = self.new_page()
        self.row(page, "Voice", f"{self.voice}  ›", self.show_voices)
        if self.hears is not None:
            self.row(page, "Listen for “Munshi”", "On" if self.hears else "Off", self.switch_hearing)
            if self.hears:
                self.note(page, "Mic is on. Speech goes to Sarvam.")
        self.line(page)
        self.row(page, "Exit Munshi", "", self.exit)
        self.place()

    def show_voices(self):
        page = self.new_page()
        self.row(page, "‹  Voice", "", self.show_start, colour=GREY)
        self.line(page)
        for name in self.voices:
            self.row(page, name, "✓" if name == self.voice else "", lambda name=name: self.pick(name))
        self.place()

    def pick(self, name):
        self.close()
        self.choose(name)

    def switch_hearing(self):
        self.close()
        self.change_hearing(not self.hears)

    def exit(self):
        self.close()
        self.leave()

    # ---- Drawing ----

    def new_page(self):
        for old in self.window.winfo_children():
            old.destroy()
        page = tk.Frame(self.window, bg=WHITE, padx=self.size(6), pady=self.size(6))
        page.pack(fill="both", expand=True)
        return page

    def row(self, page, text, right, action, colour=INK):
        row = tk.Frame(page, bg=WHITE, cursor="hand2")
        row.pack(fill="x")
        font = (self.family, -self.size(14))
        left = tk.Label(row, text=text, bg=WHITE, fg=colour, font=font, anchor="w")
        left.pack(side="left", padx=self.size(10), pady=self.size(7))
        mark = tk.Label(row, text=right, bg=WHITE, fg=ORANGE, font=font)
        mark.pack(side="right", padx=self.size(10))

        def paint(shade):
            for part in (row, left, mark):
                part.configure(bg=shade)

        row.bind("<Enter>", lambda e: paint(LIGHT))
        row.bind("<Leave>", lambda e: paint(WHITE))
        for part in (row, left, mark):
            part.bind("<ButtonRelease-1>", lambda e: action())

    def note(self, page, text):
        """A small grey line that belongs to the row above it."""
        tk.Label(page, text=text, bg=WHITE, fg=GREY, font=(self.family, -self.size(11)), anchor="w").pack(
            fill="x", padx=self.size(10), pady=(0, self.size(6)))

    def line(self, page):
        tk.Frame(page, bg=LINE, height=1).pack(fill="x", padx=self.size(10), pady=self.size(4))

    def place(self):
        """Open next to the mouse, and keep all of the menu on the screen."""
        self.window.update_idletasks()
        width, height = self.size(WIDTH), self.window.winfo_reqheight()
        x = min(self.x, self.window.winfo_screenwidth() - width - self.size(8))
        y = min(self.y, self.window.winfo_screenheight() - height - self.size(8))
        self.window.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")


# ---- Windows only. Elsewhere the menu works too, with square corners ----


def round_corners(window):
    """Windows 11 rounds the corners itself, with a soft shadow. Windows 10 ignores this."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    window.update_idletasks()
    corners, edge = 33, 34  # which setting to change
    for setting, value in ((corners, 2), (edge, 0xE0DCDA)):  # 2 is round, and the edge is light grey
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(int(window.wm_frame(), 16)), setting, ctypes.byref(ctypes.c_int(value)), 4
        )


def front_window():
    if sys.platform != "win32":
        return None
    import win32gui

    return win32gui.GetForegroundWindow()


def bring_to_front(window):
    import win32gui

    try:
        win32gui.SetForegroundWindow(window)
    except win32gui.error:
        pass  # it was closed meanwhile
