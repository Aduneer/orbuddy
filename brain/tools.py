"""Buddy's small tools, each with its own switch under Tools: off, ask first, or allowed.

    web     looks something up (web.py)
    calc    a real calculator for sums: small models get them wrong
    files   lists and reads text files, only in folders you picked

Your words ask for them, never the model or a page it read. None of them writes, deletes or starts anything.
"""
import ast
import math
import operator
import os
import re
import stat
import sys
from pathlib import Path

STATES = ("off", "ask", "on")
KEYS = ("tool_web", "tool_calc", "tool_files")

# ---- the calculator

_NUM = r"\d[\d,]*(?:\.\d+)?|\.\d+"
_ASK = re.compile(r"\b(?:what(?:'s| is| are)|whats|how much (?:is|are)|calculate|compute|work out|solve|evaluate|add up|equals?|use (?:the |your |a )?calculator)\b|=\s*\??\s*$", re.I)
_VERB = re.compile(r"\b(?:calculate|compute|work out|evaluate|how much)\b", re.I)
_WORDS = ((r"\b(?:multiplied by|times)\b|[×·]|(?<=\d)\s*x\s*(?=[\d(])", "*"), (r"\bdivided by\b|÷", "/"), (r"\bplus\b", "+"), (r"\bminus\b|−", "-"),
          (r"\bto the power of\b|\^", "**"), (r"\bsquared\b|²", "**2"), (r"\bcubed\b|³", "**3"),
          (r"\b(?:the )?square root of\b|√", " sqrt "), (r"\bfactorial of\s+(\d+)", r"fact(\1)"), (r"(\d+)\s*(?:!|factorial\b)", r"fact(\1)"),
          (r"(?:%|\bper ?cent)\s*of\b", "/100*"), (r"(?:%|\bper ?cent\b)", "/100"), (r"\bmod(?:ulo)?\b", " mod "), (r"\bpi\b|π", " pi "))
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Mod: operator.mod,
        ast.Pow: None, ast.USub: operator.neg, ast.UAdd: operator.pos}


def _value(n):
    if isinstance(n, ast.Expression):
        return _value(n.body)
    if isinstance(n, ast.Constant) and type(n.value) in (int, float):
        return n.value
    if isinstance(n, ast.Name) and n.id == "pi":
        return math.pi
    if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
        return _OPS[type(n.op)](_value(n.operand))
    if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
        a, b = _value(n.left), _value(n.right)
        if isinstance(n.op, ast.Pow):
            if abs(b) > 1000 or abs(a) > 1 and abs(b) * math.log10(abs(a)) > 300:
                raise ValueError("too big")
            r = a ** b
            if isinstance(r, complex):
                raise ValueError("not a real number")
            return r
        if isinstance(n.op, ast.Div) and isinstance(a, int) and isinstance(b, int) and b and a % b == 0:
            return a // b
        return _OPS[type(n.op)](a, b)
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and len(n.args) == 1 and not n.keywords:
        a = _value(n.args[0])
        if n.func.id == "sqrt" and a >= 0:
            r = math.sqrt(a)
            return int(r) if r == int(r) else r
        if n.func.id == "fact" and isinstance(a, int) and 0 <= a <= 100:
            return math.factorial(a)
    raise ValueError("not a sum")


def show(v):
    if isinstance(v, int):
        return f"{v:,}" if abs(v) < 10 ** 30 else f"{float(v):.6g}"
    if not math.isfinite(v):
        raise ValueError("too big")
    if v and not 1e-6 <= abs(v) < 1e15:
        return f"{v:.8g}"
    return f"{v:,.10f}".rstrip("0").rstrip(".") if abs(v) < 1e5 else f"{v:,.4f}".rstrip("0").rstrip(".")


def sum_in(q):
    """("17 × 23", "391") when the message is a sum in numbers; None for a word problem, a date, a score."""
    if len(q) > 200 or not re.search(r"\d", q):
        return None
    t = q.strip()
    if re.fullmatch(r"\W*\d+(?:[/-]\d+)+\W*", t) and not re.search(r"=", t) or re.search(r"\b24/7\b|\b\d{4}-\d\d?-\d\d?\b|\b\d\d?/\d\d?/\d\d", t):
        return None
    s = " " + t + " "
    for a, b in _WORDS:
        s = re.sub(a, b if "\\" in b else (lambda m, b=b: f" {b.strip()} " if b.strip().isalpha() else b), s, flags=re.I)
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)
    parts = re.findall(r"(?:(?:sqrt|fact|mod|pi)\b|\*\*|[\d.()+\-*/]|\s)+", s)
    parts = [p.strip(" .") for p in parts]
    parts = [p for p in parts if re.search(r"\d", p) and re.search(r"[+\-*/]|sqrt|fact|mod", re.sub(r"^[-+]", "", p))]
    if len(parts) != 1:
        return None
    e = parts[0]
    rest = re.sub(r"[\W\d_]+", " ", s.replace(e, " ")).strip()
    if rest and not _ASK.search(t):
        return None
    if re.fullmatch(r"\d{1,2}\s?[/-]\s?\d{1,2}", e) and not (_VERB.search(t) or re.search(r"\d\s+[/-]\s+\d|divided|minus", t, re.I)):
        return None                     # "what's 9/11", "what's a 50-50"
    if len(rest.split()) > 8:
        return None                     # there's more to it than the sum
    code = re.sub(r"sqrt\s*(" + _NUM + r")", r"sqrt(\1)", e).replace("mod", "%")
    code = re.sub(r"\b0+(?=\d)", "", code)
    try:
        v = show(_value(ast.parse(code.strip(), mode="eval")))
    except ZeroDivisionError:
        v = "impossible: nothing can be divided by zero"
    except (ValueError, SyntaxError, OverflowError, TypeError, MemoryError, RecursionError):
        return None
    nice = re.sub(r"\s+", " ", e.replace("**", "^").replace("/100*", "% of ").replace("*", " × ").replace("sqrt", "√").replace("/", " ÷ ")).strip()
    nice = re.sub(r"fact\((\d+)\)", r"\1!", nice)
    return nice, v


# ---- files, in your folders only

TEXT = {".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".log", ".py", ".js", ".ts", ".html", ".htm", ".css", ".c", ".h", ".cpp", ".ino", ".java", ".cs",
        ".rs", ".go", ".rb", ".php", ".sh", ".ps1", ".bat", ".cmd", ".xml", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".tex", ".srt", ".rst", ".sql"}
SECRET = re.compile(r"^\.|passwor[dt]|passwd|secret|credential|token|private.?key|^id_(?:rsa|ed25519|ecdsa)|\.(?:pem|key|pfx|p12|kdbx|ppk|env)$|recovery.?codes?|seed.?phrase", re.I)
SKIP = {"node_modules", "__pycache__", "$recycle.bin", "venv", "site-packages", "appdata"}
MOST, DEEP = 5000, 6

_READ = re.compile(r"\b(?:read|summari[sz]e|sum up|what(?:'s| is| does| do)|whats|look (?:at|in|into|through)|go through|check|explain|open|find|tell me|quiz|"
                   r"according to|translate|show|review|proofread|how|when|who|which|where|does|is|are)\b", re.I)
_FILE = re.compile(r"\b(?:files?|documents?|notes?|text)\b", re.I)
_LIST = re.compile(r"\b(?:list|show|what(?:'s| is| are| do i have)|whats|what|which|see|name|how many)\b.*\b(?:files?|folders?|directory|documents)\b", re.I)
_FOLDER = re.compile(r"\b(?:what(?:'s| is| files| do i have)?|whats|list|show|which|see|look|read|open|how many|anything|is there)\b.{0,30}\b(?:in|inside|into|of|from|at)\s+(?:my |the |that |your )?"
                     r"([\w.-]+(?: [\w.-]+){0,3}? (?:folder|directory))\b")
_NAMED = re.compile(r"(?<![\w./@-])([\w-]+\.(?:txt|md|csv|tsv|json|log|py|html?|css|ino|cpp|java|xml|ya?ml|toml|ini|tex|sql|pdf|docx?|xlsx?|pptx?))(?![\w.]|/)")


# Naming a file only asks for it to be read in words like these: "how do i write a readme.md" doesn't.
_WANTS = re.compile(r"\b(?:read|summari[sz]e|sum up|look (?:at|in|into|through)|go through|check|open|show|explain|review|proofread|translate|"
                    r"what(?:'s| is| does| do| did)|whats|(?:what|how) about|says?|according to|is in|'s in)\b|^\W*and\b", re.I)
_MAKES = re.compile(r"\b(?:write|create|make|save|name|call|rename|how (?:do|can|would|should|to))\b", re.I)
_ABOUT = re.compile(r"^\W*(?:(?:and|what about|how about|and what about)\s+)(?:the |my )?([\w .-]{3,60}?)\W*$")


def folder_ok(value):
    """A folder to read in, checked. ValueError, for you to read."""
    v = str(value or "").strip().strip('"').strip()
    d = Path(v).expanduser()
    if not v or not d.is_absolute() or not d.is_dir():
        raise ValueError("a folder that's there")
    d = d.resolve()
    home = Path.home().resolve()
    if sys.platform == "darwin":
        system = [Path(p).resolve() for p in ("/System", "/Library", "/usr", "/bin", "/sbin", "/etc", "/Applications", home / "Library")]
    else:
        system = [Path(os.environ[k]).resolve() for k in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "APPDATA", "LOCALAPPDATA") if os.environ.get(k)]
    if d == Path(d.anchor) or d == home or d in home.parents or any(d == s or s in d.parents for s in system):
        raise ValueError("a folder of your own, not a whole drive, your whole user folder or Windows' own")
    return str(d)


def _inside(p, root):
    """p itself, unless it's hidden or a link that leads out of root."""
    try:
        s = os.lstat(p)
        if sys.platform == "darwin":
            if p.name.startswith(".") or s.st_flags & stat.UF_HIDDEN:
                return False
        elif s.st_file_attributes & (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM):
            return False
        real = p.resolve()
        return real == root or root in real.parents
    except (OSError, AttributeError, RuntimeError):
        return False


def walk(folders):
    """(folders, files) in them, as paths. Hidden ones, links that lead out and what looks like a password isn't there at all."""
    dirs, files = [], []
    for f in folders:
        root = Path(f)
        if not root.is_dir():
            continue
        root = root.resolve()
        todo = [(root, 0)]
        while todo and len(files) < MOST:
            d, deep = todo.pop(0)
            dirs.append(d)
            try:
                inside = sorted(d.iterdir(), key=lambda p: p.name.lower())
            except OSError:
                continue
            for p in inside:
                if SECRET.search(p.name) or p.name.lower() in SKIP or not _inside(p, root):
                    continue
                if p.is_dir():
                    if deep < DEEP:
                        todo.append((p, deep + 1))
                elif len(files) < MOST:
                    files.append(p)
    return dirs, files


def _said(name, q):
    return re.search(r"(?<![\w.-])" + re.escape(name.lower()) + r"(?![\w-]|\.\w)", q)


def files_ask(folders, q):
    """("list", a folder), ("read", a file), or None: only what q names itself."""
    if len(q) > 400:
        return None
    low = q.lower().replace("’", "'")
    gone = _FOLDER.search(low) or _WANTS.search(low) and not _MAKES.search(low) and _NAMED.search(low)     # it isn't there: say so, never a guess
    if not folders:
        return ("none", gone.group(1)) if gone else None
    dirs, files = walk(folders)
    whole = [p for p in files if _said(p.name, low)]
    stems = [p for p in files if len(p.stem) > 2 and _said(p.stem, low)] if _FILE.search(q) and _READ.search(q) else []
    if not whole and not stems and _ABOUT.search(low):          # "and the shopping list?"
        stems = [p for p in files if p.stem.lower() == _ABOUT.search(low).group(1).strip()]
    named = max(whole or stems, key=lambda p: (len(p.name), p.stat().st_mtime), default=None) if whole or stems else None
    if named:
        return ("read", named)
    if _LIST.search(q):
        there = [d for d in dirs if _said(d.name, low)]
        if there:
            return ("list", max(there, key=lambda d: (len(d.name), -len(d.parts))))
        if len(folders) == 1 and re.search(r"\b(?:my|the|that|your) (?:files|folder)\b", low):
            return ("list", Path(folders[0]).resolve())
    return ("none", gone.group(1)) if gone else None


def read(p, most=60_000):
    """(its text, "") or ("", why not, for the model to pass on)."""
    if p.suffix.lower() not in TEXT:
        return "", f"{p.name} isn't a text file, and you can only read text files (notes, code, CSV)"
    page = p.suffix.lower() in (".html", ".htm")
    try:
        with open(p, "rb") as f:
            b = f.read(1_000_000 if page else most * 2)
    except OSError:
        return "", f"{p.name} couldn't be opened"
    if b"\0" in b and b[:2] not in (b"\xff\xfe", b"\xfe\xff"):
        return "", f"{p.name} isn't really text"
    t = b.decode("utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")
    if page:
        import web
        x = web.Text()                              # what it says, not its tags
        x.feed(t)
        t = "\n".join(s for s in (re.sub(r"\s+", " ", x).strip() for x in "".join(x.out).split("\n")) if s) or t
    t = t[:most]
    return (t, "") if t.strip() else ("", f"{p.name} is empty")


def listing(d, most=40):
    """What's in a folder, one a line, and how many there are."""
    dirs, files = [], []
    for p in sorted(d.iterdir(), key=lambda p: p.name.lower()):
        if SECRET.search(p.name) or not _inside(p, d.resolve()):
            continue
        (dirs if p.is_dir() else files).append(p)
    names = [f"{p.name} (folder)" for p in dirs] + [p.name for p in files]
    return "\n".join(names[:most]) + (f"\n... and {len(names) - most} more" if len(names) > most else ""), len(dirs), len(files)
