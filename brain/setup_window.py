"""The first start's window: Buddy, one bar and one sentence, while its Python packages arrive.

start.cmd opens this once there's a Python to run it with, and goes away itself: a black window
with text racing through it looks like something bad is happening. Only Python's own library here,
since nothing else is installed yet. What pip says goes to setup.log.
"""
import ctypes
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAC = sys.platform == "darwin"
VENV = HERE / ".venv" / ("bin" if MAC else "Scripts")
PY, PYW = ("python", "python") if MAC else ("python.exe", "pythonw.exe")
FONT, BOLD = ("Helvetica Neue", "Helvetica Neue Medium") if MAC else ("Segoe UI", "Segoe UI Semibold")
LOG = HERE / "setup.log"
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
EXPECT = 45                   # about how many packages come, for the bar
CHECK = ("import sys, types; sys.modules['av'] = types.ModuleType('av'); "      # left out on purpose (requirements.txt)
         "import PIL, numpy, pystray, sounddevice, faster_whisper, discord, nacl, davey")
STEPS = ((["-m", "pip", "install", "--disable-pip-version-check", "--progress-bar", "off", "-r", "requirements.txt"], 4, 84),
         (["-m", "pip", "install", "--disable-pip-version-check", "--progress-bar", "off", "--no-deps", "faster-whisper==1.2.1"], 84, 90),
         (["-c", CHECK], 90, 99))


class Setup:
    """The work, in a thread of its own; the window reads from it."""

    def __init__(self):
        self.at, self.goal, self.say, self.state, self.proc = 0.0, 3.0, "Getting ready", "busy", None

    def line(self, text, a, b):
        """One line of pip's, as progress and as something a person would say."""
        if m := re.match(r"\s*(?:Collecting|Requirement already satisfied:|Downloading) ([\w.-]+)", text):
            self.seen.add(re.split(r"[-=<>\[(]", m.group(1))[0].lower())
            self.goal = max(self.goal, a + (b - a) * 0.75 * min(1, len(self.seen) / EXPECT))
            self.say = "Fetching Buddy\u2019s parts"
        elif text.startswith("Installing collected"):
            self.goal, self.say = max(self.goal, a + (b - a) * 0.97), "Putting them together"

    def work(self):
        self.seen, self.state = set(), "busy"
        (HERE / ".venv" / "installed.txt").unlink(missing_ok=True)
        env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1")
        try:
            with open(LOG, "w", encoding="utf-8") as log:
                for args, a, b in STEPS:
                    self.goal = max(self.goal, a)
                    if args[0] == "-c":
                        self.say = "Checking that everything works"
                    self.proc = subprocess.Popen([str(VENV / PY), *args], cwd=HERE, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                                 stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
                    for text in self.proc.stdout:
                        log.write(text)
                        log.flush()
                        self.line(text, a, b)
                    if self.proc.wait():
                        raise OSError(f"{args[1]} stopped with {self.proc.returncode}")
                    self.goal = b
            shutil.copyfile(HERE / "requirements.txt", HERE / ".venv" / "installed.txt")
            self.goal, self.say, self.state = 100, "Done. Here comes Buddy", "done"
        except OSError as e:
            with open(LOG, "a", encoding="utf-8") as log:
                log.write(f"\n{e}\n")
            self.state = "failed"

    def begin(self):
        threading.Thread(target=self.work, daemon=True).start()


def why():
    """The likeliest reason, from what pip wrote."""
    try:
        t = LOG.read_text(encoding="utf-8", errors="replace")
    except OSError:
        t = ""
    if re.search(r"No space left|not enough space|Errno 28", t, re.I):
        return "The disk is full. Make about 1 GB of room and try again."
    if re.search(r"NameResolution|getaddrinfo|ConnectionError|Connection (?:aborted|reset|refused)|timed? ?out|ProxyError|SSLError|Failed to establish", t, re.I):
        return "Is the internet on? Buddy couldn\u2019t fetch everything."
    if re.search(r"WinError (?:5|32)\b|being used by another process|Access is denied|Permission denied", t, re.I):
        if MAC:
            return "macOS didn\u2019t let Buddy write into its own folder. The details say where."
        return "Something is still using Buddy\u2019s files. If a Buddy is running already, quit it next to the clock, then try again."
    if re.search(r"No matching distribution|Could not find a version|metadata-generation-failed|Failed building wheel", t):
        return "One of the parts couldn\u2019t be fetched or built. The details say which." if sys.version_info[:2] == (3, 15) else f"One of the parts doesn\u2019t exist for this Python ({sys.version.split()[0]}) yet. Python 3.15 is the tested one."
    return "Trying again often helps. If it keeps failing, the details say what went wrong."


def main():
    import tkinter as tk
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    k = 1.0 if MAC else max(1.0, root.winfo_fpixels("1i") / 96)
    px = lambda v: round(v * k)
    bg, ink, soft, bar, lit = "#0d0b16", "#f0eefc", "#9a94b4", "#231f36", "#b48cff"
    root.title("Setting up Buddy")
    root.configure(bg=bg)
    root.resizable(False, False)
    w, h = px(440), px(372)
    root.geometry(f"{w}x{h}+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 2 - px(30)}")
    try:                                    # a dark title bar
        root.update_idletasks()
        ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.windll.user32.GetParent(root.winfo_id()), 20, ctypes.byref(ctypes.c_int(1)), 4)
    except (AttributeError, OSError):
        pass
    c = tk.Canvas(root, width=w, height=h, bg=bg, highlightthickness=0)
    c.pack()
    big = 2 if k > 1.4 and not MAC else 1
    faces = {n: tk.PhotoImage(file=str(HERE / "setup" / f"{n}{big}.png")) for n in ("open", "shut")}
    root.iconphoto(True, faces["open"])
    orb = c.create_image(w // 2, px(108), image=faces["open"])
    head = c.create_text(w // 2, px(214), text="Setting up Buddy", fill=ink, font=(BOLD, 20 if MAC else 16))
    line = c.create_text(w // 2, px(244), text="", fill=soft, font=(FONT, 13 if MAC else 10), width=px(380), justify="center", anchor="n")
    x0, x1, y = px(50), px(390), px(290)
    back = c.create_line(x0, y, x1, y, fill=bar, width=px(8), capstyle="round")
    front = c.create_line(x0, y, x0, y, fill=lit, width=px(8), capstyle="round")
    note = c.create_text(w // 2, px(328), text=f"This takes a few minutes, only the first time.\nNothing is installed into {'macOS' if MAC else 'Windows'} itself.",
                         fill="#6f6989", font=(FONT, 12 if MAC else 9), justify="center")
    job = Setup()
    flat = dict(bd=0, relief="flat", cursor="hand2", font=(BOLD, 13 if MAC else 10), padx=px(16), pady=px(6))
    again = tk.Button(root, text="Try again", bg=lit, fg="#140d26", activebackground="#c9abff", **flat)
    more = tk.Button(root, text="Show details", bg=bar, fg=ink, activebackground="#322c4c", activeforeground=ink, command=lambda: subprocess.Popen(["open", str(LOG)]) if MAC else os.startfile(LOG), **flat)

    def failed(on):
        for i in (back, front, note):
            c.itemconfigure(i, state="hidden" if on else "normal")
        c.itemconfigure(head, text="That didn\u2019t work yet" if on else "Setting up Buddy")
        if on:
            c.itemconfigure(line, text=why())
            again.place(x=w // 2 - px(6), y=px(312), anchor="ne")
            more.place(x=w // 2 + px(6), y=px(312), anchor="nw")
        else:
            again.place_forget()
            more.place_forget()

    def retry():
        failed(False)
        job.at, job.goal = 0.0, 3.0
        job.begin()
        step()

    def start_buddy():
        if MAC:                              # made here, so macOS has no reason to warn about it
            subprocess.run([str(VENV / PY), str(HERE / "shortcut.py")], cwd=HERE)
            subprocess.Popen(["open", str(Path.home() / "Applications" / "Buddy.app")])
            return root.after(1500, root.destroy)
        subprocess.Popen([str(VENV / PYW), str(HERE / "buddy_brain.py")], cwd=HERE)
        root.after(1500, root.destroy)

    def step(n=0):
        import math
        c.coords(orb, w // 2, px(108) + round(math.sin(n / 14) * 3 * k))
        c.itemconfigure(orb, image=faces["shut" if n % 90 in (60, 61, 62) else "open"])
        if job.state == "failed":
            return failed(True)
        job.goal += 0.004 if job.goal < 97 else 0                  # a big one coming down: still alive
        job.at += (job.goal - job.at) * (0.25 if job.state == "done" else 0.06)
        c.coords(front, x0, y, x0 + (x1 - x0) * min(1, job.at / 100), y)
        c.itemconfigure(line, text=job.say + ("" if job.state == "done" else "." * (1 + n // 12 % 3)))
        if job.state == "done" and job.at > 99.5:
            return start_buddy()
        root.after(33, step, n + 1)

    def close():
        if job.proc and job.proc.poll() is None and MAC:
            job.proc.terminate()
        elif job.proc and job.proc.poll() is None:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(job.proc.pid)], capture_output=True, creationflags=NO_WINDOW)      # started again, it carries on
        root.destroy()

    again.configure(command=retry)
    root.protocol("WM_DELETE_WINDOW", close)
    root.lift()
    job.begin()
    step()
    root.mainloop()


if __name__ == "__main__":
    main()
