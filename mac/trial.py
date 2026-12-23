"""Uses Buddy like someone new, on a Mac: python3 mac/trial.py [part ...]. For the test runs on GitHub's Macs;
it downloads the model and the voice (5 GB) and changes the settings of the copy it's in."""
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BRAIN = Path(__file__).resolve().parent.parent / "brain"
OUT = Path("/tmp/shots")
OUT.mkdir(exist_ok=True)
BASE = "http://127.0.0.1:47814"
T0 = time.monotonic()


def say(*a):
    print(f"[{time.monotonic() - T0:5.0f}]", *a, flush=True)


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=20) as r:
        return r.read().decode()


def post(path, body):
    r = urllib.request.Request(BASE + path, json.dumps(body).encode(), {"Content-Type": "application/json", "X-Token": TOKEN})
    try:
        with urllib.request.urlopen(r, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        say("refused:", path, body, e.code, e.read()[:300])


def shot(name):
    subprocess.run(["screencapture", "-x", str(OUT / f"{name}.png")])


def wait(what, f, secs):
    t = time.monotonic()
    while time.monotonic() - t < secs:
        try:
            v = f()
            if v:
                say(f"{what}: yes, after {time.monotonic() - t:.0f} s")
                return v
        except OSError:
            pass
        time.sleep(1)
    say(f"FAILED {what}: not in {secs} s")


def setup(parts):
    post("/api/setup", {"parts": parts})
    time.sleep(1)
    s = wait("set up " + "+".join(parts), lambda: (lambda u: not u["busy"] and u)(json.loads(get("/api/state"))["setup"]), 900)
    if s:
        say({k: s[k] for k in ("error", "chat", "voice", "caramel", "hw", "advice")})


def ask(text, secs=120):
    n = len(json.loads(get("/api/chat"))["msgs"])
    t = time.monotonic()
    post("/api/ask", {"text": text})
    time.sleep(0.5)
    while time.monotonic() - t < secs:
        c = json.loads(get("/api/chat"))
        if len(c["msgs"]) > n and not c["waiting"]:
            return say(f"asked {text!r}: {time.monotonic() - t:.1f} s:", json.dumps(c["msgs"][n:])[:500])
        time.sleep(0.3)
    say(f"FAILED {text!r}: no answer in {secs} s; the chat:", json.dumps(json.loads(get("/api/chat")))[:900])


if not wait("Buddy is up", lambda: get("/"), 25):
    sys.exit(1)
TOKEN = re.search(r'TOKEN = "([^"]+)"', get("/"))[1]
parts = sys.argv[1:]
time.sleep(4)
with urllib.request.urlopen(BASE + "/meet/hi.mp3") as r:
    say("the welcome's voice:", r.headers["Content-Type"], len(r.read()))
shot("1-first")
if "models" in parts:
    setup(["chat", "voice"])
    post("/api/set", {"key": "welcomed", "value": True})
    ask("What is the capital of France?")
    ask("What's 17% of 240?")
    ask("open calculator")
    time.sleep(2)
    shot("2-chat")
    post("/api/do", {"action": "live_start"})
    wait("live talk is up", lambda: urllib.request.urlopen("http://127.0.0.1:47815/", timeout=2).read(1), 120)
    time.sleep(5)
    shot("3-live")
    post("/api/do", {"action": "live_stop"})
    time.sleep(6)
if "models" in parts:
    for pane in ("setup", "general", "laptop"):
        w = subprocess.Popen([str(BRAIN / ".venv/bin/python"), str(BRAIN / "window.py"), f"{BASE}/#{pane}", "Look", "980", "700"])
        time.sleep(4)
        shot("4-" + pane)
        w.terminate()
if "caramel" in parts:
    setup(["caramel"])
    post("/api/set", {"key": "voice", "value": "caramel-2-female"})
    ask("Tell me one happy sentence about snow.")
    time.sleep(12)
if "pics" in parts:
    post("/api/set", {"key": "welcomed", "value": True})
    setup(["pictures"])
    for k, v in (("draw_rewrite", False), ("draw_open", False), ("draw_size", "small"), ("draw_quality", "quick"), ("draw_free", True)):
        post("/api/set", {"key": k, "value": v})
    for what in ("a small glass robot on a snowy window sill, warm light",):
        t = time.monotonic()
        post("/api/image", {"prompt": what})
        time.sleep(2)
        wait("a picture", lambda: not json.loads(get("/api/images"))["making"], 900)
        i = json.loads(get("/api/images"))
        say("error:", i["error"], "pictures:", len(i.get("images") or i.get("items") or []))
        say(subprocess.run("ps -axo rss,command | grep sd-server | grep -v grep | cut -c1-60; vm_stat | grep -iE 'wired|compress|swapouts'; sysctl vm.swapusage", shell=True, capture_output=True, text=True).stdout)
    subprocess.run("find ~/Documents/Buddy -name '*.png' -newer /tmp/before -size +60k | head -3 | while read f; do cp \"$f\" /tmp/shots/pic-$(basename \"$f\" | tr ' ' '_'); done", shell=True)
if "pet" in parts:                       # a stand-in desk buddy with a name like a router gives it: does the window show its dashboard?
    import http.server
    import threading
    asked = []

    class Desk(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<body style='background:#264;color:#fff;font:40px sans-serif'>the desk buddy's page")

        def log_message(self, *a):
            pass
    ip = subprocess.run("ipconfig getifaddr en0 || ifconfig | awk '/inet 1[079]/{print $2;exit}'", shell=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(f"echo '{ip} buddy.trial.box' | sudo tee -a /etc/hosts >/dev/null", shell=True)
    threading.Thread(target=http.server.ThreadingHTTPServer(("0.0.0.0", 8099), Desk).serve_forever, daemon=True).start()
    win = Path("brain/window.py").read_text(encoding="utf-8")
    old = Path("brain/window_old.py")
    old.write_text(win.replace('{"NSAllowsArbitraryLoads"', '{"NSAllowsLocalNetworking": True, "NSAllowsArbitraryLoads"'), encoding="utf-8")
    for f in ("window_old.py", "window.py"):
        asked.clear()
        w = subprocess.Popen(["brain/.venv/bin/python", "brain/" + f, "http://buddy.trial.box:8099/", "Desk", "500", "300"])
        time.sleep(5)
        say("the desk buddy's page in", f, "at", ip, "asked for:", asked)
        shot("4-desk-" + f[:-3])
        w.terminate()
    old.unlink()
if "pet" in parts:                       # quit and open again at once: the same port, and never live talk's
    for i in range(2):
        subprocess.run(["pkill", "-f", "buddy_brain.py"])
        for _ in range(40):
            if subprocess.run(["pgrep", "-f", "buddy_brain.py"], capture_output=True).returncode:
                break
            time.sleep(0.25)
        subprocess.run(["open", str(Path.home() / "Applications/Buddy.app")])
        time.sleep(6)
        say("opened again:", subprocess.run("grep 'settings window on' brain/brain.log | tail -1", shell=True, capture_output=True, text=True).stdout.strip())
    TOKEN = re.search(r'TOKEN = "([^"]+)"', get("/"))[1]        # a new one at every start
if "pet" in parts:                       # its flight out of the window, home, a bubble, the mini chat and the hotkey
    post("/api/set", {"key": "welcomed", "value": True})
    subprocess.run(["pkill", "-f", "window.py"])
    time.sleep(5)
    shot("5-pet")
    subprocess.run(["open", str(Path.home() / "Applications/Buddy.app")])         # the window again, past the welcome
    time.sleep(5)
    w, h = 900, 680
    p = post("/api/pet", {"act": "in", "w": w, "h": h, "dpr": 1})
    say("in the app:", p)
    subprocess.Popen("i=0; while [ $i -lt 48 ]; do screencapture -x /tmp/shots/6-fly-$(printf %02d $i).png; i=$((i+1)); done", shell=True)
    time.sleep(0.3)
    say("out:", post("/api/pet", {"act": "out", "x": 450, "y": 250, "w": w, "h": h, "dpr": 1, "face": [24, 22, 0, 0], "bubble": "Out here, there's more room."}))
    time.sleep(6)
    shot("7-home")
    say("hotkey:", subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 11 using {control down, option down}'], capture_output=True, text=True).stderr.strip()[:200])
    time.sleep(1)
    subprocess.run(["osascript", "-e", 'tell application "System Events" to keystroke "hello there"'], capture_output=True)
    time.sleep(1)
    shot("8-minichat")
    subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 53'], capture_output=True)
    post("/api/do", {"action": "stop"})
    say("load:", subprocess.run("ps -axo %cpu,command | grep buddy_brain | grep -v grep; top -l 2 -s 3 -stats pid,cpu,command | grep -i python | tail -4", shell=True, capture_output=True, text=True).stdout)
if "net" in parts:                       # an address in this network: does macOS ask, and in whose name?
    here = subprocess.run("ipconfig getifaddr $(route -n get default | awk '/interface/{print $2}')", shell=True, capture_output=True, text=True).stdout.strip()
    gate = subprocess.run("route -n get default | awk '/gateway/{print $2}'", shell=True, capture_output=True, text=True).stdout.strip()
    for at in (gate, here.rsplit(".", 1)[0] + ".231"):
        post("/api/set", {"key": "buddy", "value": "http://" + at})
        time.sleep(8)
        s = json.loads(get("/api/state"))
        say("desk buddy at", at, "from", here, ":", s["buddy_ok"], repr(s.get("buddy_why")))
        shot("5-net-" + at.rsplit(".", 1)[1])
o = json.loads(get("/api/options"))
say("outputs", o["outputs"], "inputs", o["inputs"], "voices", [v[0] for v in o["voices"]][:20])
say("apps", len(o["installed_apps"]))
