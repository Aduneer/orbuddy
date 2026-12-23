"""One of Buddy's windows on a Mac: a page of the brain in WebKit, the engine every Mac has, so no
particular browser is needed. mac.open_window starts it: window.py URL TITLE WIDTH HEIGHT"""
import sys
from pathlib import Path

import objc
from AppKit import (NSAlert, NSApplication, NSBackingStoreBuffered, NSColor, NSImage, NSMenu, NSMenuItem, NSMakeRect, NSOpenPanel, NSWindow,
                    NSWorkspace)
from Foundation import NSURL, NSBundle, NSObject, NSURLRequest
from PyObjCTools import AppHelper
from WebKit import WKWebView, WKWebViewConfiguration

URL, TITLE, W, H = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
HERE = Path(__file__).resolve().parent


def ours(url):
    return str(url.host() or "") in ("127.0.0.1", "localhost")


class Boss(NSObject):
    def applicationShouldTerminateAfterLastWindowClosed_(self, app):
        return True

    # A link that wants a window of its own: your browser gets it.
    def webView_createWebViewWithConfiguration_forNavigationAction_windowFeatures_(self, view, conf, action, features):
        NSWorkspace.sharedWorkspace().openURL_(action.request().URL())
        return None

    def webView_decidePolicyForNavigationAction_decisionHandler_(self, view, action, decide):
        url = action.request().URL()
        away = action.navigationType() == 0 and str(url.scheme() or "") in ("http", "https") and not ours(url)
        if away:
            NSWorkspace.sharedWorkspace().openURL_(url)
        decide(0 if away else 1)

    def webViewDidClose_(self, view):
        NSApplication.sharedApplication().terminate_(None)

    def webView_runJavaScriptAlertPanelWithMessage_initiatedByFrame_completionHandler_(self, view, message, frame, done):
        a = NSAlert.alloc().init()
        a.setMessageText_(message)
        a.runModal()
        done()

    def webView_runJavaScriptConfirmPanelWithMessage_initiatedByFrame_completionHandler_(self, view, message, frame, done):
        a = NSAlert.alloc().init()
        a.setMessageText_(message)
        a.addButtonWithTitle_("OK")
        a.addButtonWithTitle_("Cancel")
        done(a.runModal() == 1000)

    def webView_runOpenPanelWithParameters_initiatedByFrame_completionHandler_(self, view, params, frame, done):
        p = NSOpenPanel.openPanel()
        p.setAllowsMultipleSelection_(params.allowsMultipleSelection())
        done(p.URLs() if p.runModal() == 1 else None)

    # The camera in the chat: macOS asks you itself; the page is ours, so it needn't ask again.
    def webView_requestMediaCapturePermissionForOrigin_initiatedByFrame_type_decisionHandler_(self, view, origin, frame, kind, decide):
        decide(1 if str(origin.host()) in ("127.0.0.1", "localhost") else 2)


def menus(app):
    """Without an Edit menu, Cmd+C and Cmd+V do nothing."""
    bar = NSMenu.alloc().init()
    for title, items in (("Buddy", (("Hide", "hide:", "h"), ("Close window", "terminate:", "q"))),
                         ("Edit", (("Undo", "undo:", "z"), ("Redo", "redo:", "Z"), ("Cut", "cut:", "x"), ("Copy", "copy:", "c"),
                                   ("Paste", "paste:", "v"), ("Select all", "selectAll:", "a"))),
                         ("Window", (("Close", "performClose:", "w"), ("Minimize", "performMiniaturize:", "m"), ("Reload", "reload:", "r")))):
        top, menu = NSMenuItem.alloc().init(), NSMenu.alloc().initWithTitle_(title)
        for name, action, key in items:
            menu.addItemWithTitle_action_keyEquivalent_(name, action, key)
        top.setSubmenu_(menu)
        bar.addItem_(top)
    app.setMainMenu_(bar)


def main():
    info = NSBundle.mainBundle().infoDictionary()
    info["CFBundleName"] = "Buddy"
    info["CFBundleIdentifier"] = "com.orbuddy.window"       # what WebKit names its folders after: Uninstall finds them
    info["NSAppTransportSecurity"] = {"NSAllowsArbitraryLoads": True}     # the desk buddy speaks plain http. Beside NSAllowsLocalNetworking macOS ignores this one
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(0)
    face = NSImage.alloc().initWithContentsOfFile_(str(HERE.parent / "mac" / "icon.png"))
    if face:
        app.setApplicationIconImage_(face)
    menus(app)
    boss = Boss.alloc().init()
    app.setDelegate_(boss)
    dark = NSColor.colorWithSRGBRed_green_blue_alpha_(0.05, 0.043, 0.086, 1)
    win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(NSMakeRect(0, 0, W, H), 1 | 2 | 4 | 8, NSBackingStoreBuffered, False)
    win.setTitle_(TITLE)
    win.setBackgroundColor_(dark)
    win.setReleasedWhenClosed_(False)
    win.center()
    win.setFrameAutosaveName_("Buddy " + TITLE)
    conf = WKWebViewConfiguration.alloc().init()
    conf.setMediaTypesRequiringUserActionForPlayback_(0)
    conf.preferences().setValue_forKey_(True, "fullScreenEnabled")
    view = WKWebView.alloc().initWithFrame_configuration_(win.contentView().bounds(), conf)
    view.setAutoresizingMask_(2 | 16)
    view.setValue_forKey_(False, "drawsBackground")
    view.setUIDelegate_(boss)
    view.setNavigationDelegate_(boss)
    win.contentView().addSubview_(view)
    view.loadRequest_(NSURLRequest.requestWithURL_(NSURL.URLWithString_(URL)))
    win.makeKeyAndOrderFront_(None)
    win.makeFirstResponder_(view)
    app.activateIgnoringOtherApps_(True)
    AppHelper.runEventLoop()


if __name__ == "__main__":
    main()
