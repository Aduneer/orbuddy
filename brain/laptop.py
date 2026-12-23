"""Hands on the laptop: media keys, the volume, a short list of apps, typing, the lock screen.
Shared by the brain (as tools) and live talk (as plan commands). Win32 through ctypes,
no extra packages.

Nothing outside this file's list can happen: the model only names an action or an app,
and an app is opened only when its Start-menu name is in `CONFIG["open_apps"]`. Apps that
would open the browser (web links in the Start menu) are never offered.

Typing is a shorter list, `CONFIG["type_apps"]`, and never an app where words are commands
(`NEVER_TYPE`). It only happens when your own words ask for it (`write_ask`: a pattern, not
the model's idea), in a new note, and stops when you press Esc or go to another window."""

import ctypes
import difflib
import json
import os
import re
import subprocess
import threading
import time

import desktop
import mac

# Virtual-key codes of the media keys a keyboard has.
KEYS = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "mute": 0xAD, "volume_down": 0xAE, "volume_up": 0xAF}
STEP = 2                       # each volume key press moves Windows' volume by 2 points
DEFAULT_APPS = ["Calculator", "Clock", "Notes", "TextEdit", "Finder", "Activity Monitor", "System Settings", "Music", "Spotify",
                "Discord", "Obsidian", "Steam", "Visual Studio Code"] if mac.MAC else ["Calculator", "Clock", "Notepad", "File Explorer", "Task Manager", "Settings", "Spotify",
                "Discord", "Obsidian", "Steam", "Visual Studio Code"]
ALIASES = {"note pad": "Notepad", "explorer": "File Explorer", "files": "File Explorer", "file explorer": "File Explorer",
           "vs code": "Visual Studio Code", "vscode": "Visual Studio Code", "code": "Visual Studio Code",
           "calc": "Calculator", "timer app": "Clock", "alarms": "Clock", "task manager": "Task Manager"}
if mac.MAC:
    ALIASES = {"files": "Finder", "file explorer": "Finder", "explorer": "Finder", "vs code": "Visual Studio Code", "vscode": "Visual Studio Code",
               "code": "Visual Studio Code", "calc": "Calculator", "timer app": "Clock", "alarms": "Clock", "task manager": "Activity Monitor",
               "settings": "System Settings", "text edit": "TextEdit"}
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_START = {"at": -1e9, "apps": {}}
_LOCK = threading.Lock()


def press(name, times=1):
    vk = KEYS[name]
    u = ctypes.windll.user32
    for _ in range(times):
        u.keybd_event(vk, 0, 1, 0)          # KEYEVENTF_EXTENDEDKEY: down
        u.keybd_event(vk, 0, 1 | 2, 0)      # and up
        time.sleep(0.004)


def start_apps():
    """{Start-menu name: AppID}, read at most every 10 minutes (~1 s through PowerShell)."""
    with _LOCK:
        if time.monotonic() - _START["at"] < 600 and _START["apps"]:
            return _START["apps"]
        if mac.MAC:
            _START.update(at=time.monotonic(), apps=mac.apps())
            return _START["apps"]
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-Command",
                                  "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress"],
                                 capture_output=True, text=True, timeout=20, creationflags=NO_WINDOW).stdout
            items = json.loads(out or "[]")
        except Exception:
            items = []
        apps = {}
        for it in items if isinstance(items, list) else [items]:
            name, aid = str(it.get("Name") or ""), str(it.get("AppID") or "")
            # Web links (Steam Support Center) would open the browser; store launchers'
            # links (an Epic "Discord") aren't the app itself.
            if name and aid and "://" not in aid and not aid.startswith("http") and name not in apps:
                apps[name] = aid
        _START.update(at=time.monotonic(), apps=apps)
        return apps


def types_now(cfg):
    """type_apps() without waiting for the Start menu (~1 s): the chat page asks every second."""
    if not _START["apps"] and not _LOCK.locked():
        threading.Thread(target=start_apps, daemon=True).start()
    return [a for a in cfg.get("open_apps") or DEFAULT_APPS
            if a in _START["apps"] and a in (cfg.get("type_apps") or []) and not NEVER_TYPE.search(a)]


def allowed_apps(cfg):
    """The names it may open: on the list and installed."""
    want = cfg.get("open_apps") or DEFAULT_APPS
    have = start_apps()
    return [n for n in want if n in have]


def find_app(cfg, name):
    """The allowed app `name` means, or None."""
    ok = allowed_apps(cfg)
    n = re.sub(r"\b(the|app|application|program)\b", " ", str(name).lower())
    n = re.sub(r"\s+", " ", n).strip()
    n = ALIASES.get(n, n)
    for a in ok:
        if a.lower() == n.lower():
            return a
    close = difflib.get_close_matches(n.lower(), [a.lower() for a in ok], 1, 0.75)
    if close:
        return next(a for a in ok if a.lower() == close[0])
    return None


def app_named(cfg, text):
    """The allowed app your words name ("can you open obsidian" -> Obsidian), or None:
    a planner's example ("open notepad") got copied for whatever app you said."""
    t = " " + re.sub(r"[^a-z0-9 ]", " ", text.lower()) + " "
    for alias, app in sorted(ALIASES.items(), key=lambda x: -len(x[0])):
        if f" {alias} " in t and app in allowed_apps(cfg):
            return app
    for app in allowed_apps(cfg):
        if f" {app.lower()} " in t:
            return app
    return None


def apps_named(cfg, text):
    """Every allowed app your words name, in the order you said them ("open notepad and
    obsidian"): app_named alone gave each call the first one (Notepad twice, 2026-12-21)."""
    t = " " + re.sub(r"[^a-z0-9 ]", " ", text.lower()) + " "
    found = []
    names = [(alias, app) for alias, app in ALIASES.items()] + [(app.lower(), app) for app in allowed_apps(cfg)]
    for alias, app in names:
        i = t.find(f" {alias} ")
        if i >= 0 and app in allowed_apps(cfg) and app not in [f[1] for f in found]:
            found.append((i, app))
    return [app for _, app in sorted(found)]


def open_what(text):
    """The words after "open"/"launch" in what you said, for saying which app it can't open."""
    m = re.search(r"\b(?:open|launch|start)\s+(?:up\s+)?(?:the\s+|my\s+)?([a-z0-9][a-z0-9 .+-]{0,30}?)(?:\s+(?:app|and|please|for)\b|[?.!,]|$)",
                  text, re.I)
    return m.group(1).strip() if m else ""


def open_app(cfg, name):
    app = find_app(cfg, name)
    if not app:
        ok = allowed_apps(cfg)
        return False, f"\"{name}\" isn't an app you're allowed to open (only: {', '.join(ok) or 'none'})"
    if mac.MAC:
        ok = mac.open_app(start_apps()[app])
        return ok, f"opened {app}" if ok else f"{app} didn't open"
    h = desktop.window_of(app)
    if h and desktop.front(h):
        return True, f"{app} was open already: brought it to the front"
    subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + start_apps()[app]], creationflags=NO_WINDOW)
    return True, f"opened {app}"


# ------------------------------------------------------------------ typing

TYPE_APPS = [] if mac.MAC else ["Notepad", "Obsidian"]
# Words typed here could run, delete or change things.
NEVER_TYPE = re.compile(r"terminal|powershell|command prompt|\bcmd\b|\bbash\b|\bwsl\b|ubuntu|console|registry|"
                        r"task manager|settings|control panel|file explorer|\brun\b|services|password|keepass|warden", re.I)
NEW_NOTE = {"Notepad", "Obsidian"}      # Ctrl+N is a new, empty note: what you have open stays as it was
TYPE_MAX = 4000
_WRITE = (r"(write|type|jot(?: down)?|note(?: down)?|put|add|append|(?:continue|keep|go on)\s+(?:writing|typing))"
          r"(?:\s*(:)\s*|\s+)(?=\S)")
_VERB = re.compile(r"(?:^\W*|\b(?:and|then|please|pls|you|now|just|buddy|to|also)[\s,]+)" + _WRITE, re.I)
_IT = r"it|there|(?:that|the|the same) (?:note|file|document|page)"
SAME = re.compile(r"\bsame\b|\b(?:continue|keep|go on)\s+(?:writing|typing)\b|\bappend\b", re.I)


def type_apps(cfg):
    return [a for a in allowed_apps(cfg) if a in (cfg.get("type_apps") or []) and not NEVER_TYPE.search(a)]


def write_ask(cfg, text, last=None):
    """(app, what to write, whether to go on in the same note) when your words ask it to
    type into an app: "write a haiku in notepad", "open notepad and type hello", and with
    `last` (the app it typed in lately) "now add a second one there". None otherwise."""
    names = {a.lower(): a for a in allowed_apps(cfg)}
    names.update({k: v for k, v in ALIASES.items() if v in names.values() and k not in ("code", "files", "calc")})
    some = "|".join(sorted(map(re.escape, names), key=len, reverse=True)) or "(?!)"
    m = _VERB.search(text) or re.search(rf"\b(?:{some}),?\s+" + _WRITE, text, re.I)
    if not m:
        return None
    rest = text[m.end():]
    head = re.match(rf"(?:in|into|to|on|onto|inside)\s+(?:the |my |a )?(?:new |open |same )*({some}|{_IT})(?: app| window| note| file| document)*"
                    r"(?:\s*(:)\s*|\s*[,\-]+\s*|\s+(?=[\"\u201c]))(?=\S)", rest, re.I)      # "write in notepad: hello"
    if head:
        rest = rest[head.end():]
    tail = head or re.search(rf"\s+(?:(?:in|into|to|on|onto|inside)\s+|(?=there\b))(?:the |my |a )?(?:new |open |same )*({some}|{_IT})(?: app| window| note| file| document)*"
                     r"(?:,? (?:for me|please|now))*[.!?]*$", rest, re.I)
    what = (rest[:tail.start()] if tail and not head else rest).strip()
    app = names.get(tail.group(1).lower()) if tail else None
    before = re.search(rf"\b({some})\b", text[:m.start(1)], re.I)
    go_on = False
    if not app and before:
        app = names[before.group(1).lower()]
    elif not app and tail and last:
        app, go_on = last, True
    if not app or not what:
        return None
    if (m.group(2) or head and head.group(2)) and not MADE.match(what):
        what = "\u201c" + what + "\u201d"         # after a colon: those very words
    go_on = go_on or bool(SAME.search(text[:m.end()] + (tail.group(0) if tail else "")))
    if app not in type_apps(cfg) and m.group(1).lower().split()[0] in ("put", "add", "note"):
        return None                    # "add this song to spotify"
    return app, what, go_on


FOCUS = re.compile(r"^\W*(?:(?:ok(?:ay)?|hey|buddy|now|please|and|then|can you|could you)[\s,]+)*(?:focus|switch to|go (?:back )?to|bring up|show me)\s+"
                   r"(?:on )?(?:the |my )?(.{2,30}?)(?: app| window)?(?:,? (?:please|now|again))*\W*$", re.I)


def focus_ask(cfg, text):
    """The app "focus notepad" / "switch to obsidian" names, or None. Live talk started a
    10-minute focus session for "focus note pad" (2026-12-21)."""
    m = FOCUS.match(text)
    names = {a.lower(): a for a in allowed_apps(cfg)}
    names.update({k: v for k, v in ALIASES.items() if v in names.values()})
    return names.get(m.group(1).lower().strip()) if m else None


MADE = re.compile(r"(?:an?|the|some|\d+|two|three|five|ten)\s+(?:\w+\s+){0,2}(?:poem|haiku|story|list|letter|e-?mail|note|essay|joke|"
                  r"summary|paragraph|recipe|plan|script|speech|message|sentences?|ideas|names)\b", re.I)
WRITISH = re.compile(r"\b(?:write|writing|type|typing|append|jot)\b", re.I)


def unwritten(cfg, text):
    """For an answer when words like "write ... notepad" weren't understood: the Genius said
    "the words are in there" when only Notepad had been opened (2026-12-21)."""
    app = app_named(cfg, text)
    return (f"\n\n(Nothing was typed into {app}. Don't say it was. If they wanted that, they can say: "
            f"write in {app}: and then the words.)") if app and WRITISH.search(text) else ""


def literal(what):
    """The very words to type, when you gave them; None when it's to be written ("a haiku about rain")."""
    q = re.search(r"[\"\u201c](.+)[\"\u201d]", what, re.S)
    if q:
        return q.group(1)
    if re.match(r"(?:an?|the|some|something|my|about|your|me|down|us|\d+|one|two|three|four|five|ten|another|more|out|up|that|this|it|"
                r"what|whatever|how|why)\b", what, re.I) or len(what.split()) > 8 or re.search(
                r"\b(?:poem|haiku|story|list|letter|e-?mail|note|essay|joke|summary|paragraph|recipe|plan|lyrics|code|function|"
                r"script|speech|message|sentences?|words|ideas|names)\b", what, re.I):
        return None
    return what


COMPOSE = """You write a text for someone, straight into their document. Reply with only that text, as it should stand there: no title unless they ask for one, no introduction, no comments, no quotes around it, plain text without markdown, up to a page.
What they ask for says what the text is about; it is not the text itself. For "a shopping list" you write the list; for "your wishes" you write what you wish for, one a line.
{who}"""


def compose_ask(what, before=""):
    return f"{before}Now write it: {what}" + (" (\"your\" is about you, the writer: at least three real things, in your own voice)"
                                             if re.search(r"\byours?\b|\byou\b", what, re.I) else "")


def only_text(t):
    """Without the *wiggles* it adds when it writes as itself: those aren't for a document."""
    return re.sub(r"(?m)^[ \t]+", "", re.sub(r"(?<![*\w])\*(?!\*)[a-z][^*\n]{2,60}\*(?!\*)[ \t]*", "", t)).strip()


def only_echoed(what, text):
    """The model gave the request back instead of the text ("your wishes")."""
    def bare(t):
        return re.sub(r"\W+", " ", re.sub(r"\b(?:your|my|the|an?|some)\b", " ", t.lower())).strip()
    return not bare(text) or bare(text) == bare(what)


def no_typing(cfg, app):
    """Why it won't type into app, or "" if it may."""
    if app in type_apps(cfg):
        return ""
    if NEVER_TYPE.search(app):
        return f"you never type into {app}: words are commands there"
    return (f"you're not allowed to type into {app} (only: {', '.join(type_apps(cfg)) or 'none'}; they can change that "
            "in the settings, under Laptop)")


def write_in(cfg, app, text, go_on=False):
    """Types text into an allowed app, opening it if needed. (ok, what happened)."""
    if mac.MAC:
        return False, "typing into apps doesn't work on a Mac yet"
    if no_typing(cfg, app):
        return False, no_typing(cfg, app)
    text = "".join(c for c in text.replace("\r\n", "\n") if c == "\n" or c >= " " and c != "\x7f").strip()[:TYPE_MAX]
    if not text:
        return False, "there was nothing to write"
    if not desktop.window_of(app, sure=True):
        ok, r = open_app(cfg, app)
        if not ok:
            return False, r
    end = time.monotonic() + 12
    while not (h := desktop.window_of(app, sure=True)) and time.monotonic() < end:
        time.sleep(0.25)
    if not h or not desktop.front(h):
        return False, f"{app} didn't come to the front, so nothing was typed"
    time.sleep(0.4)
    if go_on:
        text = "\n" + text
        if app in NEW_NOTE:
            desktop.combo(0x11, 0x23)        # Ctrl+End: after what's there
            time.sleep(0.2)
    elif app in NEW_NOTE:
        desktop.combo(0x11, 0x4E)            # Ctrl+N
        time.sleep(0.7)
        end = time.monotonic() + 4           # a slow laptop: until the new note is really there
        while desktop.field(h) and time.monotonic() < end:
            time.sleep(0.1)
        if desktop.field(h):
            return False, f"{app} didn't open a new note, so nothing was typed"
        if not desktop.in_front(h):          # some open a new window for it
            h = desktop.window_of(app, sure=True) or h
    n, why = desktop.put_text(h, text)
    if why:
        return n > 0, f"typed only {n} of {len(text)} letters into {app}, then stopped: {why}"
    return True, f"typed it into {app}" + ("" if go_on or app not in NEW_NOTE else ", in a new note")


def media(action):
    action = {"play": "play_pause", "pause": "play_pause", "resume": "play_pause", "skip": "next",
              "back": "previous"}.get(action, action)
    if action not in ("play_pause", "next", "previous"):
        return False, f"no such media action: {action}"
    mac.media(action) if mac.MAC else press(action)
    return True, {"play_pause": "pressed play/pause", "next": "skipped to the next track",
                  "previous": "went back a track"}[action]


def volume(change, amount=None):
    """up/down by `amount` points (default 10), set to `amount` percent, or mute (toggles)."""
    if change == "mute":
        mac.volume("mute") if mac.MAC else press("mute")
        return True, "muted or unmuted the laptop's sound"
    try:
        n = int(amount) if amount is not None else (10 if change in ("up", "down") else None)
    except (TypeError, ValueError):
        n = None
    if change == "set" and n is not None:
        n = max(0, min(100, n))
        if mac.MAC:
            return mac.volume("set", n), f"set the laptop's volume to {n}%"
        press("volume_down", 100 // STEP)    # to 0 (it can't be read without COM), then up
        press("volume_up", round(n / STEP))
        return True, f"set the laptop's volume to {n}%"
    if change in ("up", "down"):
        n = max(STEP, min(100, n or 10))
        if mac.MAC:
            return mac.volume(change, n), f"turned the laptop's volume {change} by {n}%"
        press("volume_" + change, max(1, round(n / STEP)))
        return True, f"turned the laptop's volume {change} by {n}%"
    return False, f"no such volume change: {change}"


def lock():
    mac.lock() if mac.MAC else ctypes.windll.user32.LockWorkStation()
    return True, "locked the laptop's screen"
