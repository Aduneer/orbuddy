"""Personalities you make yourself: a name and a short description, which the model turns
into a proper character (or your words as they are). They sit in personalities.json next to
this file and join buddy_brain's MODES, so everything that takes a mode takes them: the
app, the tray, "switch to captain mode", debates, live talk, the pet's and the buddy's eyes."""

import json
import re
from pathlib import Path

FILE = Path(__file__).parent / "personalities.json"
EYES = ("normal", "focus", "happy", "sleepy", "surprised", "drowsy", "squint", "wink", "curious")
# LED colours, 0-1: strong ones, the buddy's LED washes out pastels.
COLOURS = {"lilac": (0.6, 0.35, 1.0), "blue": (0.05, 0.5, 1.0), "teal": (0.0, 0.9, 0.8), "green": (0.15, 1.0, 0.35),
           "lime": (0.6, 1.0, 0.0), "gold": (1.0, 0.75, 0.0), "orange": (1.0, 0.45, 0.05), "red": (1.0, 0.05, 0.0),
           "pink": (1.0, 0.2, 0.6)}
FEELS = ("happy", "excited", "serious", "thinking", "calm", "shout")
MOST = 30

# Style asked for, never example lines: a small model repeats those word for word.
WRITE = """Someone is making a personality for their small desk companion, a talking creature with two big eyes. They call it "{name}" and describe it like this:
{about}

Write it up. Keep everything they asked for and make it vivid and specific. It talks to one person, "your human". Reply with exactly these lines and nothing else:
TAGLINE: what it is, 3 to 6 words
WHO: 2 or 3 sentences about who it is, starting with "A" or "An": its temper, what it loves, how it treats its human
TALKS: 1 or 2 sentences starting with "You talk": its way of speaking, described, with no example lines
FEELS: the 3 or 4 that suit it, from: happy, excited, serious, thinking, calm, shout
EYES: the one that suits it, from: normal, focus, happy, sleepy, surprised, drowsy, squint, wink, curious
COLOUR: the one that suits it, from: lilac, blue, teal, green, lime, gold, orange, red, pink
VOICE: female or male"""


def ident(name):
    """Its key: letters and digits, 15 at most (the buddy's g_modeName)."""
    return re.sub(r"[^a-z0-9]", "", name.lower())[:15]


def flat(s, n):
    return " ".join(str(s or "").split())[:n]


def read(text, about):
    """What the model wrote, as the editor's fields; its misses filled in from yours."""
    def line(k):
        m = re.search(rf"^\W*{k}\W*:\W*(.+)$", text or "", re.M | re.I)
        return m.group(1).strip().strip("*\"") if m else ""

    def one(k, choices, other):
        return next((c for c in choices if re.search(rf"\b{c}\b", line(k), re.I)), other)
    who = " ".join(x for x in (line("WHO"), line("TALKS")) if x)
    return {"tagline": flat(line("TAGLINE").rstrip("."), 60), "who": flat(who if len(who) > 40 else about, 1500),
            "feels": [f for f in FEELS if re.search(rf"\b{f}\b", line("FEELS"), re.I)] or ["happy", "thinking", "serious", "calm"],
            "eyes": one("EYES", EYES, "normal"), "colour": one("COLOU?R", COLOURS, "lilac"),
            "female": not re.search(r"\bmale\b", line("VOICE"), re.I)}


def check(p, caramel, kokoro, taken):
    """A personality from the page as it's saved, or a ValueError that says what's wrong."""
    name, about = flat(p.get("name"), 24), flat(p.get("about"), 1000)
    key = ident(name)
    if not key:
        raise ValueError("give it a name (letters or digits)")
    if key in taken:
        raise ValueError(f"there's already one called {name}")
    who = flat(p.get("who"), 1500) or about
    if len(who) < 10:
        raise ValueError("describe it first: a few words will do")
    return key, {"name": name, "about": about, "tagline": flat(p.get("tagline"), 60) or "one of yours", "who": who,
                 "feels": [f for f in FEELS if f in (p.get("feels") or [])] or ["happy", "thinking", "serious", "calm"],
                 "eyes": p.get("eyes") if p.get("eyes") in EYES else "normal",
                 "colour": p.get("colour") if p.get("colour") in COLOURS else "lilac",
                 "caramel": p.get("caramel") if p.get("caramel") in caramel else next(iter(caramel)),
                 "kokoro": p.get("kokoro") if p.get("kokoro") in kokoro else "af_heart"}


def as_mode(p):
    """The same as an entry of MODES."""
    return {"own": True, "label": f"{p['name']}: {p['tagline']}", "feels": " ".join(p["feels"]), "who": p["who"],
            "caramel": p["caramel"], "kokoro": p["kokoro"], "finish": 0.3,
            "look": (COLOURS.get(p["colour"], COLOURS["lilac"]), p["eyes"])}


def load(path=None):
    """{key: personality}; a file that doesn't parse gives none (and is left alone)."""
    try:
        d = json.loads((path or FILE).read_text(encoding="utf-8"))
        need = {"name", "tagline", "who", "feels", "eyes", "colour", "caramel", "kokoro"}
        return {k: p for k, p in d.items() if isinstance(p, dict) and need <= set(p) and ident(k) == k}
    except (OSError, ValueError, AttributeError):
        return {}


def save(all_, path=None):
    p = path or FILE
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(all_, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(p)
