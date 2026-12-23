"""When Buddy messages you first, on Discord, and about what (config `discord_first`).

A friend who writes now and then, not a notification: at most twice a day, between 9:00 and
21:00, only while you're away from the laptop (at the desk it can just say it), and never on top
of a talk you're having. If you don't answer it writes once a day, and after three without an
answer not at all, until you write to it again."""

import json
import random
import re
from datetime import datetime
from pathlib import Path

FILE = Path(__file__).resolve().parent / "first.json"       # gitignored: when it last wrote, nothing you said
PER_DAY, APART_S, TALK_S, AWAY_S, GIVE_UP = 2, 4 * 3600, 90 * 60, 20 * 60, 3
SLOTS = {"morning": (9 * 60, 11 * 60), "day": (13 * 60, 17 * 60), "evening": (18 * 60 + 30, 20 * 60)}   # minutes of the day
LATE = 60                # minutes after its moment that it may still write, if you were at the desk
OFF = re.compile(r"^\W*(?:please )?(?:stop|don'?t|do not|no more) (?:(?:messaging|writing|texting|dm(?:ing)?|message|write|text)(?: to)? me|messages?)"
                 r"(?: (?:first|unasked|on your own|anymore|any more|please))*\W*$", re.I)
ON = re.compile(r"^\W*(?:please |yes,? )?(?:(?:you )?(?:can|may) )?(?:message|write|text|dm)(?: to)? me (?:first|on your own|now and then|sometimes)"
                r"(?: (?:please|again|too))*\W*$", re.I)

ASK = """You're writing to your human on Discord, first: they didn't ask you anything, they're away from the laptop and will see it on their phone. {about}
Write only the message: one or two short sentences, in your own voice. Don't greet them by name, don't ask whether they're okay or tell them to work or rest, don't say you miss them or are waiting, and make nothing up about their day. Never say anything about their files, code, projects or screen: you haven't seen them."""
# What it can't have anything true to say about later: their own things, and what it was told to do.
THEIRS = re.compile(r"\b(?:my|mine|our|files?|folders?|notes?|code|script|screen|desktop|clipboard|image|picture|draw|write|type|open|close|remind|timer)\b|\w\.\w{2,4}\b", re.I)
ABOUT = {
    "morning": "It's their morning: say good morning in a way that's only yours{more}.",
    "day": "Share one small, odd thought of your own{more}.",
    "evening": "It's evening: close the day with them{more}."}


def load():
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save(d):
    FILE.write_text(json.dumps(d), encoding="utf-8")


def moments(day):
    """The day's two slots and the minute each comes: the same whenever it's asked, different every day."""
    r = random.Random(f"buddy {day}")
    return {k: r.randrange(*SLOTS[k]) for k in r.sample(sorted(SLOTS), PER_DAY)}


def due(now, away_s, since_talk_s, d=None):
    """Which message is due now ("morning", "day", "evening"), or None."""
    d = load() if d is None else d
    if away_s < AWAY_S or since_talk_s < TALK_S or d.get("unanswered", 0) >= GIVE_UP:
        return None
    today = d.get("day") == str(now.date())
    if today and d.get("n", 0) >= (1 if d.get("unanswered") else PER_DAY):
        return None
    if 0 <= now.timestamp() - d.get("at", 0) < APART_S:
        return None
    m = now.hour * 60 + now.minute
    return next((k for k, at in moments(now.date()).items() if at <= m < at + LATE and not (today and k in d.get("did", []))), None)


def wrote(now, kind):
    d = load()
    if d.get("day") != str(now.date()):
        d = {"unanswered": d.get("unanswered", 0), "day": str(now.date()), "n": 0, "did": []}
    d.update(n=d["n"] + 1, at=now.timestamp(), unanswered=d.get("unanswered", 0) + 1, did=[*d["did"], kind])
    save(d)


def skipped(now, kind):
    """It couldn't write it: not tried again for this one."""
    d = load()
    if d.get("day") != str(now.date()):
        d = {"unanswered": d.get("unanswered", 0), "day": str(now.date()), "n": 0, "did": []}
    d["did"] = [*d["did"], kind]
    save(d)


def answered():
    """You wrote to it: it may write again."""
    d = load()
    if d.get("unanswered"):
        save({**d, "unanswered": 0})


def prompt(kind, more=""):
    return ASK.format(about=ABOUT[kind].format(more=more and ", " + more))


def idle_s():
    """Seconds since the laptop's mouse or keyboard was last touched."""
    import mac
    if mac.MAC:
        return mac.idle_s()
    import ctypes

    class Last(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint), ("at", ctypes.c_uint)]
    x = Last(ctypes.sizeof(Last), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(x)):
        return 0.0
    return ((ctypes.windll.kernel32.GetTickCount() - x.at) & 0xFFFFFFFF) / 1000
