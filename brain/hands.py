"""Using an app for you: "in Calculator, work out 18% of 240", "turn on word wrap in Notepad".

The app's buttons, menus and boxes are read by name through Windows' accessibility
interface (UI Automation, the one screen readers use) and pressed through it too: no mouse,
no keys, nothing outside that app. The model only picks from a list of their names;
everything that decides whether it may is here, in code:

- only apps you've allowed it in (`CONFIG["use_apps"]`), never one of `NEVER_USE`
- only when your own words ask for it (`use_ask`, a pattern: not a tool the model can call,
  so text in a window or on a web page can't start it)
- a button that sends, deletes, buys, saves or closes something (`RISKY`) waits for your yes
- never a password box; Esc or Stop ends it; ACTS bounds it"""

import ast
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

import desktop
import laptop

TURNS, ACTS, SHOWN = 5, 60, 90      # tries per step, presses in all, choices the model sees
USE_APPS = [] if laptop.mac.MAC else ["Calculator", "Notepad"]
# Where a button can do anything (browsers: any site you're signed in to), or change the laptop.
NEVER_USE = re.compile(laptop.NEVER_TYPE.pattern + r"|chrome|edge|firefox|opera|brave|vivaldi|helium|browser|bank|wallet|paypal|"
                       r"authenticator|security|defender|installer|store\b|steam|visual studio", re.I)
RISKY = re.compile(
    r"\b(?:send|submit|post|publish|share|reply|call|join|invite|buy|pay|purchase|order|check ?out|subscribe|donate|transfer|"
    r"delete|remove|erase|discard|don'?t save|uninstall|format|reset|overwrite|replace|clear (?:all|history|data)|empty|"
    r"save|close|exit|quit|end|sign (?:in|out|up)|log ?(?:in|out|off)|install|update|upgrade|allow|grant|accept|agree|confirm|"
    r"approve|authori[sz]e|unlock|restart|shut ?down|print|upload|import|export|block|report|leave)\b", re.I)
_OKAY = re.compile(r"^(?:ok(?:ay)?|yes|continue|proceed|next|apply|finish|done|start|go)$", re.I)

_DO = (r"(?:click|press|push|tap|hit|select|choose|pick|tick|untick|check|uncheck|turn|switch|set|change|enable|disable|toggle|"
       r"work out|calculate|compute|figure out|add up|multiply|divide|convert|open|show|hide|zoom|go to|find|start|stop|undo|redo|"
       r"increase|decrease)")
_LEAD = r"^\W*(?:(?:ok(?:ay)?|hey|buddy|now|please|and|then|can you|could you|go|so)[\s,]+)*"


def use_apps(cfg):
    if laptop.mac.MAC:
        return []                     # it presses buttons through Windows' accessibility
    return [a for a in laptop.allowed_apps(cfg) if a in (cfg.get("use_apps") or []) and not NEVER_USE.search(a)]


def use_ask(cfg, text, last=None):
    """(app, task) when your words ask for something to be done inside an app: "in calculator
    work out 18% of 240", "turn on word wrap in notepad", and with `last` "now turn it off"."""
    names = {a.lower(): a for a in laptop.allowed_apps(cfg)}
    names.update({k: v for k, v in laptop.ALIASES.items() if v in names.values() and k not in ("code", "files")})
    some = "|".join(sorted(map(re.escape, names), key=len, reverse=True)) or "(?!)"
    m = re.match(_LEAD + rf"(?:(?:open|use|with|using|in|on|inside|go (?:in)?to)\s+)+(?:the |my )?({some})(?: app| window)?"
                 rf"(?:\s*[,:]\s*|\s+)(?:(?:and|to|then|for me)[\s,]+)*({_DO}\b.+)$", text, re.I | re.S)
    if m:
        return names[m.group(1).lower()], m.group(2).strip()
    m = re.match(_LEAD + rf"({_DO}\b.+?)\s+(?:in|on|inside|using|with)\s+(?:the |my )?({some})(?: app| window)?(?:,? (?:for me|please|now))*[.!?]*$",
                 text, re.I | re.S)
    if m:
        return names[m.group(2).lower()], m.group(1).strip()
    m = last and len(text) < 120 and re.match(r"^\W*(?:ok(?:ay)?[\s,]+)?(?:now|then|and|also)[\s,]+(?:please )?(" + _DO + r"\b.+)$", text, re.I | re.S)
    return (last, m.group(1).strip()) if m else None


def no_using(cfg, app):
    """Why it won't use app, or ""."""
    if app in use_apps(cfg):
        return ""
    if NEVER_USE.search(app):
        return f"you never press buttons in {app}: too much could go wrong there"
    return f"you're not allowed to use {app} yet (they can allow it in the settings, under Laptop: the hand next to its name)"


# ------------------------------------------------------------------ the steps

# A small model can't plan this: given the window and told to answer with actions, E2B got 3
# of 11 tasks right and pressed Percent fourteen times (2026-12-21). So the code finds what
# there is (opening each menu once), knows when a step is done and checks it, and the model
# only picks one number from a list. (Asked to split a task into steps, it made some up: "tap the
# three dots in the top right corner".) It never sees what's written in the
# window, only the names of its controls.
PICK = """You find the right control in an app. You get a step and a numbered list of what's in the window. Answer with only the number of the one that does the step. For a box to fill in: the number = the text to put in it, like 7 = Anna. If none does the step, answer the number of the tab or button it is most likely behind. If nothing fits at all, answer 0."""
SUM = """Write what they want to calculate as one line of arithmetic, nothing else: numbers, + - * / and brackets, sqrt(x), x^2, and 15% for a percentage ("20% of 50" is 20% * 50). Keep their numbers exactly. Don't work it out."""
OFF = re.compile(r"\b(?:off|disable|hide|untick|uncheck|deactivate|remove|without)\b", re.I)
ON = re.compile(r"\b(?:on|enable|show|tick|check|activate|with)\b", re.I)
TIMES = re.compile(r"[\s,]*\b(?:(twice|two times)|(three|3) times|(four|4) times|(five|5) times)\b", re.I)


class Stopped(Exception):
    """(why): said to them as it is."""


def _norm(n):
    return re.sub(r"\s+", " ", re.split(r"\t|\s{2,}", n)[0]).strip(" .\u2026").lower()


def split(task):
    """"Turn off the status bar and word wrap, then zoom in" -> three steps. An "and" that
    isn't followed by something to do belongs to the words ("set the name to Tom and Jerry"),
    unless what's before it is a plain switch or press, which then counts for both."""
    out = []
    for part in re.split(r"(?:\s*[,;]\s*|\s+)(?:and\s+then|and\s+also|and|then|also)\s+|\s*[,;]\s*", task):
        part = part.strip()
        verb = out and re.match(r"(?:(?:turn|switch) o(?:n|ff)|enable|disable|hide|show|press|click|tick|untick|select)\b", out[-1], re.I)
        if not part:
            continue
        if not out or re.match(_DO + r"\b", part, re.I):
            out.append(part)
        elif verb:
            out.append(f"{verb.group(0)} {part}")
        else:
            out[-1] = task[task.index(out[-1]):task.index(part, task.index(out[-1]) + len(out[-1])) + len(part)] if out[-1] in task else out[-1]
    return out


def _words(t):
    return {w[:-1] if len(w) > 4 and w.endswith("s") else w for w in re.findall(r"[a-z0-9]+", t.lower())
            if w not in ("the", "a", "an", "to", "in", "on", "off", "of", "it", "and", "turn", "switch", "press", "click", "open", "set", "my")}


def risky(name, texts=()):
    """Does pressing it need your yes? By its own name; for OK/Yes/Continue, by what the window says."""
    return bool(RISKY.search(name) or _OKAY.match(_norm(name)) and any(RISKY.search(t) for t in texts))


class Job:
    """One task in one window. ops: look() -> (controls, texts), press(c), set(c, text) -> what
    went wrong or "". think(system, user) -> the model's words. show(step, "now"|"ok"|"no"),
    confirm(name) -> True or why not, stopped() -> why or ""."""

    def __init__(self, task, app, ops, think, show=lambda step, state: None, confirm=lambda name: "", stopped=lambda: ""):
        self.task, self.app, self.ops, self.think = task, app, ops, think
        self.show, self.confirm, self.stopped, self.steps, self.menus = show, confirm, stopped, [], None

    def run(self):
        """(ok, what happened, the steps taken)"""
        try:
            controls, _ = self.look()
            if {"num0Button", "num9Button", "equalButton"} <= {c.get("code") for c in controls}:
                return True, self.calculate(controls), self.steps
            return True, "; ".join(self.goal(g) for g in self.goals()), self.steps
        except Stopped as e:
            return False, str(e), self.steps

    def look(self):
        if self.stopped():
            raise Stopped(self.stopped())
        controls, texts = self.ops.look()
        if not controls and not texts:
            raise Stopped(f"{self.app}'s window can't be read")
        return controls, texts

    def do(self, words, f, *a):
        if self.stopped():
            raise Stopped(self.stopped())
        if len(self.steps) >= ACTS:
            raise Stopped(f"it took more than {ACTS} presses, so it stopped")
        self.show(words, "now")
        err = f(*a)
        self.show(words, "no" if err else "ok")
        if err:
            raise Stopped(f"{words}: {err}")
        self.steps.append(words)

    # ---- the calculator

    def calculate(self, controls):
        by = {c["code"]: c for c in controls if c.get("code")}
        shown = next((n for t in self.look()[1] for n in numbers(t)), None)
        ask = self.task
        if shown and re.search(r"\b(?:it|that|this|the result|the answer)\b", self.task, re.I):
            ask += f" (the number now is {shown:.12g})"
        for _ in range(2):
            text = self.think(SUM, ask).strip().split("\n")[0]
            sum_ = arithmetic(text)
            if sum_ and has_numbers(ask, text):
                break
        else:
            raise Stopped("couldn't turn that into a calculation")
        try:
            value, keys = worth(sum_), pressing(sum_)
        except (ArithmeticError, ValueError):
            raise Stopped("that can't be calculated")
        missing = [k for k in keys if k not in by]
        if missing:
            raise Stopped("this calculator mode doesn't have the buttons for it: switch it to Standard")
        if "clearButton" in by:
            self.ops.press(by["clearButton"])
        elif "clearEntryButton" in by:
            self.ops.press(by["clearEntryButton"])
        for k in keys:
            self.do(by[k]["name"], self.ops.press, by[k])
        _, texts = self.look()
        if not any(abs(n - value) <= 1e-6 * max(1, abs(value)) for t in texts for n in numbers(t)):
            raise Stopped("the calculator shows something else than it should, so don't trust it")
        return f"{re.sub(r'[*]', ' x ', text).strip(' =')} = {value:.10g}"

    # ---- everything else

    def goals(self):
        t = TIMES.search(self.task)
        n = next(i for i, g in enumerate(t.groups(), 2) if g) if t else 1
        task = TIMES.sub("", self.task) if t else self.task
        return split(task)[:8] * n

    def choices(self):
        """What can be pressed: [(path, control)], the menus' entries under "View > Word wrap"."""
        controls, _ = self.look()
        bar = [c for c in controls if c["kind"] == "menu item" and c.get("opens")]
        if self.menus is None:
            self.menus = []
            for c in bar:
                got = self.inside([c["name"]])
                self.menus += [([c["name"]], x) for x in got if not x.get("opens")]
                for x in got:                                # menus in the menu, but not the files you had open
                    if x.get("opens") and not re.match(r"recent|open recent", x["name"], re.I):
                        self.menus += [([c["name"], x["name"]], y) for y in self.inside([c["name"], x["name"]])]
            controls, _ = self.look()
        names = {c["name"] for c in bar}
        return ([([], c) for c in controls if c["name"] not in names and not re.match(r"close\b", c["name"], re.I)] + self.menus)

    def opened(self, path):
        """Opens menus down to path; what's there now."""
        for name in path:
            controls, _ = self.look()
            c = next((c for c in controls if c["kind"] == "menu item" and c["name"] == name), None)
            if not c:
                raise Stopped(f"the menu {name} isn't there any more")
            err = self.ops.press(c)
            if err:
                raise Stopped(f"the menu {name} didn't open: {err}")
        return self.look()[0]

    def shut(self, path):
        """Closes the menu again."""
        c = next((c for c in self.look()[0] if c["kind"] == "menu item" and c["name"] == path[0]), None)
        if c:
            self.ops.press(c)

    def inside(self, path):
        was = {(c["kind"], c["name"]) for c in (self.opened(path[:-1]) if path[:-1] else self.look()[0])}
        got = [c for c in self.opened(path[-1:]) if (c["kind"], c["name"]) not in was]
        self.shut(path)
        return got

    def goal(self, goal):
        """One step: finds its control, presses it, checks. What's different now, in words."""
        tried, want = set(), False if OFF.search(goal) else True if ON.search(goal) else None
        for _ in range(TURNS):
            list_ = [(p, c) for p, c in self.choices() if (*p, c["name"]) not in tried][:SHOWN]
            path, c, text = self.pick(goal, list_)
            label = " > ".join([*path, c["name"]])
            if c.get("on") is not None and want == c["on"] and c["kind"] not in ("tab", "item"):
                return f"{c['name']} was already {'on' if want else 'off'}"
            if risky(c["name"], self.look()[1]):
                if RISKY.search(c["name"]) and not _words(goal) & _words(c["name"]):
                    raise Stopped(f"found nothing in {self.app} to {goal}")     # "delete my files" picked Save
                yes = self.confirm(c["name"])                # True, or why not
                if yes is not True:
                    raise Stopped(f"didn't press \"{c['name']}\": {yes or 'they said no'}")
            now = self.opened(path) if path else self.look()[0]
            here = next((x for x in now if x["name"] == c["name"] and x["kind"] == c["kind"]), None)
            if not here:
                raise Stopped(f"{label} isn't there any more")
            if text is not None:
                self.do(f"put \u201c{text[:60]}\u201d in {label}", self.ops.set, here, text)
                return f"{c['name']} is now \u201c{text[:60]}\u201d"
            self.do(f"press {label}", self.ops.press, here)
            if c.get("on") is not None and c["kind"] != "tab":
                return self.checked(path, c, label)
            if path or c["kind"] != "tab" and not c.get("opens") and _words(goal) & _words(c["name"]):
                return f"pressed {label}"
            if re.search(r"\btab\b", goal, re.I) and _words(goal) & _words(c["name"]):
                return f"opened the {c['name']} tab"
            tried.add((*path, c["name"]))                    # it only led there: look again for the step itself
            self.menus = None if self.menus else self.menus
        raise Stopped(f"couldn't find how to {goal}")

    def pick(self, goal, list_):
        lines = []
        for i, (p, c) in enumerate(list_, 1):
            state = "" if c.get("on") is None else " (on)" if c["on"] else " (off)"
            if c["kind"] == "box" and c.get("value"):
                state = f" (has: {c['value'][:30]})"
            lines.append(f"{i}. {' > '.join([*p, c['name']])}{state}, {c['kind']}")
        said = self.think(PICK, f"The app: {self.app}\nIn the window:\n" + "\n".join(lines) + f"\n\nThe step: {goal}\nThe number:")
        m = re.search(r"(\d+)\s*(?:[=:]\s*(.+))?", said)
        n = int(m.group(1)) if m else 0
        if not 1 <= n <= len(list_):
            raise Stopped(f"found nothing in {self.app} to {goal}")
        p, c = list_[n - 1]
        if c["kind"] in ("box", "text box", "slider"):
            text = (m.group(2) or "").strip().strip("\"'\u201c\u201d")
            said_it = re.search(r"\b(?:to|as|with|is)\s+[\"\u201c]?(.+?)[\"\u201d]?[.!?]*$", goal, re.I)
            text = said_it.group(1) if said_it else text     # your own words rather than its copy of them
            if not text or c["kind"] == "text box":          # a document is written in with "write ... in", never replaced
                raise Stopped(f"didn't know what to put in {c['name']}")
            return p, c, text
        return p, c, None

    def checked(self, path, c, label):
        """The switch as it is now, read again."""
        now = self.opened(path) if path else self.look()[0]
        here = next((x for x in now if x["name"] == c["name"] and x["kind"] == c["kind"]), None)
        if path:
            self.shut(path)
        self.menus = [(p, dict(x, on=here["on"]) if here and x["name"] == c["name"] and p == path else x) for p, x in self.menus or []]
        if not here or here["on"] == c["on"] and c["kind"] not in ("option", "item"):
            raise Stopped(f"pressed {label}, but it didn't change")
        return f"{c['name']} is now {'on' if here['on'] else 'off'}"


def run(task, app, ops, think, **hooks):
    return Job(task, app, ops, think, **hooks).run()


# ---- sums, for the calculator

def numbers(t):
    """The numbers in what a calculator shows, with either decimal mark: "Display is 1,250.5"."""
    out = []
    for x in re.findall(r"-?\d[\d.,\u00a0\u202f']*(?:e[+-]?\d+)?", t.replace("\u2212", "-"), re.I):
        x = re.sub(r"[\u00a0\u202f']", "", x).rstrip(".,")
        for y in {x.replace(",", ""), x.replace(".", "").replace(",", ".")}:
            try:
                out.append(float(y))
            except ValueError:
                pass
    return out


def arithmetic(text):
    """The sum as a tree, or None if it's anything but arithmetic."""
    t = text.strip().strip("`$ ").split("=")[0].replace("\u00d7", "*").replace("\u00f7", "/").replace("\u2212", "-").replace("^", "**")
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", t)
    t = re.sub(r"\bof\b|(?<=[\d)])\s*x\s*(?=[\d(])", "*", t)
    if len(t) > 200:
        return None
    try:
        tree = ast.parse(t.strip(), mode="eval").body
        worth(tree)
        return tree
    except ArithmeticError:
        return tree
    except (SyntaxError, ValueError, TypeError, RecursionError):
        return None


def worth(n):
    if isinstance(n, ast.Constant) and type(n.value) in (int, float):
        return n.value
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
        return -worth(n.operand)
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "sqrt" and len(n.args) == 1:
        return worth(n.args[0]) ** 0.5 if worth(n.args[0]) >= 0 else 1 / 0
    if isinstance(n, ast.BinOp):
        a, b = worth(n.left), worth(n.right)
        if isinstance(n.op, ast.Pow) and b == 2:
            return a * a
        f = {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b, ast.Div: lambda: a / b}.get(type(n.op))
        if f:
            return f()
    raise ValueError("not arithmetic")


def pressing(n):
    """The calculator's keys for a sum. An Equals after every operation: Standard works from
    left to right and Scientific by precedence, and that way both agree."""
    if isinstance(n, ast.Call):
        return pressing(n.args[0]) + ["squareRootButton"]
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow):
        return pressing(n.left) + ["xpower2Button"]
    if isinstance(n, ast.BinOp):
        a, b = n.left, n.right
        simple = lambda x: isinstance(x, ast.Constant)
        if not simple(b) and simple(a) and isinstance(n.op, (ast.Add, ast.Mult)):
            a, b = b, a
        op = {ast.Add: "plusButton", ast.Sub: "minusButton", ast.Mult: "multiplyButton", ast.Div: "divideButton"}[type(n.op)]
        return pressing(a) + [op] + _digits(worth(b)) + ["equalButton"]
    return _digits(worth(n))


def _digits(v):
    t = f"{abs(v):.15f}".rstrip("0").rstrip(".") if abs(v) < 1e15 else ""
    if not t:
        raise ValueError("too big")
    if len(t) > 17:
        t = f"{abs(v):.12g}"
    if "e" in t:
        raise ValueError("too long")
    return ["decimalSeparatorButton" if c == "." else f"num{c}Button" for c in t] + ["negateButton"] * (v < 0)


def has_numbers(task, text):
    """Every number they said is in the sum, so a slip of the model's doesn't get worked out."""
    mine = [abs(n) for n in numbers(text)]             # "100-3*7": that 3 isn't -3
    return all(any(abs(n * k - m) < 1e-9 for m in mine for k in (1, 0.01)) for x in re.findall(r"\d[\d.,]*", task) for n in numbers(x)[:1])


# ------------------------------------------------------------------ Windows

class Windows:
    """ops for a real window, through hands.ps1 (.NET's UI Automation, kept running while used)."""

    def __init__(self, h):
        self.h, self.lock, self.pressed, self.seen = h, threading.Lock(), False, None
        self.p = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                                   str(Path(__file__).with_name("hands.ps1"))], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, encoding="utf-8", creationflags=0x08000000 if os.name == "nt" else 0)
        self.answer(20)                           # "ready": it compiles for a second or two

    def answer(self, timeout):
        box = []
        t = threading.Thread(target=lambda: box.append(self.p.stdout.readline()), daemon=True)
        t.start()
        t.join(timeout)
        if not box or not box[0]:
            self.close()
            raise OSError("it stopped answering: it may be waiting for you in a window of its own")
        return json.loads(box[0])

    def ask(self, timeout=8, **what):
        with self.lock:
            self.p.stdin.write(json.dumps(what) + "\n")         # ASCII: no code page to get wrong
            self.p.stdin.flush()
            return self.answer(timeout)

    def look(self):
        """What's in the window; after a press, once it has changed (up to 1.2 s) and settled."""
        r = self.ask(op="look", h=int(self.h))
        if self.pressed:
            end, was = time.monotonic() + 1.2, self.seen
            while r == was and time.monotonic() < end:
                time.sleep(0.08)
                r = self.ask(op="look", h=int(self.h))
            end = time.monotonic() + 1.5
            while time.monotonic() < end:
                time.sleep(0.12)
                was, r = r, self.ask(op="look", h=int(self.h))
                if r == was:
                    break
        self.pressed, self.seen = False, json.loads(json.dumps(r))
        if r.get("error"):
            raise OSError("the window is gone" if not r["controls"] else r["error"])
        names, keep = {}, []
        for c in r["controls"]:                   # two with one name: "Close (2)"
            if c["name"].split(" ")[0].lower() in ("minimize", "maximize", "restore", "system") and c["kind"] != "checkbox":
                continue                          # the title bar's
            keep.append(c)
            names[c["name"]] = n = names.get(c["name"], 0) + 1
            if n > 1:
                c["name"] += f" ({n})"
        return keep, r["texts"]

    def press(self, c):
        self.pressed = True
        return self.ask(op="press", id=c["id"])["error"]

    def set(self, c, text):
        self.pressed = True
        return self.ask(op="set", id=c["id"], text=text[:4000])["error"]

    def close(self):
        try:
            self.p.kill()
        except OSError:
            pass


def use(cfg, app, task, think, **hooks):
    """Opens app if needed and does the task in it. (ok, what happened, steps)."""
    no = no_using(cfg, app)
    if no:
        return False, no, []
    if not desktop.window_of(app):
        ok, r = laptop.open_app(cfg, app)
        if not ok:
            return False, r, []
    h = desktop.wait_window(app)
    if not h:
        return False, f"{app}'s window didn't show up", []
    desktop.front(h)
    try:
        ops = Windows(h)
    except OSError:
        return False, "the part that presses buttons didn't start", []
    try:
        return run(task, app, ops, think, **hooks)
    except OSError as e:
        return False, str(e), []
    finally:
        ops.close()
