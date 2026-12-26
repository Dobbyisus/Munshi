"""A small window that asks the user something, with buttons to choose from and room to type.

It runs as a program of its own, because the task runs in the background and only one part of a
program may draw windows. Munshi gives it the question and reads the answer:

    ask("Which Rahul?", ["Rahul Sharma", "Rahul Verma"])  ->  "Rahul Verma", or "" if it was closed
"""

import json
import subprocess
import sys
from pathlib import Path


def ask(question, options=()):
    told = json.dumps({"question": question, "options": list(options)[:6]})
    done = subprocess.run(
        [sys.executable, "-m", "munshi.question"], input=told, capture_output=True, text=True,
        encoding="utf-8", cwd=Path(__file__).parent.parent,
    )
    return json.loads(done.stdout or '""')


def show(question, options):
    import tkinter as tk

    answer = []
    window = tk.Tk()
    window.title("Munshi")
    window.attributes("-topmost", True)
    look = {"font": ("Segoe UI", 13)}

    def choose(text):
        answer.append(text.strip())
        window.destroy()

    tk.Label(window, text=question, wraplength=460, justify="left", padx=20, pady=16, **look).pack()
    for option in options:
        tk.Button(window, text=option, width=40, pady=4, command=lambda text=option: choose(text), **look).pack(padx=20, pady=3)
    line = tk.Frame(window, padx=20, pady=14)
    line.pack(fill="x")
    typed = tk.Entry(line, **look)
    typed.pack(side="left", fill="x", expand=True)
    typed.bind("<Return>", lambda event: choose(typed.get()))
    tk.Button(line, text="OK", command=lambda: choose(typed.get()), **look).pack(side="left", padx=(8, 0))
    window.bind("<Escape>", lambda event: window.destroy())
    window.update_idletasks()
    left = (window.winfo_screenwidth() - window.winfo_width()) // 2
    window.geometry(f"+{left}+{window.winfo_screenheight() // 4}")
    typed.focus_force()
    window.mainloop()
    return answer[0] if answer else ""


if __name__ == "__main__":
    for stream in (sys.stdin, sys.stdout):
        stream.reconfigure(encoding="utf-8")
    print(json.dumps(show(**json.load(sys.stdin))))
