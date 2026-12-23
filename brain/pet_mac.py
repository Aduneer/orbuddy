"""The pet's windows on a Mac (pet.py has the pet itself: how it looks, moves and what it does).
Three panels that never take the keyboard, except the typing bar, float over everything on every
desktop, with the picture's own transparency. A Mac allows windows only on a program's main
thread, so that's where it all runs, between the menu bar icon's own work.

pet.py counts in pixels from the top left, a Mac in points from the bottom left: S pixels are a point."""

import ctypes
import logging
import math
import threading
import types

import objc
import Quartz
from AppKit import NSBackingStoreBuffered, NSColor, NSMakePoint, NSMakeRect, NSMenu, NSMenuItem, NSPanel, NSScreen, NSView, NSWorkspace
from Foundation import NSData, NSObject
from PyObjCTools import AppHelper

import mac

log = logging.getLogger("brain")
HOTKEY = "\u2303\u2325B"                    # control, option, B
S = 2.0
SRGB = Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB)


def top():
    """The main screen's height in points: where the other way of counting starts."""
    return NSScreen.screens()[0].frame().size.height


def rect_px(r):
    """A Mac's rectangle as (left, top, right, bottom) in pixels."""
    h = top()
    return (round(r.origin.x * S), round((h - r.origin.y - r.size.height) * S),
            round((r.origin.x + r.size.width) * S), round((h - r.origin.y) * S))


def monitor(point=None, hwnd=None):
    """(the screen a point is on, or the nearest; what the menu bar and the Dock leave of it)."""
    def far(s):
        a = rect_px(s.frame())
        return math.hypot(max(a[0] - point[0], 0, point[0] - a[2] + 1), max(a[1] - point[1], 0, point[1] - a[3] + 1))
    s = min(NSScreen.screens(), key=far)
    return rect_px(s.frame()), rect_px(s.visibleFrame())


def cursor():
    p = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
    return round(p.x * S), round(p.y * S)


def fullscreen_app(ours):
    return False                                  # those have a desktop of their own, and the pet isn't on it


def fine_clock(on):
    pass


def app_in_front():
    p, front = mac.WINDOWS.get("Buddy"), NSWorkspace.sharedWorkspace().frontmostApplication()
    return bool(p and p.poll() is None and front and front.processIdentifier() == p.pid)


def app_view(title="Buddy", inner=(0, 0), dpr=1.0):
    """Where the app window's page is on the screen (left, top, width, height), else None."""
    p = mac.WINDOWS.get(title)
    if not p or p.poll() is not None or not inner[0]:
        return None
    for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly, 0) or []:
        b = w.get("kCGWindowBounds") or {}
        if w.get("kCGWindowOwnerPID") == p.pid and abs(b.get("Width", 0) - inner[0]) < 3 and b.get("Height", 0) >= inner[1]:
            return (round(b["X"] * S), round((b["Y"] + b["Height"] - inner[1]) * S), round(inner[0] * S), round(inner[1] * S))
    return None


class Panel(NSPanel):
    def canBecomeKeyWindow(self):
        return bool(getattr(self, "types", False))

    def canBecomeMainWindow(self):
        return False

    def constrainFrameRect_toScreen_(self, r, screen):
        return r                                  # it may hang over an edge


class Canvas(NSView):
    """Shows the picture, and passes on the mouse and the keys as pet.py knows them from Tk."""

    def acceptsFirstMouse_(self, e):
        return True

    def acceptsFirstResponder(self):
        return True

    def tell(self, what, e, **more):
        f = getattr(self, "on", {}).get(what)
        if f:
            x, y = cursor()
            try:
                f(types.SimpleNamespace(x_root=x, y_root=y, x=x, y=y, event=e, **more))
            except Exception:
                log.exception("the pet: %s", what)

    tell = objc.python_method(tell)

    def mouseDown_(self, e):
        if e.modifierFlags() & (1 << 18):         # control and a click is a right click
            self.tell("menu", e)
        else:
            self.tell("double" if e.clickCount() == 2 and "double" in getattr(self, "on", {}) else "press", e)

    def mouseDragged_(self, e):
        self.tell("drag", e)

    def mouseUp_(self, e):
        self.tell("release", e)

    def rightMouseDown_(self, e):
        self.tell("menu", e)

    def keyDown_(self, e):
        self.key(e, bool(e.modifierFlags() & (1 << 19 | 1 << 20)) and e.keyCode() == 51)

    def performKeyEquivalent_(self, e):
        if e.modifierFlags() & (1 << 20):         # cmd
            self.key(e, True)
            return True
        return False

    @objc.python_method
    def key(self, e, ctrl):
        c = str(e.characters() or "")
        name = {53: "Escape", 36: "Return", 76: "Return", 51: "BackSpace"}.get(e.keyCode(), c)
        if len(c) == 1 and 0xF700 <= ord(c) <= 0xF8FF:         # arrows and the like
            c = ""
        self.tell("key", e, keysym=name, char=c if len(name) == len(c) else "", state=4 if ctrl else 0)


class Watch(NSObject):
    def windowDidResignKey_(self, note):
        self.f()


class Layer:
    """As pet.py's: a window that shows an RGBA picture as it is; clicks fall through where it's see-through."""

    def __init__(self, on, keys=False):
        self.win = Panel.alloc().initWithContentRect_styleMask_backing_defer_(NSMakeRect(-9000, -9000, 1, 1), 1 << 7, NSBackingStoreBuffered, False)
        w = self.win
        w.types = keys
        w.setOpaque_(False)
        w.setBackgroundColor_(NSColor.clearColor())
        w.setHasShadow_(False)
        w.setLevel_(25)                           # over the Dock too
        w.setFloatingPanel_(True)
        w.setLevel_(25)
        w.setHidesOnDeactivate_(False)
        w.setReleasedWhenClosed_(False)
        w.setAnimationBehavior_(2)                # none
        w.setCollectionBehavior_(1 | 1 << 4 | 1 << 6)       # on every desktop, stays put, not in cmd+`
        self.view = Canvas.alloc().initWithFrame_(NSMakeRect(0, 0, 1, 1))
        self.view.on = on
        self.layer = Quartz.CALayer.layer()
        self.view.setLayer_(self.layer)
        self.view.setWantsLayer_(True)
        w.setContentView_(self.view)
        w.makeFirstResponder_(self.view)
        self.hwnd = w.windowNumber()
        self.size, self.at, self.alpha, self.through = None, (0, 0), None, None

    def show(self, rgba, x, y):
        import numpy as np
        h, w = rgba.shape[:2]
        a = rgba[..., 3:4].astype(np.uint16)
        out = np.empty((h, w, 4), np.uint8)
        out[..., :3] = (rgba[..., :3].astype(np.uint16) * a // 255).astype(np.uint8)
        out[..., 3] = rgba[..., 3]
        self.alpha = out[..., 3]
        data = out.tobytes()
        pic = Quartz.CGImageCreate(w, h, 8, 32, w * 4, SRGB, Quartz.kCGImageAlphaPremultipliedLast,
                                   Quartz.CGDataProviderCreateWithCFData(NSData.dataWithBytes_length_(data, len(data))), None, True, 0)
        self.size, self.at = (w, h), (int(x), int(y))
        Quartz.CATransaction.begin()
        Quartz.CATransaction.setDisableActions_(True)
        self.win.setFrame_display_(NSMakeRect(x / S, top() - (y + h) / S, w / S, h / S), False)
        self.layer.setContents_(pic)
        Quartz.CATransaction.commit()
        self.aim()

    def aim(self):
        """Clicks are ours only on something you can see."""
        x, y = cursor()
        i, j = x - self.at[0], y - self.at[1]
        hit = self.size and 0 <= i < self.size[0] and 0 <= j < self.size[1] and self.alpha[j, i] > 12
        if self.through != (not hit) and not Quartz.CGEventSourceButtonState(0, 0):       # not in the middle of a drag
            self.through = not hit
            self.win.setIgnoresMouseEvents_(self.through)

    def rect(self):
        w, h = self.size or (0, 0)
        return self.at[0], self.at[1], self.at[0] + w, self.at[1] + h

    def visible(self, on):
        self.win.orderFrontRegardless() if on else self.win.orderOut_(None)

    def on_top(self):
        if self.win.isVisible():
            self.win.orderFrontRegardless()


class Chosen(NSObject):
    def pick_(self, item):
        self.do[item.tag()]()


def font(px, weight):
    from PIL import ImageFont
    for name, i in (("/System/Library/Fonts/HelveticaNeue.ttc", 10 if weight else 0), ("/System/Library/Fonts/Helvetica.ttc", 1 if weight else 0),
                    ("/System/Library/Fonts/SFNS.ttf", 0)):
        try:
            return ImageFont.truetype(name, px, index=i)
        except OSError:
            pass
    return ImageFont.load_default(px)


def of(Pet, Orb, Face):
    """pet.py's Pet with these windows."""

    class MacPet(Pet):
        def start(self):
            AppHelper.callAfter(self.run)

        def run(self):
            global S
            try:
                S = self.scale = min(2.0, max(1.5, max(s.backingScaleFactor() for s in NSScreen.screens())))
                self.build()
            except Exception:
                log.exception("the pet couldn't start")
                return
            self.ok = True
            self.hotkey()
            self.tick()

        def build(self):
            self.font, self.small = font(self.px(13.5), 0), font(self.px(11), 1)
            self.root = types.SimpleNamespace(
                after=self.after, destroy=lambda: None,
                focus_get=lambda: self.bar if self.bar.win.isKeyWindow() else None, clipboard_get=lambda: mac.clip_text())
            self.face = Layer({"press": self.press, "drag": self.drag, "release": self.release, "menu": self.menu,
                               "double": lambda e: self.open_app("chat")})
            self.bubble = Layer({"press": lambda e: (self.open_app("chat"), self.hide_bubble())})
            self.bar = Layer({"press": self.bar_click, "key": self.key}, keys=True)
            self.watch = Watch.alloc().init()
            self.watch.f = lambda: self.root.after(200, self.maybe_close_bar)
            self.bar.win.setDelegate_(self.watch)
            self.hwnd, self.bhwnd = self.face.hwnd, self.bubble.hwnd
            self.orb, self.eyes = Orb(self.scale), Face()
            self.x, self.y = self.home()
            self.drag_from = None
            self.hide_bubble()

        def after(self, ms, f):
            """With nothing going on it floats at 20 pictures a second instead of 30: less of your battery."""
            still = f == self.tick and not (self.flight or self.hover or self.bar_open or self.bubble_text or self.scenes.name
                                            or self.talking(self.last))
            AppHelper.callLater((ms + 17 if still else ms) / 1000, f)

        def home(self):
            pos, (w, h) = self.host.CONFIG.get("pet_pos"), (self.orb.w, self.orb.h)
            if pos and len(pos) == 2:
                x, y = int(pos[0]), int(pos[1])
                _, wa = monitor((x + w // 2, y + h // 2))
                if wa[0] - w // 3 <= x <= wa[2] - w * 2 // 3 and wa[1] - h // 3 <= y <= wa[3] - h // 2:
                    return x, y
            _, wa = monitor((1, 1))
            return wa[2] - w - self.px(16), wa[3] - h + self.px(4)

        def update(self):
            super().update()
            for layer in (self.face, self.bubble, self.bar):
                if layer.size and layer.win.isVisible():
                    layer.aim()
            if not self.hidden and self.over(self.face.rect()) and not self.flight:
                self.rub(types.SimpleNamespace(x=cursor()[0]))

        def open_bar(self):
            if self.hidden:
                self.hidden = None                     # asked for: show it now, look again later
                self.face.visible(True)
                self.bubble.visible(True)
            self.hide_bubble()
            self.typed, self.bar_open, self.log_art = "", True, None
            self.draw_bar()
            self.bar.win.makeKeyAndOrderFront_(None)
            self.bar.win.makeFirstResponder_(self.bar.view)

        def menu(self, e):
            b, do, chosen = self.brain, [], Chosen.alloc().init()
            chosen.do = do

            def add(m, label, f):
                i = m.addItemWithTitle_action_keyEquivalent_(label, "pick:", "")
                i.setTarget_(chosen)
                i.setTag_(len(do))
                do.append(f)
            m, tricks = NSMenu.alloc().init(), NSMenu.alloc().init()
            add(m, f"Say something  ({HOTKEY})", self.open_bar)
            for n, label in (("teleport", "Teleport"), ("fly", "Chase a fly"), ("nodoff", "Nod off"), ("peek", "Peek"),
                             ("whistle", "Whistle"), ("sneeze", "Sneeze")):
                add(tricks, label, lambda n=n: self.scenes.start(n, by_hand=True))
            sub = m.addItemWithTitle_action_keyEquivalent_("Do a trick", None, "")
            m.setSubmenu_forItem_(tricks, sub)
            add(m, "Open the chat", lambda: self.open_app("chat"))
            live = b.live_talk.busy()
            add(m, "Stop live talk" if live else "Live talk (opens a window)",
                lambda: threading.Thread(target=b.live_talk.stop if live else b.live_talk.start, daemon=True).start())
            add(m, "Settings", lambda: self.open_app("general"))
            m.addItem_(NSMenuItem.separatorItem())
            add(m, "Hide the pet (the menu bar brings it back)", lambda: self.set_on(False))
            self.drag_from = self.pressed = None
            m.popUpMenuPositioningItem_atLocation_inView_(None, NSMakePoint(e.x_root / S, top() - e.y_root / S), None)

        def hotkey(self):
            """Control, option and B anywhere: the one way that needs no permission to watch the keyboard."""
            class Kind(ctypes.Structure):
                _fields_ = [("cls", ctypes.c_uint32), ("kind", ctypes.c_uint32)]

            class Id(ctypes.Structure):
                _fields_ = [("sig", ctypes.c_uint32), ("id", ctypes.c_uint32)]
            c, p = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon"), ctypes.c_void_p
            call = ctypes.CFUNCTYPE(ctypes.c_int32, p, p, p)
            c.GetApplicationEventTarget.restype = p
            c.InstallEventHandler.argtypes = [p, call, ctypes.c_ulong, ctypes.POINTER(Kind), p, p]
            c.RegisterEventHotKey.argtypes = [ctypes.c_uint32, ctypes.c_uint32, Id, p, ctypes.c_uint32, ctypes.POINTER(p)]

            def pressed(*_):
                self.invoke()
                return 0
            self.hot = call(pressed), p()                 # kept: the Mac calls it later
            at = c.GetApplicationEventTarget()
            bad = c.InstallEventHandler(at, self.hot[0], 1, ctypes.byref(Kind(0x6B657962, 5)), None, None) or \
                c.RegisterEventHotKey(11, 0x1000 | 0x0800, Id(0x42554459, 1), at, 0, ctypes.byref(self.hot[1]))
            if bad:
                log.info("the pet's hotkey %s is taken by another program (%s)", HOTKEY, bad)

    return MacPet
