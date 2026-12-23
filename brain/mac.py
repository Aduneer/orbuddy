"""What's different on a Mac: starting apps, the clipboard, the screen, the volume, keeping helper
programs from outliving us, its own voices. The other files ask here where they'd ask Windows."""

import ctypes
import io
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAC = sys.platform == "darwin"
APP = Path.home() / "Applications" / "Buddy.app"

# The pages say "Windows" and "PC" where they mean the computer you're at.
WORDS = [(a, b) for a, b in (
    ("Windows' default", "the Mac's default"), ("a Windows voice", "a Mac voice"),
    ("Ctrl+Alt+B", "\u2303\u2325B"), ("next to the clock", "in the menu bar"), ("with a right click", "with a click"),
    ("tray icon", "menu bar icon"), ("from the tray", "from the menu bar"), ("on your PC", "on your Mac"),
    ('"open Notepad", "write a haiku in Notepad"', '"open TextEdit"'), ("a wish list in Notepad", "a wish list"),
    (" When you ask, the pencil lets it type there and the hand lets it press the app\u2019s buttons; Esc stops either", ""),
    ("the graphics card goes back", "the memory goes back"), ("The graphics card is the buddy's brain's again. ", ""),
    ("and the whole graphics card while it runs", "and most of the Mac's graphics chip while it runs"), ("freeing the graphics card", "making room"),
    ("this PC", "this Mac"), ("This PC", "This Mac"), ("Free the graphics card for images", "Free the memory for images"), ("made on your graphics card", "made on your Mac"),
    ("on the graphics card", "on the Mac's graphics chip"), ("On the graphics card", "On the Mac's graphics chip"),
    ("wants about 8 GB on the card", "wants a Mac with 24 GB"))]


def words(page):
    """A page in a Mac's words. JavaScript strings are in single quotes: an apostrophe added there would end one."""
    if not MAC:
        return page
    for a, b in WORDS:
        page = page.replace(a, b.replace("'", "\u2019"))
    return page.replace("</head>", "<style>.nomac{display:none!important}</style></head>", 1)


def on_main(f, *a):
    """Menus and windows may only be touched from a Mac program's main thread."""
    from PyObjCTools import AppHelper
    AppHelper.callAfter(f, *a)


def open_path(p):
    subprocess.Popen(["open", str(p)])


def ram_gb():
    n = ctypes.c_uint64()
    size = ctypes.c_size_t(8)
    ctypes.CDLL(None).sysctlbyname(b"hw.memsize", ctypes.byref(n), ctypes.byref(size), None, 0)
    return round(n.value / 2**30)


def chip():
    return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip() or "Mac"


def cores():
    """The fast ones: work spread over the slow ones too waits for them."""
    out = subprocess.run(["sysctl", "-n", "hw.perflevel0.physicalcpu"], capture_output=True, text=True).stdout.strip()
    return max(2, int(out)) if out.isdigit() else 4


def tie_to_us(proc):
    """A shell that waits for this process to be gone and then ends `proc`, however we ended."""
    script = ('while kill -0 "$0" 2>/dev/null; do kill -0 "$1" 2>/dev/null || exit 0; sleep 2; done; '
              'kill "$1" 2>/dev/null; sleep 5; kill -9 "$1" 2>/dev/null')
    try:
        subprocess.Popen(["/bin/sh", "-c", script, str(os.getpid()), str(proc.pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except OSError:
        return False


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def running(names):
    """Whether one of those apps is open, by its name as "LM Studio.exe" or "LM Studio"."""
    want = {re.sub(r"\.exe$", "", n).lower() for n in names}
    out = subprocess.run(["ps", "-axco", "comm"], capture_output=True, text=True).stdout
    return any(line.strip().lower() in want for line in out.splitlines())


def pick_folder():
    r = subprocess.run(["osascript", "-e", 'activate', "-e", 'POSIX path of (choose folder with prompt "A folder Buddy may read in")'],
                       capture_output=True, text=True, timeout=600)
    return r.stdout.strip().rstrip("/")                # nothing when you cancel


def idle_s():
    import Quartz
    return float(Quartz.CGEventSourceSecondsSinceLastEventType(Quartz.kCGEventSourceStateCombinedSessionState, 0xFFFFFFFF))


# ------------------------------------------------------------------ windows

WINDOWS = {}          # title -> its process (window.py)


def open_window(url, title, w, h):
    """The page in a window of its own (window.py), or that window to the front."""
    if not raise_window(title):
        WINDOWS[title] = subprocess.Popen([sys.executable, str(HERE / "window.py"), url, title, str(w), str(h)], cwd=HERE,
                                          stdout=subprocess.DEVNULL, stderr=open(HERE / "window.log", "ab"))


def raise_window(title):
    p = WINDOWS.get(title)
    if not p or p.poll() is not None:
        return False
    from AppKit import NSRunningApplication
    app = NSRunningApplication.runningApplicationWithProcessIdentifier_(p.pid)
    return bool(app and app.activateWithOptions_(3))


# ------------------------------------------------------------------ voices

def voices():
    """The English voices `say` has, the plain ones: not Bells, Bubbles and friends."""
    odd = {"Albert", "Bad News", "Bahh", "Bells", "Boing", "Bubbles", "Cellos", "Good News", "Jester", "Organ", "Superstar", "Trinoids",
           "Whisper", "Wobble", "Zarvox", "Fred", "Junior", "Kathy", "Ralph"}
    try:
        out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    found = [m[1].strip() for m in re.finditer(r"^(.+?)\s+en[_-]\w+\s+#", out, re.M)]
    return [n for n in dict.fromkeys(found) if n.split(" (")[0] not in odd]


def say_pcm(text, voice, rate):
    """One line in a Mac voice: 16-bit mono at 22050 Hz."""
    import wave
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "line.wav"
        cmd = ["say", *(["-v", voice] if voice else []), "-r", str(180 + 12 * int(rate)), "-o", str(out), "--data-format=LEI16@22050"]
        r = subprocess.run(cmd, input=text, capture_output=True, text=True, timeout=60)
        if r.returncode or not out.is_file():
            raise RuntimeError("the Mac voice stopped")
        with wave.open(str(out)) as w:
            return w.readframes(w.getnframes())


# ------------------------------------------------------------------ apps, sound, the lock

def apps():
    """{name: path} of what's installed."""
    found = {"Finder": "/System/Library/CoreServices/Finder.app"}
    for d in (Path.home() / "Applications", Path("/Applications"), Path("/Applications/Utilities"), Path("/System/Applications"),
              Path("/System/Applications/Utilities")):
        for a in sorted(d.glob("*.app")) if d.is_dir() else []:
            found.setdefault(a.stem, str(a))
    found.pop("Buddy", None)
    return found


def open_app(path):
    return subprocess.run(["open", path], capture_output=True, timeout=20).returncode == 0


def media(action):
    """A press of the keyboard's own media key. macOS asks you once whether Buddy may (Accessibility)."""
    import Quartz
    from AppKit import NSEvent
    key = {"play_pause": 16, "next": 17, "previous": 18}[action]
    for down in (True, False):
        e = NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
            14, (0, 0), 0xA00 if down else 0xB00, 0, 0, None, 8, key << 16 | (0xA if down else 0xB) << 8, -1)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, e.CGEvent())


def volume(change, n=None):
    script = {"mute": "set volume output muted not (output muted of (get volume settings))",
              "set": f"set volume output volume {n}",
              "up": f"set volume output volume ((output volume of (get volume settings)) + {n})",
              "down": f"set volume output volume ((output volume of (get volume settings)) - {n})"}[change]
    return subprocess.run(["osascript", "-e", script], capture_output=True, timeout=10).returncode == 0


def lock():
    ctypes.CDLL("/System/Library/PrivateFrameworks/login.framework/Versions/Current/login").SACLockScreenImmediate()


# ------------------------------------------------------------------ the screen and the clipboard

def _jpeg(im, edge=1600):
    im = im.convert("RGB")
    im.thumbnail((edge, edge))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=88)
    return b.getvalue()


def capture():
    """(JPEG, title) of the front window that isn't ours. macOS asks you once whether Buddy may look (Screen Recording)."""
    import Quartz
    from PIL import Image
    ours = {os.getpid(), *(p.pid for p in WINDOWS.values())}
    for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements, 0) or []:
        b = w.get("kCGWindowBounds", {})
        if w.get("kCGWindowLayer") or w.get("kCGWindowOwnerPID") in ours or b.get("Width", 0) < 120 or b.get("Height", 0) < 80:
            continue
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "w.png"
            subprocess.run(["screencapture", "-x", "-o", "-l", str(w["kCGWindowNumber"]), str(out)], capture_output=True, timeout=10)
            if out.is_file():
                with Image.open(out) as im:
                    return _jpeg(im), str(w.get("kCGWindowName") or w.get("kCGWindowOwnerName") or "")
        break
    return None, ""


def clip_text():
    from AppKit import NSPasteboard
    return str(NSPasteboard.generalPasteboard().stringForType_("public.utf8-plain-text") or "")


def clip_read():
    """As desktop.clip_read."""
    from AppKit import NSPasteboard
    from PIL import Image
    p = NSPasteboard.generalPasteboard()
    kinds = [str(t) for t in p.types() or []]
    if any(t in kinds for t in ("org.nspasteboard.ConcealedType", "org.nspasteboard.TransientType")):       # password managers' marks
        return "secret", None
    text = p.stringForType_("public.utf8-plain-text")
    if text:
        return "text", str(text)
    for t in ("public.png", "public.tiff"):
        data = p.dataForType_(t)
        if data:
            with Image.open(io.BytesIO(bytes(data))) as im:
                return "image", _jpeg(im)
    return "", None


def clip_write(text):
    from AppKit import NSPasteboard
    p = NSPasteboard.generalPasteboard()
    p.clearContents()
    return bool(p.setString_forType_(text, "public.utf8-plain-text"))


_AGAIN = []


def when_opened_again(f):
    """Buddy.app opened while it's running (its launcher tells us): its window, please."""
    from Foundation import NSDistributedNotificationCenter, NSObject

    class Again(NSObject):
        def opened_(self, note):
            f()
    _AGAIN.append(Again.alloc().init())
    NSDistributedNotificationCenter.defaultCenter().addObserver_selector_name_object_(_AGAIN[-1], "opened:", "com.orbuddy.open", None)


def ours_first():
    """The menu bar only: no icon in the Dock for the brain itself."""
    from AppKit import NSApplication
    NSApplication.sharedApplication().setActivationPolicy_(1)
