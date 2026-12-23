"""Buddy on your screen: live talk's glass orb, small, floating in a
corner of the screen with the buddy's eyes glowing through it. It's the buddy for people
without the ESP32, and the face the brain has while the hardware is off.

It hears what the ESP32's face hears: everything the brain sends over the live line
("talk N", "talk end", "feel NAME", "mode NAME", buddy_brain.Line.watch), and every
answer or thing said unasked (buddy_brain.SAID), which pops up in a glass bubble. A click
(or Ctrl+Alt+B anywhere) opens a mini chat, the app's own conversation (appchat.py); two
buttons under it on hover open that and take a voice message; a drag moves it; a right
click has the rest; rubbing the mouse back and forth over it is a pat. Left alone, it
does the ESP32's little scenes (Scenes: buddy/life.h).

The eyes are live talk's port of the firmware's (live.html `face()`, from eyes.h): the
same shapes, carve-outs, blinks (now and then twice), glances and talking mouth. The orb
is live talk's shader done in numpy at 30 fps: a glowing field seen through a lens, a
soap-film rim, two highlights. Every window is a layered one with per-pixel alpha
(UpdateLayeredWindow): soft glow, a see-through glass edge and smooth outlines on any
wallpaper, which one see-through key colour couldn't do (it looked plain, 2026-12-21).
Tk only runs the loop and hands over the mouse and keyboard; it paints nothing. The face
and the bubble never take the keyboard (WS_EX_NOACTIVATE); only the typing bar does,
because you asked for it."""

import ctypes
import logging
import math
import os
import queue
import random
import sys
import threading
import time
from ctypes import wintypes

log = logging.getLogger("brain")         # the brain's own: under another name its errors went nowhere

SS = 3                                   # glass shapes drawn 3x and box-reduced: smooth, no ringing
W, H = 120, 142                          # the face window (logical px): the orb and its glow, the chip under it
R = 35                                   # the orb's radius
EYE = 50                                 # OLED pixels per radius: live talk's 62 left the eyes too small this size
CY = 58                                  # its centre, from the top
HOTKEY = "Ctrl+Alt+B"
TEXT = (240, 238, 246, 255)
SOFT = (240, 238, 246, 165)

# Each mode's colour and its look while it talks: buddy/laptop.h MODE_LOOK.
LOOKS = {
    "normal": ((0.6, 0.35, 1.0), "normal"),
    "sprocket": ((1.0, 0.45, 0.05), "happy"),
    "winston": ((0.05, 0.5, 1.0), "normal"),
    "coach": ((1.0, 0.05, 0.0), "focus"),
    "commentator": ((1.0, 0.75, 0.0), "surprised"),
    "zen": ((0.15, 1.0, 0.35), "sleepy"),
    "noir": ((1.0, 0.55, 0.2), "drowsy"),
    "genius": ((1.0, 0.05, 0.6), "curious"),
    "unhinged": ((0.6, 1.0, 0.0), "wink"),
}
# An answer's feeling (buddy_brain FEEL_TONE's names) as an expression, like the firmware's talkExpr.
# Only the strong ones: the rest keep the mode's own look (Zen's closed eyes).
FEEL_LOOK = {"happy": "happy", "excited": "surprised", "shout": "focus"}

# live.html SHAPE: eye width, height and offset in OLED pixels; CARVE: the cut-outs.
SHAPE = {"normal": (24, 22, 0, 0), "focus": (26, 11, 0, 2), "happy": (26, 20, 0, -1), "sleepy": (24, 4, 0, 6),
         "sad": (22, 18, 0, 2), "surprised": (28, 26, 0, 0), "squint": (26, 8, 0, 1), "wink": (25, 21, 0, 0),
         "curious": (24, 22, 0, -1), "drowsy": (24, 10, 0, 4), "love": (24, 22, 0, 0), "dizzy": (24, 22, 0, 0)}
# love, dizzy and wink's closed eye replace the eye (eyes.h drawHeart, drawSpiral, drawClosedHappy)
CARVE = {"happy": 1, "focus": 2, "sad": 3, "love": 4, "dizzy": 5, "drowsy": 6, "wink": 7}

MOD_ALT, MOD_CONTROL, MOD_NOREPEAT, WM_HOTKEY = 0x1, 0x2, 0x4000, 0x312
GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW, WS_EX_TOPMOST = 0x80000, 0x08000000, 0x80, 0x40000, 0x8
SW_HIDE, SW_SHOWNOACTIVATE = 0, 4
HWND_TOPMOST, SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = -1, 0x1, 0x2, 0x10


# ------------------------------------------------------------------ Windows

class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


def win32():
    """user32 and gdi32 with argument types: untyped, a 64-bit handle or HWND_TOPMOST (-1)
    goes in as a 32-bit int (SetWindowPos failed with 1400, "invalid window handle")."""
    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    H_, P = wintypes.HANDLE, ctypes.c_void_p
    u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    u.UpdateLayeredWindow.argtypes = [wintypes.HWND, H_, ctypes.POINTER(wintypes.POINT), ctypes.POINTER(wintypes.SIZE),
                                      H_, ctypes.POINTER(wintypes.POINT), wintypes.DWORD,
                                      ctypes.POINTER(BLENDFUNCTION), wintypes.DWORD]
    g.CreateCompatibleDC.restype = H_
    g.CreateCompatibleDC.argtypes = [H_]
    g.CreateDIBSection.restype = H_
    g.CreateDIBSection.argtypes = [H_, P, wintypes.UINT, ctypes.POINTER(P), H_, wintypes.DWORD]
    g.SelectObject.restype = H_
    g.SelectObject.argtypes = [H_, H_]
    g.DeleteObject.argtypes = [H_]
    return u, g


def monitor(point=None, hwnd=None):
    """(monitor rect, work area) of the screen a point or window is on."""
    u = ctypes.windll.user32
    if hwnd:
        u.MonitorFromWindow.restype = wintypes.HANDLE
        u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        h = u.MonitorFromWindow(hwnd, 2)
    else:
        u.MonitorFromPoint.restype = wintypes.HANDLE
        u.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        h = u.MonitorFromPoint(wintypes.POINT(*point), 2)        # MONITOR_DEFAULTTONEAREST
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(mi)
    u.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]
    u.GetMonitorInfoW(h, ctypes.byref(mi))
    r, w = mi.rcMonitor, mi.rcWork
    return (r.left, r.top, r.right, r.bottom), (w.left, w.top, w.right, w.bottom)


def window_text(h, cls=False):
    u = ctypes.windll.user32
    buf = ctypes.create_unicode_buffer(256)
    (u.GetClassNameW if cls else u.GetWindowTextW)(h, buf, 256)
    return buf.value


def fullscreen_app(ours):
    """True when the window in front fills its screen (a video, a game, slides): the pet
    gets out of the way then. The desktop itself counts as nothing."""
    u = ctypes.windll.user32
    h = u.GetForegroundWindow()
    if not h or h in ours or window_text(h, True) in ("Progman", "WorkerW", "Shell_TrayWnd"):
        return False
    r = wintypes.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    m, _ = monitor(hwnd=h)
    return r.left <= m[0] and r.top <= m[1] and r.right >= m[2] and r.bottom >= m[3]


def app_view(title="Buddy", inner=(0, 0), dpr=1.0):
    """Where the app window's page is on the screen, in real pixels: (left, top, width, height),
    else None. The browser can't say (its own numbers are scaled, differently on each monitor)."""
    u = ctypes.WinDLL("user32")                       # our own copy: win32()'s argument types stay as they are
    u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    u.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    before = u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    try:
        proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        u.EnumWindows.argtypes, u.EnumChildWindows.argtypes = [proc, wintypes.LPARAM], [wintypes.HWND, proc, wintypes.LPARAM]
        u.IsWindowVisible.argtypes = u.IsIconic.argtypes = [wintypes.HWND]
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        tops, views = [], []

        def top(h, _):
            if window_text(h, True) == "Chrome_WidgetWin_1" and u.IsWindowVisible(h) and not u.IsIconic(h):
                t = window_text(h)
                if t == title or t.startswith(title + " - "):
                    tops.append(h)
            return True

        def child(h, _):
            if window_text(h, True) == "Chrome_RenderWidgetHostHWND" and u.IsWindowVisible(h):
                r = wintypes.RECT()
                u.GetWindowRect(h, ctypes.byref(r))
                views.append((r.left, r.top, r.right - r.left, r.bottom - r.top))
            return True
        u.EnumWindows(proc(top), 0)                   # front to back
        if not tops:
            return None
        u.EnumChildWindows(tops[0], proc(child), 0)
        want = (inner[0] * dpr, inner[1] * dpr)
        near = [v for v in views if abs(v[0 + 2] - want[0]) < 6 and abs(v[3] - want[1]) < 6]
        if near:
            return near[0]
        r = wintypes.RECT()                           # no such child: the page is at the bottom of the window's frame
        d = ctypes.WinDLL("dwmapi")
        if d.DwmGetWindowAttribute(wintypes.HWND(tops[0]), 9, ctypes.byref(r), ctypes.sizeof(r)) or abs(r.right - r.left - want[0]) > 24:
            return None
        w, h = round(want[0]), round(want[1])
        return r.left + (r.right - r.left - w) // 2, r.bottom - h - (r.right - r.left - w) // 2, w, h
    finally:
        u.SetThreadDpiAwarenessContext(ctypes.c_void_p(before))


def orb_noise():
    """The two noise pictures inside the orb as one PNG (red and green), for the welcome's orb (meet.js):
    with the same ones it looks the same."""
    import io
    import numpy as np
    from PIL import Image
    o = Orb(0.2)
    a = np.stack([o.n1, o.n2, np.zeros_like(o.n1)], -1)
    b = io.BytesIO()
    Image.fromarray((a * 255 + 0.5).astype(np.uint8)).save(b, "PNG")
    return b.getvalue()


def fine_clock(on):
    """Windows' clock ticks 64 times a second: too coarse to fly by."""
    m = ctypes.WinDLL("winmm")
    m.timeBeginPeriod(1) if on else m.timeEndPeriod(1)


def app_in_front():
    fg = ctypes.windll.user32.GetForegroundWindow()
    return bool(fg and window_text(fg) == "Buddy" and window_text(fg, True) == "Chrome_WidgetWin_1")


def cursor():
    pt = wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


class Layer:
    """A Tk toplevel turned into a layered window that shows an RGBA picture as it is:
    per-pixel alpha, clicks fall through where it's see-through."""

    def __init__(self, win, u, g, activate=False):
        self.win, self.u, self.g = win, u, g
        win.update_idletasks()
        self.hwnd = int(win.wm_frame(), 16)
        ex = u.GetWindowLongPtrW(self.hwnd, GWL_EXSTYLE)
        ex = (ex | WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_TOPMOST) & ~WS_EX_APPWINDOW
        if not activate:
            ex |= WS_EX_NOACTIVATE
        # Set twice, off then on: set once, the typing bar's window refused every picture
        # (UpdateLayeredWindow: 87, invalid parameter) though the other two took theirs.
        u.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, ex & ~WS_EX_LAYERED)
        u.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, ex)
        self.size = None
        self.at = (0, 0)
        self.dc = g.CreateCompatibleDC(None)
        self.bmp = self.old = None
        self.bits = ctypes.c_void_p()

    def show(self, rgba, x, y):
        """rgba: a numpy array (h, w, 4), straight (not premultiplied) alpha, uint8."""
        import numpy as np
        h, w = rgba.shape[:2]
        if self.size != (w, h):
            if self.bmp:
                self.g.SelectObject(self.dc, self.old)
                self.g.DeleteObject(self.bmp)
            bi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
            self.bmp = self.g.CreateDIBSection(self.dc, ctypes.byref(bi), 0, ctypes.byref(self.bits), None, 0)
            self.old = self.g.SelectObject(self.dc, self.bmp)
            self.size = (w, h)
        a = rgba[..., 3:4].astype(np.uint16)
        bgra = np.empty((h, w, 4), np.uint8)
        bgra[..., :3] = (rgba[..., 2::-1].astype(np.uint16) * a // 255).astype(np.uint8)    # premultiplied, BGR
        bgra[..., 3] = rgba[..., 3]
        ctypes.memmove(self.bits, bgra.ctypes.data, bgra.nbytes)
        blend = BLENDFUNCTION(0, 0, 255, 1)              # AC_SRC_OVER, AC_SRC_ALPHA
        for _ in range(2):
            if self.u.UpdateLayeredWindow(self.hwnd, None, ctypes.byref(wintypes.POINT(int(x), int(y))),
                                          ctypes.byref(wintypes.SIZE(w, h)), self.dc, ctypes.byref(wintypes.POINT(0, 0)),
                                          0, ctypes.byref(blend), 2):          # ULW_ALPHA
                break
            # Refused (87): Tk had reset the style of the typing bar's window (it takes the
            # keyboard, the other two don't); setting it off and on again makes it take it.
            ex = self.u.GetWindowLongPtrW(self.hwnd, GWL_EXSTYLE)
            self.u.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, ex & ~WS_EX_LAYERED)
            self.u.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, ex | WS_EX_LAYERED)
        self.at = (int(x), int(y))

    def rect(self):
        w, h = self.size or (0, 0)
        return self.at[0], self.at[1], self.at[0] + w, self.at[1] + h

    def visible(self, on):
        self.u.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE if on else SW_HIDE)

    def on_top(self):
        self.u.SetWindowPos(self.hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)


# ------------------------------------------------------------------ the eyes: live.html face(), in Python

class Face:
    def __init__(self):
        self.w, self.h, self.dx, self.dy, self.sx, self.sy = 24.0, 22.0, 0.0, 0.0, 1.0, 1.0
        self.look = (0.0, 0.0)
        self.next_look = self.next_blink = time.monotonic() + 1.5
        self.blink_at, self.dbl, self.talk = -1.0, False, 0.0

    def step(self, now, dt, ex, aim, level):
        """aim: where to look (OLED pixels, + is right and down), or None to glance about."""
        t = SHAPE.get(ex, SHAPE["normal"])
        k = 1 - 0.7 ** (dt * 30)                 # the firmware eases 0.3 a frame at 30 fps
        if aim is None and now > self.next_look:
            self.next_look = now + 1.2 + random.random() * 3
            self.look = (0.0, 0.0) if random.random() < 0.45 else (random.uniform(-7, 7), random.uniform(-3, 3))
        lx, ly = aim if aim is not None else self.look
        self.w += (t[0] - self.w) * k
        self.h += (t[1] - self.h) * k
        self.dx += (t[2] + lx - self.dx) * k
        self.dy += (t[3] + ly - self.dy) * k
        self.talk += (min(1.0, level * 1.4) - self.talk) * 0.5
        self.sx += (1 - 0.05 * self.talk - self.sx) * 0.4
        self.sy += (1 + 0.22 * self.talk - self.sy) * 0.4
        b = 0.0
        if ex not in ("sleepy", "love", "dizzy"):
            if self.blink_at < 0 and now > self.next_blink:
                self.blink_at, self.dbl = now, random.random() < 0.2
            if self.blink_at >= 0:
                p = (now - self.blink_at) / 0.16
                if p >= 1:
                    if self.dbl:
                        self.dbl, self.blink_at = False, now + 0.09
                    else:
                        self.blink_at, self.next_blink = -1.0, now + 2.2 + random.random() * 3.8
                elif p > 0:
                    b = math.sin(math.pi * p)
        w, h = self.w * self.sx, max(1.5, self.h * self.sy * (1 - b))
        y = self.dy - 2 * self.talk
        hl = hr = h
        yr, wr = y, w
        if ex == "curious":
            hl, hr, yr = h * 1.08, h * 0.62, y + 2
        mouth = (self.dx, y + 6, 8 + 4 * self.talk, 1 + 5 * self.talk) if self.talk > 0.03 else None
        return (-22 + self.dx, y, w, hl), (22 + self.dx, yr, wr, hr), CARVE.get(ex, 0), mouth


# ------------------------------------------------------------------ the orb: live.html's shader, in numpy

class Orb:
    """Renders the orb into an RGBA array for the face window, in physical pixels."""

    def __init__(self, scale):
        import numpy as np
        self.np = np
        self.s = scale
        self.w, self.h = round(W * scale), round(H * scale)
        self.r = R * scale
        rng = np.random.default_rng(7)
        self.n1, self.n2 = self.fbm_tex(rng), self.fbm_tex(rng)
        ys, xs = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        self.xs, self.ys = xs + 0.5, ys + 0.5

    def fbm_tex(self, rng, n=128):
        """Tileable value-noise fbm, 4 octaves, 0..1."""
        np = self.np
        out = np.zeros((n, n), np.float32)
        a, total = 0.5, 0.0
        for o in range(4):
            cells = 4 * 2 ** o
            g = rng.random((cells, cells)).astype(np.float32)
            t = np.arange(n, dtype=np.float32) * cells / n
            i = t.astype(int)
            f = t - i
            f = f * f * (3 - 2 * f)
            i1 = (i + 1) % cells
            row = g[i][:, i] * (1 - f)[None, :] + g[i][:, i1] * f[None, :]
            row1 = g[i1][:, i] * (1 - f)[None, :] + g[i1][:, i1] * f[None, :]
            out += a * (row * (1 - f)[:, None] + row1 * f[:, None])
            total += a
            a *= 0.5
        out /= total
        return (out - out.min()) / (out.max() - out.min())

    def sample(self, tex, u, v):
        """Bilinear, wrapping; u, v in texels."""
        np = self.np
        n = tex.shape[0]
        x0, y0 = np.floor(u), np.floor(v)
        fx, fy = u - x0, v - y0
        x0 = x0.astype(int) % n
        y0 = y0.astype(int) % n
        x1, y1 = (x0 + 1) % n, (y0 + 1) % n
        a = tex[y0, x0] * (1 - fx) + tex[y0, x1] * fx
        b = tex[y1, x0] * (1 - fx) + tex[y1, x1] * fx
        return a * (1 - fy) + b * fy

    def field(self, u, v, t, hue):
        np = self.np
        # coarser than live talk's: at 70 px across, its detail read as blotches
        f1 = self.sample(self.n1, (u * 1.1 + t * 0.03) * 18, (v * 1.1 - t * 0.02) * 18)
        f2 = self.sample(self.n2, (u * 1.6 - t * 0.022) * 18 + 9, (v * 1.6 - t * 0.031) * 18 + 4)
        blue, violet = np.array([0.22, 0.46, 0.86], np.float32), np.array([0.50, 0.33, 0.92], np.float32)
        tint = blue * (1 - f2[..., None]) + violet * f2[..., None]
        tint = tint * 0.55 + hue * 0.45
        return 0.012 + tint * (f1 ** 2.1 * 0.85)[..., None] + hue * 0.1

    def render(self, t, hue, eyes, energy, think, bob, glow_boost=0.0):
        """hue: the mode's colour, 0-1 RGB; eyes: Face.step's result; energy: the voice."""
        np = self.np
        hue = np.array(hue, np.float32)
        self.t = t
        cx, cy = self.w / 2, (CY + bob) * self.s
        px, py = (self.xs - cx) / self.r, (self.ys - cy) / self.r
        d = np.sqrt(px * px + py * py)
        inside = np.clip((1 - d) * self.r + 0.5, 0, 1)
        rgba = np.zeros((self.h, self.w, 4), np.float32)

        # Outside: the glow, and a soft shadow under it.
        out = np.maximum(d - 1, 0) * self.r
        glow = np.exp(-out * 0.16) * (0.22 + 0.35 * energy + 0.12 * think + glow_boost) * (d >= 0.98)
        sd = np.sqrt(px * px + ((self.ys - (cy + self.r * 0.95 - bob * self.s * 0.6)) / (self.r * 0.33)) ** 2)
        shadow = np.clip(0.28 * np.exp(-np.maximum(sd - 0.55, 0) * 3.2), 0, 0.28) * (1 - inside)
        a_out = np.clip(glow + shadow, 0, 0.85)
        rgb_out = hue * (glow / np.maximum(a_out, 1e-4))[..., None]
        rgba[..., :3] = rgb_out
        rgba[..., 3] = a_out

        m = d < 1.02
        q = np.minimum(d[m], 0.999)
        h = np.sqrt(1 - q * q)
        nx, ny = px[m], py[m]
        k = 0.23 * (1 - h) + 0.04
        refr = np.stack([self.field(nx - nx * (k + 0.018) * 1.6, ny - ny * (k + 0.018) * 1.6, t, hue)[:, 0],
                         self.field(nx - nx * k * 1.6, ny - ny * k * 1.6, t, hue)[:, 1],
                         self.field(nx - nx * (k - 0.018) * 1.6, ny - ny * (k - 0.018) * 1.6, t, hue)[:, 2]], -1) * 1.7
        sw = self.sample(self.n2, (nx * 2.4 + t * 0.22 * (1 + 2.5 * think)) * 14, (ny * 2.4 - t * 0.17) * 14)
        inner = hue * ((sw ** 2.2) * (0.22 + 0.7 * energy + 0.3 * think))[..., None]
        fr = (1 - h) ** 2.4
        ang = np.arctan2(-ny, nx)
        film = 0.5 + 0.5 * np.cos(6.2831 * (fr * 1.2 + ang * 0.159 + t * 0.05)[..., None] + np.array([0, 2.07, 4.15]))
        rim = (hue * 0.45 + film * 0.55) * (fr * 0.95)[..., None]

        # the face: OLED pixels, 1/62 of the radius each, glowing through the glass
        Px, Py = nx * EYE, -ny * EYE
        pxw = EYE / self.r
        L, Rr, carve, mouth = eyes
        de = np.minimum(self.eye(Px, Py, L, 1, carve), self.eye(Px, Py, Rr, -1, carve))
        if mouth:
            mx, my, mw, mh = mouth
            de = np.minimum(de, self.box(Px - mx, Py + my, mw / 2, mh / 2, min(mw, mh) / 2))
        lit = np.clip(0.5 - de / (2 * pxw), 0, 1)
        eye_col = np.array([0.95, 0.97, 1.0], np.float32) * 0.78 + hue * 0.22
        face = eye_col * (lit * 1.05)[..., None] + hue * (np.exp(-np.maximum(de, 0) * 0.3) * 0.42)[..., None]

        spec = 0.0
        # a broad soft highlight, not live talk's pin-point one: small, that read as a dot
        for (lx, ly, lz), p, s in (((-0.45, 0.62, 0.64), 22, 0.55), ((0.5, -0.45, 0.7), 16, 0.16)):
            n_ = math.sqrt(lx * lx + ly * ly + lz * lz)
            lx, ly, lz = lx / n_, ly / n_, lz / n_
            dot = lx * nx + ly * -ny + lz * h
            spec = spec + np.maximum(-lz + 2 * dot * h, 0) ** p * s
        g = refr * 0.5 + inner * (1 - lit)[..., None] + face + rim + spec[..., None]
        g = np.clip(g, 0, 1) ** 0.92
        a_in = (0.86 + 0.14 * fr)[..., None]                       # glass: the desktop shows through a little
        ins = inside[m][..., None]
        a_o = a_out[m][..., None]
        a = ins * a_in + (1 - ins) * a_o
        rgba[m, :3] = (g * ins * a_in + rgb_out[m] * (1 - ins) * a_o) / np.maximum(a, 1e-4)
        rgba[m, 3] = a[..., 0]
        return (np.clip(rgba, 0, 1) * 255).astype(np.uint8)

    def box(self, x, y, bx, by, r):
        np = self.np
        dx, dy = np.abs(x) - bx + r, np.abs(y) - by + r
        return np.sqrt(np.maximum(dx, 0) ** 2 + np.maximum(dy, 0) ** 2) + np.minimum(np.maximum(dx, dy), 0) - r

    def eye(self, Px, Py, e, left, carve):
        np = self.np
        cx, cy, w, h = e[0], -e[1], e[2], e[3]
        top = cy + h * 0.5
        if carve == 4:                                    # love: a beating heart
            r = w / 4 * (1 + 0.08 * math.sin(self.t * 12))
            y0 = cy + r / 2 + 1
            d = np.minimum(np.hypot(Px - cx + r, Py - y0), np.hypot(Px - cx - r, Py - y0)) - r
            low, dx = y0 - 2.5 * r - 2, np.abs(Px - cx)       # the point
            rise = y0 - 1 - low
            side = (dx * rise - (Py - low) * 2 * r) / math.hypot(rise, 2 * r)
            return np.minimum(d, np.maximum(side, Py - (y0 - 1)))
        if carve == 5:                                    # dizzy: a turning spiral, 2.6 turns
            big, dx, dy = w / 2 - 1, Px - cx, (Py - cy) / 0.85
            rho, pitch = np.hypot(dx, dy), (w / 2 - 1) / 2.6
            turn = left * (np.arctan2(dy, dx) / (2 * math.pi)) - self.t * 1.6
            arm = np.abs((rho - turn * pitch) % pitch - pitch / 2)
            return np.maximum(pitch / 2 - arm - 0.9, rho - big)
        if carve == 7 and left < 0:                       # wink: a smiling closed lid, ^
            hw = w / 2 - 1
            dx, dy = np.abs(Px - cx), Py - (cy + 1)
            k = np.clip((dx * hw - dy * 6) / (hw * hw + 36), 0, 1)
            return np.hypot(dx - k * hw, dy + k * 6) - 1.5
        d = self.box(Px - cx, Py - cy, w / 2, h / 2, min(w, h) / 3)
        if carve == 1 and h > 8:                          # happy: ^ ^ (in a blink the arch would leave nothing)
            d = np.maximum(d, -(np.sqrt((Px - cx) ** 2 + (Py - (cy - 0.75 * h)) ** 2) - 0.6667 * w))
        elif carve == 6:                                  # drowsy: a flat, heavy lid
            d = np.maximum(d, Py - (top - h / 3))
        elif carve in (2, 3):                             # focus: inner corner cut; sad: outer
            if carve == 2:
                ax, ay, bx, by, kx, ky = cx, top, cx + left * w * 0.5, cy, cx + left * w * 0.5, top
            else:
                ax, ay, bx, by, kx, ky = cx + left * w / 6, top, cx - left * w * 0.5, cy, cx - left * w * 0.5, top
            nx, ny = ay - by, bx - ax
            ln = math.hypot(nx, ny) or 1
            nx, ny = nx / ln, ny / ln
            if (kx - ax) * nx + (ky - ay) * ny < 0:
                nx, ny = -nx, -ny
            d = np.maximum(d, (Px - ax) * nx + (Py - ay) * ny)
        return d


# ------------------------------------------------------------------ the buddy's little scenes (life.h)

SCENE_LEN = {"teleport": 4.2, "fly": 9.0, "nodoff": 6.5, "peek": 7.0, "whistle": 3.4, "sneeze": 3.0}
SCENE_ODDS = {"teleport": 3, "fly": 3, "nodoff": 2, "peek": 2, "whistle": 2, "sneeze": 1}


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


class Scenes:
    """One scene at a time: step() gives what the face does this frame. The beats and
    timings are the firmware's; only the teleport goes further, since a pet has a whole
    screen to land on. With a buddy connected both play the same scene at the same time,
    whoever starts it: `bits` are its coin tosses (buddy_brain.scene_bits) and `tell`
    passes ours on. Positions are logical px in the face window."""

    def __init__(self):
        self.name, self.t0, self.by_hand = None, 0.0, False
        self.last = None
        self.next = time.monotonic() + random.uniform(60, 150)
        self.bits = []                   # particles: [kind, x, y, vx, vy, born, life]
        self.stepped = 0.0
        self.tell = lambda name, by_hand, bits: None
        self.apart = (120, 360)          # seconds between its own; the buddy's 4-9 minutes with one

    def start(self, name, by_hand=False, bits=None):
        if bits is None:                 # ours: the buddy plays along
            bits = random.randrange(2) + 2 * (random.random() < 0.6)
            self.tell(name, by_hand, bits)
        self.name = self.last = name
        self.t0, self.by_hand, self.beats = time.monotonic(), by_hand, set()
        side = 1 if bits & 1 else -1
        self.jump = (side * random.uniform(70, 120), random.uniform(-30, 5))
        left = side > 0
        self.fly = [2 if left else W - 2, random.uniform(25, 80), 55 if left else -55, 0.0]
        self.caught, self.gone = bool(bits & 2), False
        self.side = 12 * side

    def stop(self):
        if self.name:
            self.name = None
            self.next = time.monotonic() + random.uniform(*self.apart)

    def beat(self, k):
        if k in self.beats:
            return False
        self.beats.add(k)
        return True

    def burst(self, n, x=W / 2, y=CY, speed=60):
        now = time.monotonic()
        for _ in range(n):
            a, v = random.uniform(0, 2 * math.pi), random.uniform(0.4, 1) * speed
            self.bits.append(["spark", x + math.cos(a) * R * 0.7, y + math.sin(a) * R * 0.7,
                              math.cos(a) * v, math.sin(a) * v, now, random.uniform(0.4, 0.8)])

    def float_up(self, kind, side=1):
        self.bits.append([kind, W / 2 + side * random.uniform(16, 26), CY - R * 0.6, random.uniform(3, 9), -17,
                          time.monotonic(), 1.7])

    def step(self, eyes, idle):
        """None when nothing's on, else (expression, where to look, orb opacity, (dx, dy)
        of the window, hop now). `idle`: nothing else is going on."""
        now = time.monotonic()
        dt, self.stepped = min(0.1, now - self.stepped), now
        self.bits = [b for b in self.bits if now - b[5] < b[6]]
        for b in self.bits:
            b[1] += b[3] * dt
            b[2] += b[4] * dt
        if not self.name:
            if not idle:
                self.next = max(self.next, now + 20)       # not the moment you've looked away
            elif now > self.next:
                h = time.localtime().tm_hour
                late = h >= 23 or h < 6
                self.start("nodoff" if late and random.random() < 0.5
                           else random.choices([n for n in SCENE_ODDS if n != self.last],
                                               [k for n, k in SCENE_ODDS.items() if n != self.last])[0])
            else:
                return None
            if not self.name:
                return None
        t = now - self.t0
        if t >= SCENE_LEN[self.name] or not (idle or self.by_hand):
            self.stop()
            return None
        ex, aim, alpha, off, hop = "normal", (0, 0), 1.0, (0, 0), False
        n = self.name
        if n == "teleport":
            if t < 0.35:
                ex = "squint"
                alpha = 1 - smooth((t - 0.2) / 0.15)
                if self.beat(1):
                    self.burst(12)
            elif t < 0.9:
                alpha = 0.0
            elif t < 2.75:
                ex = "surprised" if t < 1.3 else "curious" if t < 2.6 else "squint"
                aim = (6 * math.sin(t * 4), 0)
                alpha = smooth((t - 0.9) / 0.15) * (1 - smooth((t - 2.6) / 0.15))
                off = self.jump
                if self.beat(2):
                    self.burst(10)
                if t > 2.55 and self.beat(3):
                    self.burst(10)
            elif t < 3.15:
                alpha = 0.0
            else:
                ex, alpha = "happy", smooth((t - 3.15) / 0.15)
                hop = self.beat(4)
                if hop:
                    self.burst(12)
        elif n == "fly":
            f = self.fly
            if not self.gone:
                if t < 6.5:
                    f[2] += random.uniform(-1, 1) * 420 * dt
                    f[3] += random.uniform(-1, 1) * 420 * dt
                    if t > 1.2:
                        f[2] = abs(f[2]) if f[0] < 8 else -abs(f[2]) if f[0] > W - 8 else f[2]
                    f[3] = abs(f[3]) if f[1] < 10 else -abs(f[3]) if f[1] > 100 else f[3]
                    sp = math.hypot(f[2], f[3])
                    if sp > 75:
                        f[2], f[3] = f[2] * 75 / sp, f[3] * 75 / sp
                elif self.caught:                          # drifts down onto it...
                    f[2] = (W / 2 - f[0]) * 2.5
                    f[3] = (CY + 8 - f[1]) * 2.5
                else:                                      # ...or gets away
                    f[2], f[3] = (-110 if f[0] < W / 2 else 110), -30
                f[0] += f[2] * dt
                f[1] += f[3] * dt
                if t > (7.4 if self.caught else 7.6):
                    self.gone = True
                    hop = self.caught
                    if hop:
                        self.float_up("heart", -1)
                        self.float_up("heart")
            if self.gone:
                ex, aim = ("happy", (0, 0)) if self.caught else ("sad", (0, 2))
            else:
                ex = "curious" if t < 2.5 else "focus"
                aim = (max(-17, min(17, (f[0] - W / 2) * 0.36)), max(-10, min(10, (f[1] - CY) * 0.3)))
        elif n == "nodoff":
            if t < 2.5:
                ex, aim = "drowsy", (0, 3 * smooth(t / 2.5))
                if t > 1.2 and self.beat(1):
                    self.float_up("z")
            elif t < 4.3:
                ex, aim = "sleepy", (0, 5)
                if self.beat(2) or (t > 3.4 and self.beat(3)):
                    self.float_up("z")
            elif t < 5.0:
                ex, aim, hop = "surprised", (0, -2), self.beat(4)
                if hop:
                    self.bits = []
            else:
                ex, aim = "squint", (self.side, 0)         # "i wasn't sleeping"
        elif n == "peek":
            if t < 0.9:
                aim = (100 * smooth(t / 0.9), 0)
            elif t < 2.6:
                aim = (110, 0)
            elif t < 5.2:
                if self.beat(1):
                    eyes.dx = -95.0
                ex, aim = "curious", (-95 + 47 * smooth((t - 2.6) / 2.0), 0)
                if t > 4.6 and self.beat(2):
                    eyes.next_blink = now
            else:
                ex, hop = "happy", self.beat(3)
        elif n == "whistle":
            ex, aim = "happy", (0, -3 * abs(math.sin(t * 8)))
            if t < 2.2 and self.beat(int(t / 0.55)):
                self.float_up("note")
        elif n == "sneeze":
            if t < 0.64:
                ex, aim = ("normal" if t < 0.2 else "squint"), (0, -3)
            elif t < 1.5:
                ex, aim, hop = "dizzy", (0, 1), self.beat(2)
                if hop:
                    self.burst(18, y=CY + 12, speed=95)
            else:
                ex = "happy"
        return ex, aim, alpha, off, hop

    def drawing(self):
        return bool(self.bits) or (self.name == "fly" and not self.gone)


# ------------------------------------------------------------------ glass panels

def glass(size, radius, scale, tail=None):
    """A glass panel like live talk's .glass, as an RGBA Pillow image: a dark tint, light
    from the top, a bright top edge, a thin rim and a soft shadow. tail: (x, "down"|"up").
    Returns it and the margin kept round it for the shadow."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    w, h = size
    pad = round(14 * scale)
    s = SS
    W_, H_ = (w + 2 * pad) * s, (h + 2 * pad) * s
    shape = Image.new("L", (W_, H_), 0)
    d = ImageDraw.Draw(shape)
    box = [pad * s, pad * s, (pad + w) * s - 1, (pad + h) * s - 1]
    d.rounded_rectangle(box, radius * s, fill=255)
    if tail:
        tx, way = tail
        tw, th = round(9 * scale) * s, round(8 * scale) * s
        x = (pad + tx) * s
        y = box[3] - s if way == "down" else box[1] + s
        d.polygon([(x - tw, y), (x + tw, y), (x, y + th if way == "down" else y - th)], fill=255)
    shape = shape.reduce(s)
    W1, H1 = shape.size
    m = np.asarray(shape, np.float32) / 255
    sh = np.asarray(shape.filter(ImageFilter.GaussianBlur(5 * scale)), np.float32) / 255 * 0.45
    sh = np.roll(sh, round(4 * scale), axis=0)
    yy = np.linspace(0, 1, H1, dtype=np.float32)[:, None]
    top, bot = pad / H1, (pad + h) / H1
    k = np.clip((yy - top) / max(bot - top, 1e-3), 0, 1)
    base = np.array([20, 19, 28], np.float32)
    col = np.broadcast_to(base + (255 - base) * (0.13 - 0.10 * k)[..., None], (H1, W1, 3)).copy()
    # the rim: a band just inside the edge, brighter along the top
    inner = np.asarray(shape.filter(ImageFilter.MinFilter(3)), np.float32) / 255
    rim = np.clip(m - inner, 0, 1)
    rim_light = 0.16 + 0.45 * np.clip(1 - (yy - top) * 6, 0, 1)
    col += (255 - col) * (rim * rim_light)[..., None]
    alpha = m * 0.84 + (1 - m) * sh
    out = np.dstack([col * m[..., None], alpha * 255]).clip(0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA"), pad


_wells = {}


def glass_well(size, scale):
    """The sunken pill you type in."""
    if (size, scale) not in _wells:
        from PIL import Image, ImageDraw
        w, h = size
        im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], h * SS // 2, fill=(0, 0, 0, 84),
                                             outline=(255, 255, 255, 34), width=SS)
        _wells[size, scale] = im.reduce(SS)
    return _wells[size, scale]


def icon(kind, size, scale, on=0.0):
    """A round glass button: "chat" or "mic"; on: 0-1, the mic hearing you."""
    from PIL import Image, ImageDraw
    n = round(size * scale)
    panel, pad = glass((n, n), n // 2, scale)
    k = 4
    W_ = panel.size[0] * k
    art = Image.new("RGBA", (W_, W_), (0, 0, 0, 0))
    d = ImageDraw.Draw(art)
    c, u = W_ / 2, n * k / 28                    # the drawings are on a 28 px grid
    col = (240, 238, 246, 235)
    if on:
        r = n * k / 2
        d.ellipse([c - r, c - r, c + r, c + r], fill=(150, 170, 255, round(120 + 120 * on)))
        col = (255, 255, 255, 255)
    lw = round(1.7 * u)
    if kind == "chat":
        d.rounded_rectangle([c - 6.5 * u, c - 6 * u, c + 6.5 * u, c + 3.6 * u], 3 * u, outline=col, width=lw)
        d.polygon([(c - 4 * u, c + 3 * u), (c + 0.4 * u, c + 3 * u), (c - 4 * u, c + 7.2 * u)], fill=col)
    else:
        d.rounded_rectangle([c - 2.7 * u, c - 7.5 * u, c + 2.7 * u, c + 1.6 * u], 2.7 * u, fill=col)
        d.arc([c - 5.4 * u, c - 6.4 * u, c + 5.4 * u, c + 4.6 * u], 15, 165, fill=col, width=lw)
        d.line([(c, c + 4.6 * u), (c, c + 7.4 * u)], fill=col, width=lw)
    panel.alpha_composite(art.reduce(k))
    return panel, pad


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# ------------------------------------------------------------------ the pet

class Pet:
    """The orb, its bubble and its typing bar, on a thread of their own (Tk wants every
    call from the thread that made it): other threads only put() things on self.q."""

    def __init__(self, brain, host):
        self.brain, self.host = brain, host          # host: the buddy_brain module (CONFIG, save_setting, ...)
        self.q = queue.Queue()
        self.open_app = lambda pane: None            # Settings.open, set by main()
        self.ok = False
        self.level, self.talk_at, self.feel, self.feel_until, self.mode_said = 0.0, 0.0, None, 0.0, None
        self.pat_until, self.rubs, self.hop_at = 0.0, [], -9.0
        self.energy = self.think = 0.0
        self.bubble_text, self.bubble_until = "", 0.0
        self.typed, self.bar_open = "", False
        self.scenes = Scenes()
        self.scenes.tell = lambda name, by_hand, bits: brain.line.to_buddy(f"scene {name} {int(by_hand)} {bits}")
        self.react = (None, 0.0)          # an expression for a moment, and until when
        self.base = "normal"              # the buddy's state: focus, sleepy when you're away...
        self.said_at = -99.0
        self.chip = ("", 0.0)             # what it says on its little screen
        self.next_mood = time.monotonic() + 40
        self.hover, self.pressed = False, None
        self.off = (0, 0)
        self.icons, self.thumbs, self.log_art, self.bar_key = {}, {}, None, None
        self.hidden = None
        self.t0 = self.last = time.monotonic()
        self.away_until = 0.0             # it's in the app, showing someone around (meet.js): not here too
        self.flight = None                # out of the app and home (escape())

    # ---- from other threads

    def start(self):
        threading.Thread(target=self.run, name="pet", daemon=True).start()

    def heard(self, text):
        """A line the brain sends the ESP32's face (Line.send)."""
        self.q.put(("line", text))

    def said(self, text):
        """An answer, or something said unasked."""
        self.q.put(("said", text))

    def set_on(self, on):
        self.q.put(("on", bool(on)))

    def invoke(self):
        self.q.put(("invoke", None))

    def in_app(self, inner=(0, 0), dpr=1.0):
        """The welcome has the orb: it's hidden here while the page keeps saying so. Tells the
        page what it needs to look the same: size, clock, and where home is, in the page's pixels."""
        if not self.flight:
            self.away_until = time.monotonic() + 6
        if not self.ok:
            return {"ok": False}
        v, home = app_view(inner=inner, dpr=dpr), self.home()
        out = {"ok": True, "on": bool(self.host.CONFIG.get("pet", True)), "t": time.monotonic() - self.t0, "r": self.orb.r}
        if v and inner[0]:
            k = v[2] / inner[0]
            out.update(k=k, home=[(home[0] + self.orb.w / 2 - v[0]) / k, (home[1] + self.px(CY) - v[1]) / k])
        return out

    def escape(self, x, y, inner, dpr, face, bubble):
        """The page's orb is at (x, y) there, sitting still: this one takes its place, then flies
        home. True once it can be seen, so the page can take its own away."""
        v = app_view(inner=inner, dpr=dpr)
        if not (self.ok and v and inner[0] and self.host.CONFIG.get("pet", True)):
            self.away_until = 0.0
            return False
        k, seen = v[2] / inner[0], threading.Event()
        self.q.put(("escape", {"at": (v[0] + x * k, v[1] + y * k), "face": face, "bubble": bubble, "seen": seen}))
        return seen.wait(1.0)

    def back(self):
        self.away_until = 0.0

    def scene(self, name, bits=None):
        self.q.put(("scene", (name, True, bits)))

    def from_buddy(self, word, arg):
        """What the ESP32's face just did (Brain.on_line): "scene fly 0 3", "react love 900",
        "hop", "say 1200 water?", "base focus"."""
        self.q.put(("buddy", (word, arg)))

    # ---- the Tk thread

    def run(self):
        try:
            # Sharp on a scaled screen: per-monitor DPI for this thread's windows only.
            ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
            self.scale = ctypes.windll.user32.GetDpiForSystem() / 96
            self.build()
        except Exception:
            log.exception("the pet couldn't start")
            return
        self.ok = True
        threading.Thread(target=self.hotkey, name="pet hotkey", daemon=True).start()
        self.tick()
        self.root.mainloop()

    def px(self, v):
        return round(v * self.scale)

    def build(self):
        import tkinter as tk
        from PIL import ImageFont
        self.tk = tk
        self.font = ImageFont.truetype("segoeui.ttf", self.px(13.5))
        self.small = ImageFont.truetype("seguisb.ttf", self.px(11))
        self.u, self.g = win32()

        # Making Tk's windows takes the keyboard when the brain was started from the window
        # in front (a double-click in Explorer, a terminal): it goes straight back.
        before = self.u.GetForegroundWindow()
        self.root = tk.Tk()
        self.root.withdraw()
        wins = {}
        for name in ("face", "bubble", "bar"):
            win = self.root if name == "face" else tk.Toplevel(self.root)
            win.overrideredirect(True)
            win.geometry("1x1+-32000+-32000")
            wins[name] = win
        for win in wins.values():
            win.deiconify()
        self.root.update()
        self.face = Layer(wins["face"], self.u, self.g)
        self.bubble = Layer(wins["bubble"], self.u, self.g)
        self.bar = Layer(wins["bar"], self.u, self.g, activate=True)
        self.bar.visible(False)
        self.give_back(before)
        self.hwnd, self.bhwnd = self.face.hwnd, self.bubble.hwnd

        self.orb = Orb(self.scale)
        self.eyes = Face()
        self.x, self.y = self.home()

        f = wins["face"]
        f.bind("<ButtonPress-1>", self.press)
        f.bind("<B1-Motion>", self.drag)
        f.bind("<ButtonRelease-1>", self.release)
        f.bind("<Double-Button-1>", lambda e: self.open_app("chat"))
        f.bind("<Button-3>", self.menu)
        f.bind("<Motion>", self.rub)
        wins["bubble"].bind("<Button-1>", lambda e: (self.open_app("chat"), self.hide_bubble()))
        self.bar_win = wins["bar"]
        self.bar_win.bind("<Button-1>", self.bar_click)
        self.bar_win.bind("<Key>", self.key)
        self.bar_win.bind("<FocusOut>", lambda e: self.root.after(200, self.maybe_close_bar))
        self.drag_from = None
        self.hide_bubble()

    def give_back(self, before):
        pid = wintypes.DWORD()
        h = self.u.GetForegroundWindow()
        self.u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if before and h != before and pid.value == os.getpid():
            self.u.SetForegroundWindow(before)

    def home(self):
        """Where it sits: where you left it if that's still on a screen, else the
        bottom right corner of the main screen's work area (above the taskbar)."""
        pos = self.host.CONFIG.get("pet_pos")
        u = ctypes.windll.user32
        w, h = self.orb.w, self.orb.h
        if pos and len(pos) == 2:
            x, y = int(pos[0]), int(pos[1])
            _, wa = monitor((x + w // 2, y + h // 2))
            if wa[0] - w // 3 <= x <= wa[2] - w * 2 // 3 and wa[1] - h // 3 <= y <= wa[3] - h // 2:
                return x, y
        _, wa = monitor((u.GetSystemMetrics(0) // 2, u.GetSystemMetrics(1) // 2))
        return wa[2] - w - self.px(16), wa[3] - h + self.px(4)

    def pos(self):
        return self.x, self.y

    def centre(self):
        return self.x + self.orb.w // 2, self.y + self.px(CY)

    # ---- the loop: 30 frames a second

    def tick(self):
        t = time.monotonic()
        try:
            self.drain()
            self.update()
        except Exception:
            log.exception("pet tick failed")
        if self.brain.stopping.is_set():
            self.root.destroy()
            return
        spent = (time.monotonic() - t) * 1000
        self.root.after(max(2, int((16 if self.flight else 33) - spent)), self.tick)

    def drain(self):
        while True:
            try:
                what, v = self.q.get_nowait()
            except queue.Empty:
                return
            now = time.monotonic()
            if what == "line":
                word, _, rest = v.partition(" ")
                if word == "talk" and rest == "end":
                    self.talk_at, self.level = 0.0, 0.0
                    self.feel_until = now + 1.5
                elif word == "talk" and rest.isdigit():
                    self.level, self.talk_at = int(rest) / 99, now
                elif word == "feel":
                    self.feel, self.feel_until = (None if rest == "none" else rest), now + 30
                elif word == "mode":
                    self.mode_said = rest
            elif what == "said":
                self.said_at = time.monotonic()
                self.show_bubble(v)
            elif what == "on":
                self.host.save_setting("pet", v)
                if self.brain.refresh_menu:
                    self.brain.refresh_menu()          # the tray's tick
                if not v:
                    self.close_bar()
                    self.hide_bubble()
            elif what == "scene":
                if v[0] in SCENE_LEN:
                    self.scenes.start(v[0], v[1], bits=v[2])
            elif what == "escape":
                self.take_off(v)
            elif what == "buddy":
                self.follow(*v)
            elif what == "dictated":
                if v:
                    self.ask(v)
            elif what == "invoke":
                if not self.host.CONFIG.get("pet", True):
                    self.host.save_setting("pet", True)
                self.open_bar()

    def follow(self, word, arg):
        now, a = time.monotonic(), arg.split(" ")
        try:
            if word == "scene" and a[0] in SCENE_LEN:
                if not self.bar_open and not self.talking(now):
                    self.scenes.start(a[0], by_hand=a[1] == "1", bits=int(a[2]))
            elif word == "react" and a[0] in SHAPE:
                self.react = (a[0], now + min(int(a[1]), 20000) / 1000)
            elif word == "hop" and not self.scenes.name:
                self.hop_at = now
            elif word == "say":
                self.chip = (arg.split(" ", 1)[1].strip(), now + min(int(a[0]), 6000) / 1000)
            elif word == "base" and a[0] in SHAPE:
                self.base = a[0]
        except (IndexError, ValueError):
            pass

    def take_off(self, v):
        """Where the page's orb is, with its eyes as they are there."""
        self.close_bar()
        self.hide_bubble()
        self.scenes.stop()
        self.x, self.y = round(v["at"][0] - self.orb.w / 2), round(v["at"][1] - self.px(CY))
        e, f, now = self.eyes, v["face"], time.monotonic()
        if f and len(f) == 4:
            e.w, e.h, e.dx, e.dy = f
        e.next_blink, e.blink_at, e.sx, e.sy, e.talk = now + 2.5, -1.0, 1.0, 1.0, 0.0
        self.energy = self.think = 0.0
        self.react, self.hop_at, self.pat_until = (None, 0.0), -9.0, 0.0
        self.away_until = 0.0
        a, b = (self.x, self.y), self.home()
        far = math.hypot(b[0] - a[0], b[1] - a[1])
        self.flight = {"t0": now, "a": a, "b": b, "s": min(1.5, 0.7 + far / self.px(1500)), "far": far, "seen": v["seen"], "bubble": v["bubble"]}
        self._checked = None                      # shown at once, not at the next half second
        fine_clock(True)

    def fly(self, now):
        """One moment of the flight home: (expression, where it looks, its stretch and the angle of that)."""
        f = self.flight
        t, (ax, ay), (bx, by) = now - f["t0"], f["a"], f["b"]
        dx, dy = bx - ax, by - ay
        n = f["far"] or 1.0
        aim = (7 * dx / n, 4 * dy / n)
        ang = math.atan2(dy, dx)
        if t < 0.35:                              # a look at where it's going
            return "normal", aim, 0.0, ang
        if t < 0.6:                               # a step back, squashed, like before a jump
            p = math.sin((t - 0.35) / 0.25 * math.pi / 2)
            self.x, self.y = round(ax - dx / n * self.px(13) * p), round(ay - dy / n * self.px(13) * p)
            return "focus", aim, -0.13 * p, ang
        p = (t - 0.6) / f["s"]
        if p >= 1:
            self.flight = None
            fine_clock(False)
            self.x, self.y = bx, by
            self.hop_at, self.react = now, ("happy", now + 2.2)
            if f["bubble"]:
                self.talk_at, self.level = now + 1.1, 0.45      # it says so
                self.show_bubble(f["bubble"])
            return "happy", (0, 0), 0.0, ang
        def at(p):
            """In an arc, quick in the middle, a little too far and back at the end."""
            e = p * p * (3 - 2 * p) + 0.045 * math.sin(math.pi * max(0.0, (p - 0.7) / 0.3))
            back = (1 - min(1.0, p / 0.15)) * self.px(13)
            up = min(self.px(150), n * 0.3) * math.sin(math.pi * min(1.0, e))
            return ax + dx * e - dx / n * back, ay + dy * e - dy / n * back - up
        x, y = at(p)
        x1, y1 = at(min(1.0, p + 0.01))
        self.x, self.y = round(x), round(y)
        speed = math.hypot(x1 - x, y1 - y) / (0.01 * f["s"]) / self.scale
        return "happy" if p > 0.6 else "surprised", aim, min(0.26, speed / 7000), math.atan2(y1 - y, x1 - x)

    def stretch(self, img, k, ang):
        """Longer along `ang` by k, and thinner across it (k < 0: squashed)."""
        import numpy as np
        from PIL import Image
        if abs(k) < 0.01:
            return img
        c, s, a, b = math.cos(ang), math.sin(ang), 1 / (1 + k), 1 / (1 - 0.8 * k)
        m = (a * c * c + b * s * s, (a - b) * c * s, (a - b) * c * s, a * s * s + b * c * c)
        cx, cy = self.orb.w / 2, CY * self.scale
        return np.asarray(Image.fromarray(img, "RGBA").convert("RGBa").transform((self.orb.w, self.orb.h), Image.AFFINE, (
            m[0], m[1], cx - m[0] * cx - m[1] * cy, m[2], m[3], cy - m[2] * cx - m[3] * cy), Image.BILINEAR).convert("RGBA"))

    def moods(self, now, idle):
        """Left alone without a buddy to follow, a small sign of life now and then
        (brain.h's idle quirks)."""
        if not idle or self.scenes.name or self.brain.line.up:
            self.next_mood = max(self.next_mood, now + 12)
        elif now > self.next_mood:
            self.next_mood = now + random.uniform(35, 100)
            ex, s = random.choice((("curious", 1.8), ("happy", 0.9), ("squint", 1.6), ("wink", 0.6), ("curious", 2.4)))
            self.react = (ex, now + s)
            if ex == "happy":
                self.hop_at = now

    def look_of(self, mode):
        """(colour, eyes while it talks): the built-in modes' own, or what you picked for yours."""
        return LOOKS.get(mode) or self.host.MODES.get(mode, {}).get("look") or LOOKS["normal"]

    def talking(self, now):
        return now - self.talk_at < 0.6

    def state(self):
        """What the brain is doing, as the pet shows it: (expression, chip text, colour,
        where to look or None)."""
        b, now = self.brain, time.monotonic()
        mode = self.mode_said if self.talking(now) and self.mode_said in self.host.MODES else self.host.CONFIG["mode"]
        color, mode_look = self.look_of(mode)
        status = b.status or ""
        text = ""
        try:
            if b.lms.genius.busy:
                text = "thinking hard"
        except Exception:
            pass
        if not text and status == "answering":
            text = "thinking"
        t = getattr(b.buddy, "timer", None)          # the laptop's own timers (no ESP32)
        if not text and t:
            left = max(0, int(t[0] - now))
            text = f"{'focus' if t[3] == 'focus' else t[2] or 'timer'} {left // 60}:{left % 60:02d}"
        if not text and status.startswith("live talk"):
            text = "live talk"
        if not text and now < self.chip[1] and now - self.said_at > 15:     # not an answer's pages, which it shows in full
            text = self.chip[0]
        aim = None
        if not b.on or status == "off":
            ex = "sleepy"
        elif self.talking(now):
            ex = FEEL_LOOK.get(self.feel, mode_look) if self.feel else mode_look
        elif now < self.pat_until:
            ex = "happy"
        elif status == "answering" or text == "thinking hard":
            ex, aim = "focus", (6, -4)             # up and aside while it thinks, like live talk
        elif now < self.react[1]:
            ex = self.react[0]
        elif self.feel and now < self.feel_until:
            ex = FEEL_LOOK.get(self.feel, "normal")
        else:
            ex = "normal" if self.base == "sleepy" and (self.hover or self.bar_open) else self.base
        if aim is None and ex != "sleepy":
            mx, my = cursor()
            cx, cy = self.centre()
            if math.hypot(mx - cx, my - cy) < self.px(520):     # near: it watches the mouse
                aim = (max(-7, min(7, (mx - cx) / self.px(28))), max(-3.5, min(3.5, (my - cy) / self.px(40))))
        return ex, text, color, aim

    def wanted_hidden(self):
        b = self.brain
        if self.flight:
            return False
        if not self.host.CONFIG.get("pet", True) or time.monotonic() < self.away_until:
            return True
        if getattr(b, "game", None) or (b.status or "").startswith("gaming"):
            return True                            # game mode: out of the way
        return fullscreen_app((self.hwnd, self.bhwnd, self.bar.hwnd))

    def update(self):
        now = time.monotonic()
        dt = min(0.1, now - self.last)
        self.last = now
        if int(now * 2) != getattr(self, "_checked", None):       # twice a second is plenty
            self._checked = int(now * 2)
            hide = self.wanted_hidden()
            if hide != self.hidden:
                self.hidden = hide
                self.face.visible(not hide)
                self.bubble.visible(not hide)
                if hide:
                    self.close_bar()
                else:
                    self.face.on_top()
                    self.bubble.on_top()
        if self.hidden:
            return
        ex, text, color, aim = self.state()
        over = self.over(self.face.rect())
        self.hover = over or (self.pressed is not None)
        dict_ = self.brain.dictation.state()
        if dict_["on"] or dict_["busy"]:
            ex, aim = "curious", (0, 0)
        idle = (self.brain.on and not (text or self.talking(now) or over or self.bar_open or self.bubble_text
                                       or dict_["on"] or dict_["busy"]) and now >= self.pat_until)
        flying = self.fly(now) if self.flight else None
        if flying:
            (ex, aim), idle, text = flying[:2], False, ""
            over = self.hover = False
        self.scenes.apart = (240, 540) if self.brain.line.up else (120, 360)
        self.moods(now, idle)
        if self.base in ("sleepy", "focus"):         # the buddy's napping, or you're working
            idle = False
        alpha, self.off = 1.0, (0, 0)
        sc = self.scenes.step(self.eyes, idle)
        if sc and not self.talking(now):
            ex, aim, alpha, off, hopped = sc
            self.off = (self.px(off[0]), self.px(off[1]))
            if hopped:
                self.hop_at = now
        level = self.level if self.talking(now) else 0.0
        self.energy += (level - self.energy) * 0.35
        self.think += ((1.0 if text.startswith("thinking") else 0.0) - self.think) * 0.06
        eyes = self.eyes.step(now, dt, ex, aim, level)
        hue = mix(color, (1, 1, 1), 0.28)
        if not self.brain.on:
            hue = mix(hue, (0.25, 0.25, 0.3), 0.6)
        t = now - self.t0
        # a slow float, and a hop when it has something to say or is patted
        hop = now - self.hop_at
        bob = math.sin(t * 1.7) * 1.6 - (7 * math.sin(math.pi * hop / 0.45) if hop < 0.45 else 0)
        if flying:
            bob = math.sin(t * 1.7) * 1.6
        img = self.orb.render(t, hue, eyes, self.energy, self.think, bob, 0.25 if now < self.pat_until else 0.0)
        if self.host.CONFIG.get("hat", True) and self.host.xmas.season():
            self.wear_hat(img, bob)
        if alpha < 1:
            img[..., 3] = (img[..., 3] * alpha).astype(img.dtype)
        if self.scenes.drawing():
            img = self.draw_bits(img, color)
        if self.hover or self.bar_open or dict_["on"]:
            self.draw_buttons(img, dict_)
        elif text:
            self.draw_chip(img, text + ("." * (1 + int(t * 2) % 3) if text == "thinking" else ""))
        if flying:
            img = self.stretch(img, *flying[2:])
        self.face.show(img, *self.kept_on_screen(self.x + self.off[0], self.y + self.off[1]))
        if self.flight and self.flight["seen"]:
            self.flight["seen"].set()
            self.flight["seen"] = None
        if self.bubble_text:
            if self.over(self.bubble.rect()) or self.over(self.face.rect()):
                self.bubble_until = max(self.bubble_until, now + 1.5)     # reading it: it stays
            if now > self.bubble_until:
                self.hide_bubble()
        if self.bar_open:
            c = self.brain.chat
            key = (int(t * 2), c.version, len(c.draft), bool(c.ask_), dict_["words"], dict_["on"], dict_["busy"],
                   round(dict_["level"] * 6))
            if key != self.bar_key and now - getattr(self, "_drawn", 0) > 0.08:
                self.bar_key, self._drawn = key, now
                self.draw_bar()

    def over(self, r):
        x, y = cursor()
        return r[0] <= x < r[2] and r[1] <= y < r[3]

    def kept_on_screen(self, x, y):
        if self.off == (0, 0):
            return x, y
        _, wa = monitor(self.centre())
        if not wa[0] <= x <= wa[2] - self.orb.w:          # landing off the screen: the other side of it
            x = 2 * self.x - x
        return x, max(wa[1], min(y, wa[3] - self.px(CY + R)))

    def blend(self, img, src, x0, y0):
        """Lays an RGBA array over the frame at x0, y0 (clipped)."""
        import numpy as np
        ch, cw = src.shape[:2]
        sx0, sy0 = max(0, -x0), max(0, -y0)
        x0, y0 = max(0, x0), max(0, y0)
        y1, x1 = min(img.shape[0], y0 + ch - sy0), min(img.shape[1], x0 + cw - sx0)
        if y1 <= y0 or x1 <= x0:
            return
        src = src[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)].astype(np.float32) / 255
        dst = img[y0:y1, x0:x1].astype(np.float32) / 255
        sa = src[..., 3:4]
        a = sa + dst[..., 3:4] * (1 - sa)
        rgb = (src[..., :3] * sa + dst[..., :3] * dst[..., 3:4] * (1 - sa)) / np.maximum(a, 1e-4)
        img[y0:y1, x0:x1] = (np.dstack([rgb, a]) * 255).clip(0, 255).astype(np.uint8)

    def wear_hat(self, img, bob):
        """The Santa hat, floating with the orb: moved by parts of a pixel too, or it would twitch."""
        import numpy as np
        pic, (dx, dy) = self.host.xmas.hat(self.orb.r)
        y = (CY + bob) * self.orb.s + dy
        y0 = math.floor(y)
        a = np.asarray(pic).astype(np.float32)
        a[..., :3] *= a[..., 3:] / 255                         # between two rows by its own cover, or the edge goes dark
        a = np.pad(a, ((0, 1), (0, 0), (0, 0))) * (1 - (y - y0)) + np.pad(a, ((1, 0), (0, 0), (0, 0))) * (y - y0)
        a[..., :3] /= np.maximum(a[..., 3:] / 255, 1e-4)
        self.blend(img, a.clip(0, 255).astype(np.uint8), round(self.orb.w / 2 + dx), y0)

    BTN_Y, BTN_X, BTN_R = CY + R + 23, 19, 14          # the two buttons: chat left, mic right

    def draw_buttons(self, img, dict_):
        import numpy as np
        on = round((0.35 + 0.65 * dict_["level"]) * 5) / 5 if dict_["on"] else 0.5 if dict_["busy"] else 0
        for kind, dx, lit in (("chat", -self.BTN_X, 0), ("mic", self.BTN_X, on)):
            if (kind, lit) not in self.icons:
                panel, pad = icon(kind, 2 * self.BTN_R, self.scale, lit)
                self.icons[kind, lit] = np.asarray(panel), pad
            art, pad = self.icons[kind, lit]
            self.blend(img, art, self.px(W / 2 + dx - self.BTN_R) - pad, self.px(self.BTN_Y - self.BTN_R) - pad)

    def button_at(self, x_root, y_root):
        """"chat", "mic" or None: what's under a click on the face window."""
        x, y = (x_root - self.x) / self.scale, (y_root - self.y) / self.scale
        for kind, dx in (("chat", -self.BTN_X), ("mic", self.BTN_X)):
            if math.hypot(x - W / 2 - dx, y - self.BTN_Y) <= self.BTN_R + 2:
                return kind
        return None

    def draw_bits(self, img, color):
        """A scene's extras: sparks, z's, notes, the fly."""
        import numpy as np
        from PIL import Image, ImageDraw
        k, now = 2, time.monotonic()
        over = Image.new("RGBA", (img.shape[1] * k, img.shape[0] * k), (0, 0, 0, 0))
        d, u = ImageDraw.Draw(over), self.scale * k
        hue = tuple(round(255 * v) for v in mix(color, (1, 1, 1), 0.45))
        for kind, x, y, _, _, born, life in self.scenes.bits:
            fade = 1 - (now - born) / life
            a = round(255 * min(1, fade * 1.6))
            x, y = x * u, y * u
            if kind == "spark":
                r = (0.8 + 1.7 * fade) * u
                d.ellipse([x - r, y - r, x + r, y + r], fill=hue + (a,))
            elif kind == "heart":
                r = 2.3 * u
                for sx in (-1, 1):
                    d.ellipse([x + sx * r - r, y - r, x + sx * r + r, y + r], fill=(255, 130, 170, a))
                d.polygon([(x - 1.9 * r, y + 0.45 * r), (x + 1.9 * r, y + 0.45 * r), (x, y + 2.7 * r)], fill=(255, 130, 170, a))
            elif kind == "z":
                s = (3.2 + 2.2 * (1 - fade)) * u
                d.line([(x - s, y - s), (x + s, y - s), (x - s, y + s), (x + s, y + s)], fill=(235, 232, 246, a), width=round(1.6 * u))
            else:                                          # a note
                r = 2.6 * u
                d.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=(235, 232, 246, a))
                d.line([(x + r * 0.85, y), (x + r * 0.85, y - 10 * u), (x + r * 2.4, y - 7.5 * u)], fill=(235, 232, 246, a), width=round(1.4 * u))
        if self.scenes.name == "fly" and not self.scenes.gone:
            x, y = self.scenes.fly[0] * u, self.scenes.fly[1] * u
            u *= 1.5                                       # life size got lost on a dark wallpaper
            up = 2.4 if int(now * 24) % 2 else 0.4
            for sx in (-1, 1):
                d.ellipse([x + sx * 2.1 * u - 1.7 * u, y - up * u - 1.2 * u, x + sx * 2.1 * u + 1.7 * u, y - up * u + 1.2 * u], fill=(225, 235, 255, 150))
            d.ellipse([x - 1.6 * u, y - 1.4 * u, x + 1.6 * u, y + 1.4 * u], fill=(24, 22, 32, 255), outline=(235, 232, 246, 170), width=max(1, round(0.4 * u)))
        out = Image.alpha_composite(Image.fromarray(img, "RGBA"), over.reduce(k))
        return np.array(out)

    def draw_chip(self, img, text):
        """The status under the orb, in a small glass pill."""
        import numpy as np
        from PIL import ImageDraw
        if getattr(self, "_chip_key", None) != text:
            w, h = round(self.small.getlength(text) + self.px(22)), self.px(22)
            panel, pad = glass((w, h), h // 2, self.scale)
            ImageDraw.Draw(panel).text((pad + w / 2, pad + h / 2), text, font=self.small, fill=SOFT, anchor="mm")
            self._chip, self._chip_pad, self._chip_key = np.asarray(panel), pad, text
        chip, pad = self._chip, self._chip_pad
        self.blend(img, chip, (img.shape[1] - chip.shape[1]) // 2, self.px(CY + R + 10) - pad)

    # ---- the bubble

    def wrap(self, text, maxw):
        out = []
        for para in str(text).split("\n"):
            line = ""
            for word in para.split():
                while self.font.getlength(word) > maxw:          # a link, say: in pieces
                    n = len(word)
                    while n > 1 and self.font.getlength(word[:n]) > maxw:
                        n -= 1
                    if line:
                        out.append(line)
                        line = ""
                    out.append(word[:n])
                    word = word[n:]
                t = (line + " " + word).strip()
                if self.font.getlength(t) <= maxw or not line:
                    line = t
                else:
                    out.append(line)
                    line = word
            out.append(line)
        return out

    def show_bubble(self, text):
        """An answer or something said unasked, in a glass bubble by the orb. Not while
        the app window's in front: it's in the chat there already."""
        import numpy as np
        from PIL import ImageDraw
        text = " ".join(str(text).split())
        if not text or self.hidden or self.bar_open or not self.host.CONFIG.get("pet", True):
            return                                     # the mini chat has it already
        if app_in_front():
            return
        lines = self.wrap(text, self.px(250))
        more = len(lines) > 6
        if more:
            lines = lines[:6]
            lines[-1] = lines[-1].rstrip(".,;:") + "\u2026"
            lines.append("the rest is in the chat (click)")
        lh = self.px(19.5)
        padx, pady = self.px(15), self.px(11)
        bw = round(max(self.font.getlength(x) for x in lines) + 2 * padx)
        bh = round(len(lines) * lh + 2 * pady - self.px(3))
        cx, cy = self.centre()
        _, wa = monitor((cx, cy))
        top_of_orb = cy - self.px(R + 4)
        below = top_of_orb - bh - self.px(10) < wa[1]          # no room above: under the orb
        x = max(wa[0] + 6, min(wa[2] - bw - 6, cx - bw // 2))
        y = cy + self.px(R + 34) if below else top_of_orb - bh - self.px(8)
        panel, pad = glass((bw, bh), self.px(16), self.scale, tail=(cx - x, "up" if below else "down"))
        d = ImageDraw.Draw(panel)
        for i, ln in enumerate(lines):
            d.text((pad + padx, pad + pady + i * lh - self.px(2)), ln, font=self.font,
                   fill=SOFT if more and i == len(lines) - 1 else TEXT)
        self.bubble.show(np.asarray(panel), x - pad, y - pad)
        self.bubble.on_top()
        self.bubble_text = text
        self.bubble_until = time.monotonic() + min(20.0, 3.5 + len(text) / 14)    # ~14 characters a second
        self.hop_at = time.monotonic()

    def hide_bubble(self):
        import numpy as np
        if self.bubble_text or self.bubble.size is None:
            self.bubble.show(np.zeros((1, 1, 4), np.uint8), -32000, -32000)
        self.bubble_text = ""

    # ---- you and it

    def press(self, e):
        if self.flight:
            return
        self.drag_from = (e.x_root, e.y_root, self.x, self.y)
        self.dragged = False
        self.pressed = self.button_at(e.x_root, e.y_root)

    def drag(self, e):
        if not self.drag_from:
            return
        x0, y0, fx, fy = self.drag_from
        if abs(e.x_root - x0) + abs(e.y_root - y0) > 4:
            self.dragged = True
        if self.dragged:
            x, y = fx + e.x_root - x0, fy + e.y_root - y0
            _, wa = monitor((e.x_root, e.y_root))          # kept on the screen it's dragged to
            w = self.orb.w
            self.x = max(wa[0] - w // 4, min(wa[2] - w * 3 // 4, x))
            self.y = max(wa[1] - self.px(20), min(wa[3] - self.px(CY + R), y))
            self.hide_bubble()
            if self.bar_open:
                self.draw_bar()

    def release(self, e):
        if self.drag_from and self.dragged:
            self.host.save_setting("pet_pos", [self.x, self.y])
        elif self.drag_from and self.pressed == "mic":
            self.listen()
        elif self.drag_from:
            self.close_bar() if self.bar_open else self.open_bar()
        self.drag_from = self.pressed = None

    def rub(self, e):
        """Moving the mouse back and forth over it is a pat: four turns in 1.2 s."""
        now = time.monotonic()
        self.rubs = [r for r in self.rubs if now - r[0] < 1.2] + [(now, e.x)]
        turns, last = 0, 0
        for (_, a), (_, b) in zip(self.rubs, self.rubs[1:]):
            step = (b > a) - (b < a)
            if step and last and step != last:
                turns += 1
            last = step or last
        if turns >= 4:
            self.pat_until = now + 2.0
            self.hop_at = now
            self.brain.line.to_buddy("react happy 2000")
            self.rubs = []

    def listen(self):
        """The mic button: a voice message. It stops by itself when you do, and goes off."""
        d = self.brain.dictation
        st = d.state()
        if st["on"]:
            d.stop()
        elif not st["busy"]:
            if not self.brain.on:
                self.said("my brain's switched off.")
                return
            if not self.bar_open:
                self.open_bar()
            d.start(lambda text: self.q.put(("dictated", text)))

    def ask(self, text):
        if not self.brain.chat.ask(text):
            self.typed = text                          # still on the last one: kept for you
            self.bar_key = None

    def menu(self, e):
        tk, b = self.tk, self.brain
        m = tk.Menu(self.root, tearoff=0)
        m.add_command(label=f"Say something  ({HOTKEY})", command=self.open_bar)
        tricks = tk.Menu(m, tearoff=0)
        for n, label in (("teleport", "Teleport"), ("fly", "Chase a fly"), ("nodoff", "Nod off"), ("peek", "Peek"),
                         ("whistle", "Whistle"), ("sneeze", "Sneeze")):
            tricks.add_command(label=label, command=lambda n=n: self.scenes.start(n, by_hand=True))
        m.add_cascade(label="Do a trick", menu=tricks)
        m.add_command(label="Open the chat", command=lambda: self.open_app("chat"))
        live = b.live_talk.busy()
        m.add_command(label="Stop live talk" if live else "Live talk (frees the card, opens a window)",
                      command=lambda: threading.Thread(target=b.live_talk.stop if live else b.live_talk.start,
                                                       daemon=True).start())
        m.add_command(label="Settings", command=lambda: self.open_app("general"))
        m.add_separator()
        m.add_command(label="Hide the pet (the tray brings it back)", command=lambda: self.set_on(False))
        # A popup menu only closes on a click elsewhere when its owner is in front.
        self.u.SetForegroundWindow(self.hwnd)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    # ---- the mini chat: glass too, so it draws its own bubbles, text and caret

    BAR_W, BAR_LINE, LOG_MAX = 330, 40, 270

    def rounded(self, im):
        from PIL import Image, ImageDraw
        im = im.convert("RGBA")
        im.thumbnail((self.px(190), self.px(150)))
        mask = Image.new("L", (im.width * 3, im.height * 3), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.width * 3 - 1, im.height * 3 - 1], self.px(12) * 3, fill=255)
        im.putalpha(mask.reduce(3))
        return im

    def thumb(self, name):
        """A picture it made, small, for the mini chat."""
        if name not in self.thumbs:
            from PIL import Image
            try:
                p = self.host.draw.picture(self.host.memory.vault(self.host.CONFIG), name)
                with Image.open(p) as im:
                    self.thumbs[name] = self.rounded(im)
            except Exception:
                self.thumbs[name] = None
        return self.thumbs[name]

    def photo_thumb(self, n):
        """A photo you attached or it took (in RAM only), small."""
        jpg = self.brain.chat.photos.get(n)
        if jpg and ("photo", n) not in self.thumbs:
            import io
            from PIL import Image
            try:
                self.thumbs["photo", n] = self.rounded(Image.open(io.BytesIO(jpg)))
            except Exception:
                self.thumbs["photo", n] = None
        return self.thumbs.get(("photo", n)) if jpg else None

    def draw_log(self):
        """The end of the conversation, as bubbles: an RGBA picture, as tall as it needs."""
        from PIL import Image, ImageDraw
        c = self.brain.chat
        view = c.view()
        msgs = view["msgs"][-12:]
        if view["waiting"]:
            note = ""
            if self.brain.lms.genius.busy:
                note = "thinking hard: " + self.brain.lms.genius.progress()
            msgs = msgs + [{"you": False, "text": view["draft"] or note or "\u2026"}]
        w, lh, px = self.px(self.BAR_W - 24), self.px(19), self.px
        rows, total = [], 0
        for m in reversed(msgs):
            im = self.thumb(m["img"]) if m.get("img") else self.photo_thumb(m["id"]) if m.get("photo") else None
            if not im or (m.get("photo") and m.get("text")):      # newest first: the words under their photo
                text = m.get("text") or ("(stopped)" if m.get("stopped") else "making: " + m["making"] if m.get("making") else "a picture" if m.get("img") else
                                         "a graph: " + self.host.plot.words(m["plot"]) if m.get("plot") else
                                         f"in {m['use']}: " + ", ".join(x[0] for x in m.get("steps", [])[-3:]) if m.get("use") else "")
                if "$" in text and not m["you"]:
                    text = self.host.mathspeak.speakable(text)
                text = ("[picture] " if m.get("photo") and not im else f"[{m['file']}] " if m.get("file") else "") + text
                lines = self.wrap(text, w * 0.76)
                if len(lines) > 9:
                    lines = lines[:9]
                    lines[-1] = lines[-1].rstrip(" .,") + "\u2026"
                rows.append((m, lines, round(max(self.font.getlength(x) for x in lines)) + px(22), len(lines) * lh + px(12), None))
                total += rows[-1][3] + px(7)
            if im:
                rows.append((m, None, im.width, im.height, im))
                total += im.height + px(7)
            if total > px(self.LOG_MAX):
                break
        if not rows:
            return None
        h = min(total, px(self.LOG_MAX))
        s_ = SS
        shapes = Image.new("RGBA", (w * s_, h * s_), (0, 0, 0, 0))
        d = ImageDraw.Draw(shapes)
        y, put = h, []
        for m, lines, bw, bh, im in rows:                    # newest at the bottom, the oldest cut at the top
            y -= bh + px(7)
            x = w - bw if m["you"] else 0
            if lines:
                d.rounded_rectangle([x * s_, y * s_, (x + bw) * s_ - 1, (y + bh) * s_ - 1], px(13) * s_,
                                    fill=(166, 140, 255, 74) if m["you"] else (255, 255, 255, 26))
            put.append((lines, x, y, im))
        out = shapes.reduce(s_)
        text = Image.new("RGBA", out.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(text)
        for lines, x, y, im in put:
            for i, ln in enumerate(lines or []):
                d.text((x + px(11), y + px(5) + i * lh), ln, font=self.font, fill=TEXT)
            if not lines:
                top = max(0, -y)
                if top < im.height:
                    text.paste(im.crop((0, top, im.width, im.height)), (x, max(0, y)))
        out.alpha_composite(text)
        return out

    def draw_bar(self):
        import numpy as np
        from PIL import ImageDraw
        c = self.brain.chat
        dict_ = self.brain.dictation.state()
        key = (c.version, c.draft, bool(c.ask_), self.brain.lms.genius.progress() if self.brain.lms.genius.busy else "")
        if self.log_art is None or self.log_art[0] != key:
            art = self.draw_log()
            w, line = self.px(self.BAR_W), self.px(self.BAR_LINE)
            top = art.height + self.px(12) if art else 0
            h = top + line + self.px(12)
            panel, pad = glass((w, h), self.px(22), self.scale)
            if art:
                panel.alpha_composite(art, (pad + self.px(12), pad + self.px(12)))
            self.log_art = (key, panel, pad, h, top)
        _, base, pad, h, top = self.log_art
        panel, w, line = base.copy(), self.px(self.BAR_W), self.px(self.BAR_LINE)
        d = ImageDraw.Draw(panel, "RGBA")
        ly = pad + top + self.px(6)                       # the line you type in
        well = glass_well((w - self.px(12), line), self.scale)
        panel.alpha_composite(well, (pad + self.px(6), ly))
        x0, cy = pad + self.px(20), ly + line / 2
        hearing = dict_["on"] or dict_["busy"]
        shown = dict_["words"] if hearing else self.typed
        while shown and self.font.getlength(shown) > w - self.px(78):
            shown = shown[1:]                                  # long: the end stays in view
        if shown:
            d.text((x0, cy), shown, font=self.font, fill=TEXT, anchor="lm")
        else:
            d.text((x0, cy), ("Listening\u2026" if dict_["on"] else "Writing it down\u2026") if hearing else "Ask buddy\u2026",
                   font=self.font, fill=(240, 238, 246, 120), anchor="lm")
        if not hearing and int((time.monotonic() - self.t0) * 2) % 2 == 0:     # the caret
            cx = x0 + self.font.getlength(shown) + self.px(1)
            d.line([(cx, cy - self.px(9)), (cx, cy + self.px(9))], fill=(201, 167, 255, 255), width=max(1, self.px(1.5)))
        on = round((0.35 + 0.65 * dict_["level"]) * 5) / 5 if dict_["on"] else 0.5 if dict_["busy"] else 0
        if ("mic", on, "small") not in self.icons:
            self.icons["mic", on, "small"] = icon("mic", 28, self.scale, on)
        mic, mpad = self.icons["mic", on, "small"]
        mx = pad + w - self.px(12) - self.px(28)
        panel.alpha_composite(mic, (mx - mpad, round(cy - self.px(14)) - mpad))
        self.mic_spot = (mx - pad + self.px(14), cy - pad)      # from the panel's corner
        fx, fy = self.centre()
        _, wa = monitor((fx, fy))
        x = max(wa[0] + 6, min(wa[2] - w - 6, fx - w // 2))
        top_of_orb = fy - self.px(R + 4)
        y = top_of_orb - h - self.px(8) if top_of_orb - h - self.px(8) >= wa[1] else fy + self.px(R + 46)
        self.bar_at, self.bar_top = (x, y), top
        self.bar.show(np.asarray(panel), x - pad, y - pad)

    def bar_click(self, e):
        """In the mini chat: the mic, or the conversation (opens the whole chat)."""
        x, y = e.x_root - self.bar_at[0], e.y_root - self.bar_at[1]
        if math.hypot(x - self.mic_spot[0], y - self.mic_spot[1]) <= self.px(17):
            self.listen()
        elif y < self.bar_top:
            self.close_bar()
            self.open_app("chat")

    def open_bar(self):
        if self.hidden:
            self.hidden = None                     # asked for: show it now, look again later
            self.face.visible(True)
            self.bubble.visible(True)
        self.hide_bubble()
        self.typed, self.bar_open, self.log_art = "", True, None
        self.draw_bar()
        self.bar.visible(True)
        self.bar.on_top()
        self.u.SetForegroundWindow(self.bar.hwnd)
        self.bar_win.focus_force()

    def maybe_close_bar(self):
        if self.bar_open and self.root.focus_get() is None:
            self.close_bar()

    def close_bar(self):
        if self.bar_open:
            self.bar.visible(False)
            if self.brain.dictation.state()["on"]:
                self.brain.dictation.stop(cancel=True)
        self.typed, self.bar_open = "", False

    def key(self, e):
        if not self.bar_open:
            return
        ctrl = e.state & 0x4
        if e.keysym == "Escape":
            self.close_bar()
            return
        if e.keysym in ("Return", "KP_Enter"):
            self.send()
            return
        if e.keysym == "BackSpace":
            if ctrl:                                   # a word at a time
                words = self.typed.rstrip().split(" ")
                self.typed = " ".join(words[:-1]) + (" " if len(words) > 1 else "")
            else:
                self.typed = self.typed[:-1]
        elif ctrl and e.keysym.lower() == "v":
            try:
                self.typed += " ".join(self.root.clipboard_get().split())
            except Exception:
                pass
        elif e.char and e.char.isprintable() and not ctrl:
            self.typed += e.char
        else:
            return
        self.typed = self.typed[:1000]
        self.draw_bar()

    def send(self):
        """Off it goes; the mini chat stays open for the answer (Esc or a click elsewhere
        closes it, and the answer comes in a bubble)."""
        text, self.typed = self.typed.strip(), ""
        if text.startswith("/scene ") and text[7:].strip() in SCENE_LEN:
            self.scenes.start(text[7:].strip(), by_hand=True)
        elif text:
            self.ask(text)
        self.draw_bar()

    def hotkey(self):
        """Ctrl+Alt+B anywhere opens the typing bar (a message loop of its own: Tk's
        drops thread messages)."""
        u = ctypes.windll.user32
        if not u.RegisterHotKey(None, 1, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("B")):
            log.info("the pet's hotkey %s is taken by another program", HOTKEY)
            return
        msg = wintypes.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                self.invoke()


if sys.platform == "darwin":             # the same pet in a Mac's windows
    import pet_mac
    from pet_mac import HOTKEY, app_in_front, app_view, cursor, fine_clock, fullscreen_app, monitor  # noqa: F811
    Pet = pet_mac.of(Pet, Orb, Face)
