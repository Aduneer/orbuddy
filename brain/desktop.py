"""The laptop's windows, clipboard and keyboard, for things you ask for: look at the window
you're in, read or fill the clipboard, bring an app to the front, type into it. Win32
through ctypes. laptop.py decides what's allowed; nothing here runs by itself."""

import ctypes
import io
import os
import re
import time
from ctypes import wintypes

import mac

# "What's on my screen?", "what does this error mean" with nothing after it. Not "lock my
# screen" or "is my screen too bright".
SCREEN_ASK = re.compile(
    r"\b(?:what|what's|whats|read|explain|see|look|summari[sz]e|help|translate|describe|tell|check|find|who|which|where|how|why)\b"
    r".{0,60}?\b(?:on|at|see|of|in|from) (?:my|the|this) (?:screen|window)\b"
    r"|\bwhat am i looking at\b|\bcan you see (?:my screen|this)\b"
    r"|^.{0,40}\bthis (?:error|window|page|graph|chart|code|dialog|popup|message)\b(?: mean| say| here| about| for me| please)*\W*$", re.I)
# Something to be made of it, which goes back on the clipboard; else it's a question about it.
MAKE = (r"make|turn|rewrite|reword|rephrase|translate|fix|correct|shorten|summari[sz]e|sum up|expand|"
        r"format|convert|clean up|tidy|proofread|polish|improve|bullet|flash ?cards?|simplify|continue|reply to|"
        r"answer to|write")
CLIP_MAKE = re.compile(rf"\b(?:{MAKE})\b", re.I)
# The clipboard is read only when you ask for what's on it (clip_ask): not for the word alone
# ("what is a clipboard?"), a story ("i copied my homework"), or putting something there.
CLIP_THAT = re.compile(r"\b(?:(?:what|the \w+(?: \w+)?|something|that) i(?:'ve| have)?(?: just)? copied|what did i (?:just )?copy|"
                       r"i(?:'ve| have)? (?:just )?copied (?:an?|some|something|this|the)\b|(?:my|the|this) copied \w+|"
                       r"(?:on|in|from|of|at|use|using|read|show(?: me)?|check|see|paste|type|explain|describe|does|"
                       rf"edit|change|{MAKE}) (?:my|the|this) clipboard)\b", re.I)
CLIP_WANT = re.compile(r"\?|\b(?:what|whats|which|who|why|how|where|read|show|tell|see|look|check|explain|describe|use|using|paste|type|put|"
                       r"find|list|count|give|help|answer|compare|plan|solve|draft|say|says)\b", re.I)
CLIP_NOT = re.compile(r"\b(?:what(?:'s| is| are|s) (?:an?|the|my) clipboard|where(?:'s| is|s) (?:my|the) clipboard|how (?:do|does|can|could|to|would|should)\b.*\bclipboard|"
                      r"clipboard (?:history|manager|work|works|app|settings?|shortcut|private|safe|secure|empty|full)|"
                      r"(?:clear|empty|wipe|delete|erase|reset)\b.{0,20}\bclipboard|clean(?: up| out)? (?:my|the) clipboard|"
                      r"(?:copy|put|save|add|place|store) (?:it|that|this|the \w+|your \w+|them)(?: \w+)? (?:to|onto|on|into|in) (?:my|the) clipboard)\b", re.I)
# Told not to look, or asked who can: no reason to look at the screen or the clipboard.
_THEM = r"(?:clipboard|copied|copy|screen|window)\b"
_LOOK = (r"(?:look|read|see|check|use|open|access|view|peek|touch|watch|show|send|share|save|store|paste|type|put|explain|describe|edit|change|tell|"
         r"using|making|writing|describing|improving|translating|summari[sz]ing|sharing|saving|pasting|typing|changing|rewriting|rephrasing)")
REFUSED = re.compile(r"\b(?:(?<!\bi )(?:don'?t|do not|never|can'?t|cannot)|i (?:don'?t|do not|never) (?:want|like|need)(?: you| u| it| apps| anyone)?(?: to)?|without|stop|"
                     r"avoid|quit|shouldn'?t|mustn'?t|must not|should not|not allowed to|no need to)\b(?: \w+){0,2}? "
                     rf"(?:{_LOOK}|{MAKE})(?:e?d|t?ing|ing)?\b[^,;.!?]{{0,40}}?\b{_THEM}"
                     rf"|\b(?:without|not|ignore|forget|leave) (?:about |out )?(?:(?:my|the|this|what i(?:'ve| have)?(?: just)?|(?:the|that) \w+ i(?:'ve| have)?(?: just)?) ){_THEM}"
                     rf"|\b(?:can|could|do|does|did|will|would|is|are|has|have|may)(?:n'?t)? (?!you\b|u\b|i\b|we\b)(?:\w+ ){{1,4}}?{_LOOK}(?:ing|s)?\b[^,;.!?]{{0,30}}?\b{_THEM}"
                     rf"|\b(?:do|did|are|have|were) (?:you|u) (?:\w+ ){{0,2}}?{_LOOK}(?:ing)?\b[^,;.!?]{{0,30}}?\b{_THEM}"
                     rf"|\b(?:who|which \w+|what) (?:can|could|has|have|is|else can) (?:\w+ )?{_LOOK}(?:ing)?\b[^,;.!?]{{0,30}}?\b{_THEM}"
                     rf"|\bis it (?:\w+ )?(?:possible|safe|ok|okay|bad|allowed|legal)\b[^,;.!?]{{0,40}}?\b{_THEM}", re.I)
LONG_EDGE = 1600


def screen_ask(q):
    """Does q ask to look at the screen?"""
    q = q.replace("\u2019", "'")
    return bool(SCREEN_ASK.search(q)) and not REFUSED.search(q)


def clip_ask(q):
    """Does q ask for what's on the clipboard?"""
    q = q.replace("\u2019", "'")
    if re.match(r"\W*with what i copied:", q, re.I):          # the chat's /copied
        return True
    that = CLIP_THAT.search(q)
    if not that or CLIP_NOT.search(q) or REFUSED.search(q):
        return False
    rest = q[:that.start()] + " " + q[that.end():]
    return bool(re.match(rf"what did i|(?:read|show|check|see|paste|type|explain|describe|use|edit|change|{MAKE})\b", that[0], re.I)
                or not re.search(r"\w", rest) or CLIP_WANT.search(rest) or CLIP_MAKE.search(rest))


OURS = {"Buddy", "buddy", "Live talk"}          # the app's own windows, by title: they're browser windows
SHELL = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow"}
EXES = {"visual studio code": "code", "file explorer": "explorer", "task manager": "taskmgr", "word": "winword",
        "google chrome": "chrome", "microsoft edge": "msedge", "powerpoint": "powerpnt", "clock": "time", "notepad": "notepad"}

if os.name == "nt":
    U, G, K, D = (ctypes.WinDLL(n, use_last_error=True) for n in ("user32", "gdi32", "kernel32", "dwmapi"))
    PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    for f, res, args in ((U.EnumWindows, wintypes.BOOL, [PROC, wintypes.LPARAM]),
                         (U.GetForegroundWindow, wintypes.HWND, []),
                         (U.GetAncestor, wintypes.HWND, [wintypes.HWND, wintypes.UINT]),
                         (U.GetWindowDC, wintypes.HDC, [wintypes.HWND]),
                         (U.ReleaseDC, ctypes.c_int, [wintypes.HWND, wintypes.HDC]),
                         (U.PrintWindow, wintypes.BOOL, [wintypes.HWND, wintypes.HDC, wintypes.UINT]),
                         (U.GetWindowLongW, wintypes.LONG, [wintypes.HWND, ctypes.c_int]),
                         (U.SetForegroundWindow, wintypes.BOOL, [wintypes.HWND]),
                         (U.ShowWindow, wintypes.BOOL, [wintypes.HWND, ctypes.c_int]),
                         (U.IsIconic, wintypes.BOOL, [wintypes.HWND]),
                         (U.IsWindowVisible, wintypes.BOOL, [wintypes.HWND]),
                         (U.GetWindowRect, wintypes.BOOL, [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]),
                         (U.GetWindowTextW, ctypes.c_int, [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]),
                         (U.GetClassNameW, ctypes.c_int, [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]),
                         (U.GetWindowThreadProcessId, wintypes.DWORD, [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]),
                         (U.SetThreadDpiAwarenessContext, ctypes.c_void_p, [ctypes.c_void_p]),
                         (U.VkKeyScanExW, ctypes.c_short, [wintypes.WCHAR, wintypes.HKL]),
                         (U.MapVirtualKeyExW, wintypes.UINT, [wintypes.UINT, wintypes.UINT, wintypes.HKL]),
                         (U.GetKeyboardLayout, wintypes.HKL, [wintypes.DWORD]),
                         (U.GetAsyncKeyState, ctypes.c_short, [ctypes.c_int]),
                         (U.GetKeyState, ctypes.c_short, [ctypes.c_int]),
                         (U.EnumClipboardFormats, wintypes.UINT, [wintypes.UINT]),
                         (U.GetClipboardSequenceNumber, wintypes.DWORD, []),
                         (U.GetGUIThreadInfo, wintypes.BOOL, [wintypes.DWORD, ctypes.c_void_p]),
                         (U.SendMessageTimeoutW, ctypes.c_ssize_t, [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, ctypes.c_void_p,
                                                                    wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]),
                         (K.GlobalSize, ctypes.c_size_t, [wintypes.HGLOBAL]),
                         (K.GlobalFree, wintypes.HGLOBAL, [wintypes.HGLOBAL]),
                         (U.OpenClipboard, wintypes.BOOL, [wintypes.HWND]),
                         (U.GetClipboardData, wintypes.HANDLE, [wintypes.UINT]),
                         (U.SetClipboardData, wintypes.HANDLE, [wintypes.UINT, wintypes.HANDLE]),
                         (U.RegisterClipboardFormatW, wintypes.UINT, [wintypes.LPCWSTR]),
                         (D.DwmGetWindowAttribute, ctypes.c_long, [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]),
                         (G.CreateCompatibleDC, wintypes.HDC, [wintypes.HDC]),
                         (G.CreateCompatibleBitmap, wintypes.HBITMAP, [wintypes.HDC, ctypes.c_int, ctypes.c_int]),
                         (G.SelectObject, wintypes.HGDIOBJ, [wintypes.HDC, wintypes.HGDIOBJ]),
                         (G.DeleteObject, wintypes.BOOL, [wintypes.HGDIOBJ]),
                         (G.DeleteDC, wintypes.BOOL, [wintypes.HDC]),
                         (G.GetDIBits, ctypes.c_int, [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                                                      ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]),
                         (K.OpenProcess, wintypes.HANDLE, [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]),
                         (K.CloseHandle, wintypes.BOOL, [wintypes.HANDLE]),
                         (K.QueryFullProcessImageNameW, wintypes.BOOL, [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                                        ctypes.POINTER(wintypes.DWORD)]),
                         (K.GlobalAlloc, wintypes.HGLOBAL, [wintypes.UINT, ctypes.c_size_t]),
                         (K.GlobalLock, ctypes.c_void_p, [wintypes.HGLOBAL]),
                         (K.GlobalUnlock, wintypes.BOOL, [wintypes.HGLOBAL])):
        f.restype, f.argtypes = res, args


# ------------------------------------------------------------------ windows

def _text(f, h):
    b = ctypes.create_unicode_buffer(300)
    f(h, b, 300)
    return b.value


def _pid(h):
    p = wintypes.DWORD()
    U.GetWindowThreadProcessId(h, ctypes.byref(p))
    return p.value


def _exe(pid):
    """"notepad" for C:\\...\\Notepad.exe."""
    h = K.OpenProcess(0x1000, False, pid)              # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        b, n = ctypes.create_unicode_buffer(600), wintypes.DWORD(600)
        return os.path.splitext(os.path.basename(b.value))[0].lower() if K.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n)) else ""
    finally:
        K.CloseHandle(h)


def windows():
    """Your windows, front to back: [(handle, title, process id)]."""
    out = []

    def one(h, _):
        if not U.IsWindowVisible(h) or U.GetWindowLongW(h, -20) & 0x80:       # WS_EX_TOOLWINDOW
            return True
        cloaked = wintypes.DWORD()
        D.DwmGetWindowAttribute(h, 14, ctypes.byref(cloaked), 4)              # hidden store apps, other desktops
        title = _text(U.GetWindowTextW, h)
        if title and not cloaked.value and _text(U.GetClassNameW, h) not in SHELL:
            out.append((h, title, _pid(h)))
        return True
    U.EnumWindows(PROC(one), 0)
    return out


def window_of(app, sure=False):
    """The front window of an app by its Start-menu name, or None. By its program; by its
    title too for apps in a host process (Calculator), unless `sure` (before typing)."""
    if mac.MAC:
        return None
    name = app.lower()
    exe = EXES.get(name, re.sub(r"[^a-z0-9+]", "", name))
    for h, title, pid in windows():
        if pid == os.getpid() or title in OURS:
            continue
        if re.sub(r"[^a-z0-9+]", "", _exe(pid)) == exe or (not sure and title.lower() == name):
            return h
    return None


def wait_window(app, seconds=12):
    """window_of, for an app that's still opening."""
    end = time.monotonic() + seconds
    while not (h := window_of(app)) and time.monotonic() < end:
        time.sleep(0.25)
    return h


def in_front(h):
    return U.GetAncestor(U.GetForegroundWindow() or 0, 3) == h or _pid(U.GetForegroundWindow() or 0) == _pid(h)


def front(h):
    """Brings a window to the front. Windows only lets the program with the last input do
    that, so an unassigned key is tapped first."""
    if U.IsIconic(h):
        U.ShowWindow(h, 9)                             # SW_RESTORE
    for _ in range(5):
        U.keybd_event(0xE8, 0, 0, 0)
        U.keybd_event(0xE8, 0, 2, 0)
        U.SetForegroundWindow(h)
        time.sleep(0.1)
        if in_front(h):
            return True
    return False


def capture():
    """(JPEG, title) of the window you're in: the front one that isn't the buddy's own.
    PrintWindow, so nothing lying over it (the pet, our window) is in the picture."""
    if mac.MAC:
        return mac.capture()
    from PIL import Image
    old = U.SetThreadDpiAwarenessContext(-4)           # real pixels on a scaled screen
    try:
        for h, title, pid in windows():
            r = wintypes.RECT()
            U.GetWindowRect(h, ctypes.byref(r))
            w, t = r.right - r.left, r.bottom - r.top
            if pid == os.getpid() or title in OURS or U.IsIconic(h) or w < 120 or t < 80:
                continue
            dc = U.GetWindowDC(h)
            mem, bmp = G.CreateCompatibleDC(dc), G.CreateCompatibleBitmap(dc, w, t)
            try:
                was = G.SelectObject(mem, bmp)
                ok = U.PrintWindow(h, mem, 2)          # PW_RENDERFULLCONTENT: browsers draw black without it
                G.SelectObject(mem, was)
                head = (ctypes.c_uint32 * 10)(40, w, ctypes.c_uint32(-t).value, 1 | 32 << 16, 0, 0, 0, 0, 0, 0)
                buf = ctypes.create_string_buffer(w * t * 4)
                got = G.GetDIBits(mem, bmp, 0, t, buf, head, 0)
            finally:
                G.DeleteObject(bmp)
                G.DeleteDC(mem)
                U.ReleaseDC(h, dc)
            if not ok or not got:
                continue
            im = Image.frombuffer("RGB", (w, t), buf, "raw", "BGRX", 0, 1)
            im.thumbnail((LONG_EDGE, LONG_EDGE))
            b = io.BytesIO()
            im.save(b, "JPEG", quality=88)
            return b.getvalue(), title
    finally:
        U.SetThreadDpiAwarenessContext(old)
    return None, ""


# ------------------------------------------------------------------ the clipboard

def _open_clip():
    for _ in range(10):                                # another program may have it for a moment
        if U.OpenClipboard(None):
            return True
        time.sleep(0.03)
    return False


def clip_read():
    """("text", str), ("image", JPEG), ("secret", None) for what's marked as private, as most
    password managers do (not every program does), or ("", None)."""
    if mac.MAC:
        return mac.clip_read()
    if not _open_clip():
        return "", None
    try:
        for mark in ("ExcludeClipboardContentFromMonitorProcessing", "Clipboard Viewer Ignore"):
            if U.IsClipboardFormatAvailable(U.RegisterClipboardFormatW(mark)):
                return "secret", None
        if U.IsClipboardFormatAvailable(13):           # CF_UNICODETEXT
            h = U.GetClipboardData(13)
            p = K.GlobalLock(h) if h else None
            if p:
                try:
                    return "text", ctypes.wstring_at(p).replace("\r\n", "\n")
                finally:
                    K.GlobalUnlock(h)
    finally:
        U.CloseClipboard()
    from PIL import Image, ImageGrab
    im = ImageGrab.grabclipboard()
    if isinstance(im, Image.Image):
        im = im.convert("RGB")
        im.thumbnail((LONG_EDGE, LONG_EDGE))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=88)
        return "image", b.getvalue()
    return "", None


def clip_save():
    """Everything on the clipboard as [(format, bytes)], to put back; None when it can't be
    (a password manager's, something huge, a drawing only its program can hold)."""
    if not _open_clip():
        return None
    out, total, f, seen = [], 0, 0, 0
    marks = [U.RegisterClipboardFormatW(m) for m in ("ExcludeClipboardContentFromMonitorProcessing", "Clipboard Viewer Ignore")]
    ole = [U.RegisterClipboardFormatW(m) for m in ("DataObject", "Ole Private Data")]
    try:
        if any(U.IsClipboardFormatAvailable(m) for m in marks):
            return None
        while f := U.EnumClipboardFormats(f):
            # not memory: pictures as handles (Windows makes them again from CF_DIB), metafiles, palettes
            if f in (2, 3, 9, 14) or f in ole or 0x80 <= f <= 0x8E or 0x200 <= f <= 0x3FF:
                continue
            seen += 1
            h = U.GetClipboardData(f)
            n = K.GlobalSize(h) if h else 0
            total += n
            if total > 64_000_000:
                return None
            p = K.GlobalLock(h) if n else None
            if p:
                try:
                    out.append((f, ctypes.string_at(p, n)))
                finally:
                    K.GlobalUnlock(h)
        return out if out or not U.CountClipboardFormats() else None
    finally:
        U.CloseClipboard()


def clip_put(items, quiet=("CanIncludeInClipboardHistory", "CanUploadToCloudClipboard")):
    """Fills the clipboard from clip_save's list, kept out of the clipboard history (Win+V)."""
    if not _open_clip():
        return False
    try:
        U.EmptyClipboard()
        for f, data in [*items, *((U.RegisterClipboardFormatW(q), b"\0\0\0\0") for q in quiet if items)]:
            h = K.GlobalAlloc(2, len(data))
            ctypes.memmove(K.GlobalLock(h), data, len(data))
            K.GlobalUnlock(h)
            if not U.SetClipboardData(f, h):
                K.GlobalFree(h)
        return True
    finally:
        U.CloseClipboard()


def clip_write(text):
    if mac.MAC:
        return mac.clip_write(text)
    data = text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-16-le") + b"\0\0"
    h = K.GlobalAlloc(2, len(data))                    # GMEM_MOVEABLE: the clipboard's from then on
    ctypes.memmove(K.GlobalLock(h), data, len(data))
    K.GlobalUnlock(h)
    if not _open_clip():
        return False
    try:
        U.EmptyClipboard()
        return bool(U.SetClipboardData(13, h))
    finally:
        U.CloseClipboard()


# ------------------------------------------------------------------ typing

class _KEY(ctypes.Structure):
    _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("extra", ctypes.c_size_t)]


class _MOUSE(ctypes.Structure):                        # never sent: it sets the union's size
    _fields_ = [("a", wintypes.LONG * 2), ("b", wintypes.DWORD * 3), ("extra", ctypes.c_size_t)]


class _BOTH(ctypes.Union):
    _fields_ = [("key", _KEY), ("mouse", _MOUSE)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _BOTH)]


def _send(keys):
    """keys: (virtual key, character, up)."""
    a = (_INPUT * len(keys))()
    for i, (vk, ch, up) in enumerate(keys):
        a[i].type = 1
        a[i].u.key = _KEY(vk, ch or U.MapVirtualKeyW(vk, 0), (2 if up else 0) | (4 if ch else 0), 0, 0)
    return U.SendInput(len(keys), a, ctypes.sizeof(_INPUT)) == len(keys)


def combo(*vks):
    return _send([(v, 0, False) for v in vks] + [(v, 0, True) for v in reversed(vks)])


def key_for(c, layout, caps=False):
    """(virtual key, shift) that types c on this keyboard layout, or None: not on it, on
    AltGr (Ctrl+Alt is a shortcut to some apps), or a dead key that waits for the next letter."""
    k = U.VkKeyScanExW(c, layout)
    vk, mods = k & 0xFF, k >> 8 & 0xFF
    if k == -1 or mods > 1 or U.MapVirtualKeyExW(vk, 2, layout) & 0x80000000:
        return None
    if caps:                                           # Caps Lock swaps letters; what it does to the rest varies
        if not (c.isalpha() and c.isascii()):
            return None if c != " " else (vk, False)
        return vk, not mods
    return vk, bool(mods)


def keystrokes(text, layout=0, caps=False):
    """Real keys where the layout has them. As "unicode" events in bursts of 8, Notepad typed
    "ally jar" as "rrrrrrrr" (2026-12-21): those all share one virtual key, and it read the
    last letter for each. A line break is Shift+Enter: a plain Enter sends in a chat app."""
    out = []
    for c in text:
        key = (0x0D, True) if c == "\n" else key_for(c, layout, caps) if ord(c) < 0x10000 else None
        if key:
            vk, shift = key
            out.append([(0x10, 0, False)] * shift + [(vk, 0, False), (vk, 0, True)] + [(0x10, 0, True)] * shift)
        else:
            u = c.encode("utf-16-le")
            units = [int.from_bytes(u[i:i + 2], "little") for i in range(0, len(u), 2)]
            out.append([(0, x, up) for x in units for up in (False, True)])
    return out


def esc():
    """Esc pressed now or since last asked."""
    return not mac.MAC and bool(U.GetAsyncKeyState(0x1B) & 0x8001)


def _held():
    """Ctrl, Alt or Windows is down: a letter now would be a shortcut."""
    return any(U.GetAsyncKeyState(k) & 0x8000 for k in (0x11, 0x12, 0x5B, 0x5C))


class _GUI(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("flags", wintypes.DWORD), *((n, wintypes.HWND) for n in
                ("active", "focus", "capture", "menu", "move", "caret")), ("rect", wintypes.RECT)]


def control_text(c):
    """What's in a text box, or None if it won't say."""
    b, r = ctypes.create_unicode_buffer(200_000), ctypes.c_size_t()
    ok = U.SendMessageTimeoutW(c, 0x0D, 200_000, ctypes.cast(b, ctypes.c_void_p), 2, 500, ctypes.byref(r))   # WM_GETTEXT
    return b.value if ok else None


def field(h):
    """The text in the box you'd be typing into in window h; None when it can't be read
    (Obsidian and other web-made apps)."""
    g = _GUI(size=ctypes.sizeof(_GUI))
    if not U.GetGUIThreadInfo(U.GetWindowThreadProcessId(h, None), ctypes.byref(g)) or not g.focus:
        return None
    return control_text(g.focus) if "edit" in _text(U.GetClassNameW, g.focus).lower() else None


def _letters(t):
    return re.sub(r"[\W_]+", "", t)


def put_text(h, text):
    """Puts text into window h in one piece: pasted, and your clipboard back as it was. Typed
    letter by letter, Notepad mixed them up ("cbasially jabrvis ut dumber", 2026-12-21).
    Only when the clipboard can't be kept are keys pressed. (letters in, what went wrong)."""
    old = clip_save()
    if old is None or len(text) > 100_000:
        return type_text(h, text)
    end = time.monotonic() + 3
    while _held() and time.monotonic() < end:
        time.sleep(0.02)
    if _held():
        return 0, "Ctrl, Alt or the Windows key was held down"
    data = text.replace("\n", "\r\n").encode("utf-16-le") + b"\0\0"
    if not clip_put([(13, data)]):
        return 0, "the clipboard was busy"
    mine = U.GetClipboardSequenceNumber()
    try:
        if not in_front(h):
            return 0, "another window came to the front"
        before = field(h)
        if not combo(0x11, 0x56):                      # Ctrl+V
            return 0, "Windows refused the keys (an app running as administrator?)"
        if before is None:
            time.sleep(1.5)                            # can't be read back: time for a slow app to take it
            return len(text), ""
        want, end = _letters(before) + _letters(text), time.monotonic() + 4
        while time.monotonic() < end:
            got = field(h)
            if got is not None and len(_letters(got)) >= len(want) and got != before:
                return len(text), ""
            time.sleep(0.05)
        return 0, "the text didn't arrive in it"
    finally:
        if U.GetClipboardSequenceNumber() == mine:     # unless you copied something meanwhile
            clip_put(old)


def type_text(h, text):
    """Types into window h a letter at a time, checking that it's still the one in front:
    click elsewhere or press Esc and it stops. (letters typed, why it stopped)."""
    keys = keystrokes(text, U.GetKeyboardLayout(U.GetWindowThreadProcessId(h, None)), bool(U.GetKeyState(0x14) & 1))
    U.GetAsyncKeyState(0x1B)                           # forget an Esc from before
    for i, k in enumerate(keys):
        end = time.monotonic() + 3
        while _held() and time.monotonic() < end:
            time.sleep(0.02)
        if _held():
            return i, "Ctrl, Alt or the Windows key was held down"
        if U.GetAsyncKeyState(0x1B) & 0x8001:
            return i, "you pressed Esc"
        if not in_front(h):
            return i, "another window came to the front"
        odd = k[0][1] != 0                             # not on the keyboard: alone, with time to be read
        if odd:
            time.sleep(0.03)
        if not _send(k):
            return i, "Windows refused the keys (an app running as administrator?)"
        time.sleep(0.03 if odd else 0.005)
    return len(keys), ""
