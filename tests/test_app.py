"""Settings, Memory, and a PC with nothing of Buddy's on it."""

import json
import subprocess
import sys
import tempfile
import threading
import types
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

import sandbox  # first
import buddy_brain as bb
import appchat
import engine
import memory

VAULT = sandbox.HOME / "Documents" / "Buddy"


def files():
    return sorted(p.name for p in VAULT.rglob("*") if p.is_file())


def fresh(code):
    """A start of its own, in the same sandbox: what it prints."""
    r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); " + code, str(sandbox.BRAIN)],
                       capture_output=True, text=True, encoding="utf-8", creationflags=bb.NO_WINDOW)
    if r.returncode:
        raise AssertionError(r.stderr)
    return r.stdout.strip()


class Case(unittest.TestCase):
    def setUp(self):
        self.addCleanup(bb.CONFIG.update, dict(bb.CONFIG))
        self.addCleanup(bb.CONFIG_FILE.unlink, True)
        self.addCleanup(bb.installer.shutil.rmtree, VAULT, True)
        self.addCleanup(bb.installer.shutil.rmtree, sandbox.BRAIN / "chats", True)


class Sandboxed(Case):
    def test_nothing_real(self):
        for p in (bb.HERE, bb.CONFIG_FILE, engine.BUDDY, engine.LM_MODELS, memory.vault(bb.CONFIG), Path(bb.CONFIG["lms"]), *([] if bb.mac.MAC else [Path(bb.CONFIG["bionic_exe"])])):
            self.assertTrue(p.is_relative_to(sandbox.ROOT), p)


class Config(Case):
    def test_first_start(self):
        """What a stranger gets: nothing online or on Discord, no server, no address, no model claimed."""
        c = bb.CONFIG
        for k in ("buddy", "server", "server_key", "llama_dir", "models_dir"):
            self.assertEqual(c[k], "", k)
        for k in ("discord", "discord_first", "discord_draw", "own_engine", "welcomed"):
            self.assertIs(c[k], False, k)
        self.assertEqual((c["memory"], c["discord_servers"], c["model"]), (True, [], "google/gemma-4-e2b"))
        self.assertEqual(bb.voice_kind(c["voice"]), "robot")            # one of Windows' own: it's there

    def test_kept_over_a_restart(self):
        bb.CONFIG_FILE.write_text('{"mine": 1}', encoding="utf-8")
        bb.save_setting("mode", "zen")
        self.assertEqual(json.loads(bb.CONFIG_FILE.read_text(encoding="utf-8")), {"mine": 1, "mode": "zen"})
        self.assertEqual(fresh("import buddy_brain as b; print(b.CONFIG['mode'], b.CONFIG['memory'])"), "zen True")

    def test_several_at_once(self):
        ts = [threading.Thread(target=bb.save_setting, args=(f"k{i}", i)) for i in range(20)]
        [t.start() for t in ts], [t.join() for t in ts]
        self.assertEqual(len(json.loads(bb.CONFIG_FILE.read_text(encoding="utf-8"))), 20)

    def test_broken_file_still_starts(self):
        """Half written, or a typo: it starts with the defaults, says so in the log, and leaves the file to you."""
        for bad in ('{"mode": "zen"', "[]", ""):
            bb.CONFIG_FILE.write_text(bad, encoding="utf-8")
            self.assertEqual(fresh("import buddy_brain as b; b.save_setting('mode', 'noir'); print(bool(b.CONFIG_BAD))"), "True")
            self.assertEqual(bb.CONFIG_FILE.read_text(encoding="utf-8"), bad)
        self.assertIn("config.json doesn't parse", (sandbox.BRAIN / "brain.log").read_text(encoding="utf-8"))

    def test_notepads_mark(self):
        bb.CONFIG_FILE.write_text('{"mode": "zen"}', encoding="utf-8-sig")
        self.assertEqual(fresh("import buddy_brain as b; print(b.CONFIG['mode'])"), "zen")


class Window(Case):
    """The settings window's server, without a brain behind it."""

    def setUp(self):
        super().setUp()
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.brain = types.SimpleNamespace(topics=[], live_talk=mock.Mock(), refresh_menu=None, notify=lambda: None)
        with mock.patch.object(bb, "SETTINGS_PORTS", (port,)):
            self.it = bb.Settings(self.brain)
        self.addCleanup(self.it.server.server_close)
        self.addCleanup(self.it.server.shutdown)

    def post(self, path, body, **head):
        req = urllib.request.Request(f"http://127.0.0.1:{self.it.port}{path}", json.dumps(body).encode(), {"X-Token": self.it.token, **head})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read().decode()

    def test_memory_off_saves_no_name(self):
        """The welcome's name goes this way, and so does the Memory page's box."""
        self.it.set("memory", False)
        code, said = self.post("/api/memory", {"add": "My name is Sam"})
        self.assertEqual(code, 400)
        self.assertIn("Memory is off", said)
        self.assertEqual(files(), [])

    def test_memory_on_saves_it(self):
        code, m = self.post("/api/memory", {"add": "My name is Sam"})
        self.assertEqual((code, m["facts"][0]["text"]), (200, "My name is Sam"))
        self.it.set("memory", False)                                  # deleting still works with it off
        self.assertEqual(self.post("/api/memory", {"drop": "My name is Sam"})[1]["facts"], [])

    def test_no_dream_of_what_was_said_before(self):
        self.brain.topics = [("today", "a secret")]
        self.it.set("memory", False)
        self.assertEqual(self.brain.topics, [])

    def test_new_server_new_key(self):
        bb.CONFIG.update(server="https://a.example", server_key="k" * 9)
        self.brain.lms, self.brain.poke = types.SimpleNamespace(), threading.Event()
        self.it.set("server", "https://a.example/v1")
        self.assertEqual(bb.CONFIG["server_key"], "k" * 9)
        self.it.set("server", "https://b.example")
        self.assertEqual((bb.CONFIG["server"], bb.CONFIG["server_key"]), ("https://b.example", ""))
        # a key written into the file while Buddy runs, which it hasn't read yet
        bb.CONFIG_FILE.write_text(json.dumps({"server": "https://b.example", "server_key": "k" * 9}), encoding="utf-8")
        self.it.set("server", "https://c.example")
        self.assertEqual(json.loads(bb.CONFIG_FILE.read_text(encoding="utf-8"))["server_key"], "")

    def test_only_the_page_may_change_things(self):
        self.assertEqual(self.post("/api/memory", {"add": "x y z"}, **{"X-Token": "guess"})[0], 403)
        self.assertEqual(self.post("/api/memory", {"add": "x y z"}, Host="evil.example")[0], 403)
        self.assertEqual(files(), [])


class Private(Case):
    """What may leave this computer, and when the clipboard is read."""

    def test_clipboard_when_asked(self):
        for q in ("what's on my clipboard?", "summarise what I copied", "make what I copied politer", "with what I copied: plan my week",
                  "what does my clipboard say", "translate my clipboard", "I just copied an error, what does it mean?", "what did I just copy?",
                  "what do you think of the text I copied?", "can you explain the thing i copied", "write what I copied in Notepad",
                  "read my clipboard", "proofread my clipboard", "Rephrase my clipboard", "make my clipboard more polite", "can you read my clipboard?",
                  "I don't understand what I copied, explain it", "fix what I copied but don't change the tone", "why doesn't the code I copied work?",
                  "can you see what I copied?", "i can't read what I copied, can you translate it?", "what does the error I copied mean, i can't find it", "fix the code I just copied", "turn what\u2019s on the clipboard into bullet points", "what i copied"):
            self.assertTrue(bb.desktop.clip_ask(q), q)

    def test_clipboard_not_for_the_word(self):
        for q in ("What is a clipboard?", "what's the clipboard", "how does the clipboard work?", "how do I clear my clipboard?",
                  "where is my clipboard", "tell me about clipboard history", "write a poem about a clipboard", "copy that to my clipboard",
                  "put the answer on the clipboard", "don't read my clipboard", "i copied my homework from a friend, what now?",
                  "the essay I copied got me in trouble", "buy a clipboard", "Don't read what I copied", "Don\u2019t summarize what I copied", "do not use the text I copied", "please never look at what I copied",
                  "Can other apps read my clipboard?", "do you read my clipboard?", "are you reading what I copied?", "which apps can see my clipboard?",
                  "is it safe to have passwords on my clipboard?", "stop reading my clipboard", "I don't want you to read what I copied", "I don't like you reading my clipboard", "forget what I copied, tell me a joke",
                  "plan my day without looking at what I copied", "write it without using what I copied", "don't make what I copied longer", "is my clipboard private?", "clean up my clipboard", "is clipboard one word?", "can you see without the clipboard?"):
            self.assertFalse(bb.desktop.clip_ask(q), q)

    def test_screen(self):
        for q in ("what's on my screen?", "can you see my screen?", "look at my screen and don't judge", "what does this error mean?",
                  "I don't get this, what's on my screen?", "I can't see what's on my screen, help", "i don't see the button on my screen, where is it?", "explain the graph on my screen"):
            self.assertTrue(bb.desktop.screen_ask(q), q)
        for q in ("don't look at my screen", "never look at my screen", "do you look at my screen?", "can other apps look at my screen?",
                  "stop looking at my screen", "I don't want you to look at my screen", "Don\u2019t tell anyone what's on my screen", "lock my screen"):
            self.assertFalse(bb.desktop.screen_ask(q), q)

    def test_key_stays_with_its_server(self):
        lms = bb.Lms.__new__(bb.Lms)
        bb.CONFIG.update(server="https://a.example", server_key="k" * 9)
        self.assertEqual(lms._req("https://a.example", "/v1/models").unredirected_hdrs.get("Authorization"), "Bearer " + "k" * 9)
        for other in ("http://127.0.0.1:18092", "https://a.example.evil.test", "https://b.example"):
            r = lms._req(other, "/v1/models")
            self.assertFalse(r.has_header("Authorization"), other)

    def test_far_server(self):
        for url, far in (("", False), ("http://127.0.0.1:11434", False), ("http://localhost:1234", False),
                         ("http://192.168.1.5:8000", True), ("https://127.0.0.1.example", True), ("https://a.example/x", True)):
            bb.CONFIG["server"] = url
            self.assertEqual(bb.far_server(), far, url)

    def test_drafts_stay_here(self):
        lms = mock.Mock(**{"own.return_value": False, "loaded_ids.return_value": ["m"], "chat.return_value": {"content": "is the weather"}})
        b = types.SimpleNamespace(loaded=True, busy=False, painting=False, history=[], lms=lms, chat=mock.Mock(**{"pending.return_value": False}))
        bb.CONFIG.update(autocomplete=True, server="http://127.0.0.1:11434")
        self.assertEqual(bb.Brain.complete(b, "tell me what"), "is the weather")
        lms.chat.reset_mock()
        bb.CONFIG["server"] = "https://a.example"
        self.assertEqual(bb.Brain.complete(b, "tell me what"), "")
        lms.chat.assert_not_called()


class MemoryOff(Case):
    def chats(self):
        return "".join(f.read_text(encoding="utf-8") for f in (sandbox.BRAIN / "chats").glob("*.json"))

    def test_chats(self):
        """Nothing said with it off is written, not then and not once it's on again."""
        c = appchat.Chat(sandbox.BRAIN / "chats", lambda: bb.CONFIG["memory"])
        c.add(True, "before")
        bb.CONFIG["memory"] = False
        c.add(True, "secret question")
        c.add(False, "secret answer")
        bb.CONFIG["memory"] = True
        c.add(False, "late answer to the secret question")
        c.add(True, "after")
        text = self.chats()
        self.assertTrue("before" in text and "after" in text)
        self.assertNotIn("secret", text)

    def test_what_was_on_its_way(self):
        """Switched off and on again while it was answering: that answer isn't written down."""
        at = memory.since(bb.CONFIG)
        self.assertTrue(memory.still(bb.CONFIG, at))
        memory.switched()
        self.assertFalse(memory.still(bb.CONFIG, at))
        self.assertIsNone(memory.since({"memory": False}))


    def test_live_talk(self):
        """The same for its own file, and Forget empties that."""
        import live_talk as lt
        self.addCleanup(lt.HISTORY.clear)
        self.addCleanup(lt.OLD.clear)
        with mock.patch.object(lt, "LIVE", [True]):
            lt.note_said("before", "ok", memory.since(bb.CONFIG))
            lt.save_memory()
            bb.CONFIG["memory"] = False
            memory.switched()
            lt.note_said("secret", "ok", memory.since(bb.CONFIG))
            lt.save_memory()
            bb.CONFIG["memory"] = True
            memory.switched()
            lt.note_said("after", "ok", memory.since(bb.CONFIG))
            lt.save_memory()
            text = lt.MEMORY_FILE.read_text(encoding="utf-8")
            self.assertTrue("before" in text and "after" in text)
            self.assertNotIn("secret", text)
            lt.HISTORY.clear()
            lt.save_memory()
            self.assertFalse(lt.MEMORY_FILE.exists())


class CleanPC(Case):
    """No LM Studio, no models, no voice: it says what to do, and claims nothing."""

    def test_nothing_found(self):
        self.assertEqual((engine.llama(), engine.libs(), engine.kokoro(), list(engine.models())), (None, None, None, []))
        self.assertFalse(bb.lm_studio())

    def test_a_question_points_to_set_up(self):
        with self.assertRaisesRegex(bb.NoModel, "Set up"), mock.patch.object(bb, "server_port", return_value=9):     # not the LM Studio of whoever runs this
            bb.Lms().ensure_server()

    def test_set_up_doesnt_say_ready(self):
        self.assertEqual(bb.Settings.chat_there(types.SimpleNamespace()), "")
        bb.CONFIG["own_engine"] = True
        self.assertEqual(bb.Settings.chat_there(types.SimpleNamespace(brain=types.SimpleNamespace(lms=bb.Lms()))), "")

    @unittest.skipIf(bb.mac.MAC, "no card to lack")
    def test_live_talk_without_the_card(self):
        with mock.patch.object(engine, "llama", return_value=Path("x")), mock.patch.object(bb.installer, "nvidia", return_value=False):
            self.assertIn("NVIDIA", bb.live_lacks("lewis"))


class Voices(Case):
    """Balanced said it spoke with Caramel, and a Windows robot did: Caramel wasn't installed."""

    def here(self, *kinds):
        p = mock.patch.object(bb, "in_wsl", lambda folder, ask=True: any(bb.CONFIG[k] == folder for k in kinds))
        p.start()
        self.addCleanup(p.stop)

    def brain(self):
        b = types.SimpleNamespace(testing=threading.Lock(), lms=types.SimpleNamespace(known={}), said=[], notify=lambda: None, status="", refresh_menu=None)
        b.choose = lambda k, v: (b.said.append((k, v)), bb.CONFIG.__setitem__(k, v))
        return b

    def made_of(self, name):
        return bb.Settings.made_of(types.SimpleNamespace(missing=lambda m: ""), name)

    def test_presets_speak_with_what_is_here(self):
        robot = bb.CONFIG["voice"]
        self.here()
        bb.Brain.choose_preset(self.brain(), "balanced")
        self.assertEqual((bb.CONFIG["voice"], bb.preset_now()), (robot, "balanced"))
        self.assertIn(("a Mac" if bb.mac.MAC else "a Windows") + " voice until you add Caramel", self.made_of("balanced"))
        self.here("kokoro")
        bb.CONFIG["voice"] = ""
        bb.Brain.choose_preset(self.brain(), "balanced")
        self.assertEqual((bb.CONFIG["voice"], bb.preset_now()), ("af_heart", "balanced"))
        self.assertIn("Kokoro until you add Caramel under Set up", self.made_of("balanced"))
        self.here("kokoro", "caramel")
        bb.Brain.choose_preset(self.brain(), "balanced")
        self.assertEqual((bb.CONFIG["voice"], bb.preset_now()), ("caramel-2-female", "balanced"))
        self.assertNotIn("Set up", self.made_of("balanced"))

    def test_a_voice_that_isnt_here_cant_be_picked(self):
        self.here("kokoro")
        b = self.brain()
        s = types.SimpleNamespace(brain=b)
        for k, v in (("voice", "caramel-2-male"), ("live_voice", "caramel")):
            with self.assertRaisesRegex(ValueError, "Caramel isn't here yet"):
                bb.Settings.set(s, k, v)
        bb.Settings.set(s, "voice", "bm_lewis")
        self.assertEqual(b.said, [("voice", "bm_lewis")])

    def test_kokoro_stands_in(self):
        said = []
        with mock.patch.object(bb, "Lms"):
            b = bb.Brain()
        b.voice.start = lambda: None
        b.voice.wait_ready = lambda timeout=0: False
        b.kokoro.say_all = lambda texts, *a: said.append(texts)
        self.here("kokoro")
        b.voice.say("hello")
        self.assertEqual(said, [["hello"]])
        self.assertIn("Kokoro speaks for it", b.voice.lost)
        self.assertIs(b.kokoro.standin, b.robot)

    def test_testing_it_once_at_a_time(self):
        b, go, n = self.brain(), threading.Event(), []
        b.say_test = lambda: (n.append(1), go.wait(5))
        first = threading.Thread(target=bb.Brain.test_voice, args=(b,))
        first.start()
        for _ in range(500):
            if n:
                break
            threading.Event().wait(0.01)
        for _ in range(4):
            bb.Brain.test_voice(b)
        go.set()
        first.join()
        self.assertEqual(len(n), 1)
        self.assertFalse(b.testing.locked())

    @unittest.skipIf(bb.mac.MAC, "it needs other things there")
    def test_live_talk_says_it_before_you_press(self):
        self.here("kokoro")
        t = bb.LiveTalk(types.SimpleNamespace())
        with mock.patch.object(bb, "live_args", return_value=["--voice", "caramel"]), mock.patch.object(engine, "llama", return_value=Path("x")), \
                mock.patch.object(engine, "libs", return_value=Path("x")):
            self.assertIn("Caramel, which isn't here yet", t.state()["lacks"])
            self.assertIn("or pick Kokoro", t.state()["lacks"])
            t.lacked = (None, 0, "")
            self.here("kokoro", "caramel")
            self.assertEqual(t.state()["lacks"], "")


class LiveVoices(Case):
    def args(self, voice, who="winston", have=("e2b", "e4b"), model="e2b"):
        picks = {"live_who": [("auto",), ("winston",), ("normal",)], "live_model": [(m,) for m in have]}
        bb.CONFIG.update(live_voice=voice, live_who=who, live_model=model)
        with mock.patch.object(bb, "live_picks", return_value=picks):
            return bb.live_args()[4:]

    def test_a_voice_of_your_choice(self):
        """Voice said "Kokoro" and meant the personality's own; you couldn't pick one (2026-12-22)."""
        self.assertEqual(self.args("lewis"), ["--voice", "lewis"])
        self.assertEqual(self.args("caramel"), ["--voice", "caramel"])
        self.assertEqual(self.args("af_heart"), ["--voice", "lewis", "--speaker", "af_heart"])
        self.assertEqual(self.args("caramel-2-male"), ["--voice", "caramel", "--speaker", "caramel-2-male"])
        self.assertEqual(self.args("caramel-2-male", have=("e4b",), model="e4b"), ["--voice", "lewis"])     # no room: Kokoro, its own

    def test_who_speaks(self):
        import live_talk as lt
        self.addCleanup(lt.CTRL.update, dict(lt.CTRL))
        self.addCleanup(lt.SPEAKER_IS.__setitem__, 0, "")
        for who, speaker, kokoro, caramel in (("winston", "", "bm_lewis", "caramel-2-male"), ("winston", "af_heart", "af_heart", "caramel-2-male"),
                                              ("normal", "", "af_heart", "caramel-2-female"), ("normal", "caramel-2-male", "af_heart", "caramel-2-male")):
            lt.CTRL["who"], lt.SPEAKER_IS[0] = who, speaker
            self.assertEqual((lt.kokoro_voice()["voice"], lt.caramel_voice()), (kokoro, caramel))
            self.assertEqual(lt.kokoro_name(who), kokoro[3:].capitalize())


class Switching(Case):
    def test_a_switch_says_what_its_doing(self):
        """The page's ring: each part in order, and nothing left over, also when it fails."""
        import live_talk as lt
        here, gone = types.SimpleNamespace(alive=lambda: True, stop=lambda: None), []
        for fails in (False, True):
            seen = []
            self.addCleanup(lt.CTRL.update, dict(lt.CTRL))
            lt.CTRL.update(voice="lewis", who="winston", model=lt.MODEL_NAME["e4b"], switching="")

            def start(name):
                if name == "caramel":                 # the other voice has left the card by now
                    self.assertNotIn("lewis", lt.ENGINES)
                if fails and name == "caramel":
                    raise RuntimeError("no room")
                lt.ENGINES[name] = (here, True)
                return True
            with mock.patch.dict(lt.ENGINES, {"lewis": (here, True)}, clear=True), mock.patch.object(lt, "LLM", ["e4b"]), \
                    mock.patch.object(lt, "emit", lambda **e: seen.append((e["switching"], e["step"]))), mock.patch.object(lt, "start_engine", start), \
                    mock.patch.object(lt, "swap_llm", return_value=True), mock.patch.object(lt, "start_llama", lambda m: gone.append(m)), \
                    mock.patch.dict(lt.RUNNING), mock.patch.object(lt, "turn_prefix", return_value=[]), mock.patch.object(lt, "ask"):
                lt.switch_voice("caramel")
                self.assertEqual(list(lt.ENGINES), [lt.CTRL["voice"]])
            steps = [s for _, s in seen if s]
            self.assertEqual([s["what"] for s in steps], ["one moment", "loading Caramel, the voice"] + ([] if fails else ["loading Gemma 4 E2B"]))
            self.assertTrue(all(s["before"] + s["secs"] <= s["total"] and s["total"] == 20 for s in steps))
            self.assertEqual(seen[-1], ("", None))
            self.assertEqual(lt.CTRL["voice"], "lewis" if fails else "caramel")

    def test_the_ring_learns_this_pcs_times(self):
        import live_talk as lt
        with tempfile.TemporaryDirectory() as d, mock.patch.object(lt, "TIMES_FILE", Path(d) / "t.json"), mock.patch.object(lt, "LIVE", [True]):
            self.assertEqual(lt.swap_guess("caramel", lt.swap_times()), 14)          # nothing timed yet
            for s in (28, 30, 200, 29):                                              # one slow start among them
                lt.swap_timed({"caramel": s, "clear": 2})
            self.assertEqual(lt.swap_guess("caramel", lt.swap_times()), 29.5)
            self.assertAlmostEqual(lt.swap_guess("lewis", lt.swap_times()), 7 * 29.5 / 14)     # never timed: this PC's pace
            for s in range(1, 9):
                lt.swap_timed({"caramel": s})
            self.assertEqual(lt.swap_times()["caramel"], [4, 5, 6, 7, 8])
            for bad in ("", "[]", '{"caramel": "x"}', '{"caramel": [null]}', '{"caramel": []}', '{"caramel": 3}'):
                lt.TIMES_FILE.write_text(bad)
                self.assertEqual(lt.swap_guess("caramel", lt.swap_times()), 14)
            lt.TIMES_FILE.unlink()
            with mock.patch.object(lt, "LIVE", [False]):
                lt.swap_timed({"caramel": 3})
            self.assertFalse(lt.TIMES_FILE.exists())                                 # tests don't teach it


class NoDeskBuddy(Case):
    def test_why(self):
        """A misspelled name and one macOS keeps from us looked the same: "not found"."""
        import errno
        import socket
        why = lambda e: bb.Brain.cant_reach(None, urllib.error.URLError(e))
        with mock.patch.dict(bb.CONFIG, buddy="http://budy.local"):
            self.assertIn("budy.local", why(socket.gaierror(8, "not known")))
            with mock.patch.object(bb.mac, "MAC", True):
                self.assertIn("Local Network", why(OSError(errno.EHOSTUNREACH, "No route to host")))
            self.assertEqual(why(TimeoutError()), "")


class VoiceStops(Case):
    def test_while_it_loads(self):
        """Buddy quit while Caramel was loading, and Caramel stayed on the graphics card."""

        v = bb.Voice()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(v, "alive", return_value=False):
            v.launch(None, Path(d) / "voice.log", [sys.executable, "-c", "import time; time.sleep(60)"])
            self.assertIsNone(v.proc.poll())
            v.stop()
            v.proc.wait(10)
            self.assertFalse(v.wait_ready(5))
            self.assertLess(v.down, 0)               # not a voice that can't start: the next question may start it


class Ports(Case):
    def test_never_live_talks(self):
        """With its own port still taken after a restart, the app took live talk's: Live talk then opened the app again."""
        import live_talk
        self.assertEqual(live_talk.VIEW_PORT, bb.LIVE_PORT)
        self.assertNotIn(bb.LIVE_PORT, bb.SETTINGS_PORTS)
        self.assertGreater(len(bb.SETTINGS_PORTS), 3)


class Bits(Case):
    def test_live_talk_writes_into_notepad(self):
        import live_talk as lt
        asked = []
        said = iter(["a poem", "Rain on the window,\n*wiggles* tea is getting cold."])

        def post(path, body, timeout=0):
            asked.append(body["messages"])
            return {"choices": [{"message": {"content": next(said)}}]}
        with mock.patch.object(lt, "post", post):
            text = lt.write_text({"what": "a poem", "q": "write a poem in notepad"})
        self.assertEqual(text, "Rain on the window,\ntea is getting cold.")      # the echo of the request wasn't taken
        self.assertIn("straight into their document", asked[0][0]["content"])

    def test_no_genius_until_you_pick_one(self):
        self.assertEqual(bb.CONFIG["genius_model"], "")
        self.assertEqual(bb.model_name(bb.GENIUS), "Genius")
        self.assertFalse(bb.Genius(None).model().exists())

    def test_the_buddys_password_stays_out_of_the_log(self):
        # Not found yet, so the laptop is the buddy: that one can't be asked (it was, and the password was lost).
        b = types.SimpleNamespace(notify=lambda: None, buddy=bb.LocalBuddy.__new__(bb.LocalBuddy),
                                  real=types.SimpleNamespace(refuses=lambda login: login.endswith("wrong")))
        s = types.SimpleNamespace(brain=b)
        with self.assertLogs("brain", "INFO") as said:
            bb.Settings.set(s, "buddy_login", "buddy:hush hush")
        self.assertEqual(bb.buddy_login(), "buddy:hush hush")
        self.assertNotIn("hush", str(said.output))
        with self.assertRaisesRegex(ValueError, "not its password"):
            bb.Settings.set(s, "buddy_login", "buddy:wrong")
        b.real = None                              # no address yet
        bb.Settings.set(s, "buddy_login", "buddy:later")
        self.assertEqual(bb.buddy_login(), "buddy:later")

    def test_live_talk_calculates(self):
        import live_talk as lt
        said = lt.note_for([], "use the calculator 3849 * pi")
        self.assertIn("3849 × pi = 12,091.99", said)
        self.assertNotIn("calculator", lt.note_for([], "how was your day"))
        bb.CONFIG["tool_calc"] = "off"
        self.assertNotIn("12,091", lt.note_for([], "use the calculator 3849 * pi"))

    def test_an_example_isnt_a_wish(self):
        import live_talk as lt
        bb.CONFIG.update(drawing=True, laptop=True)

        def plan(q, out):
            with mock.patch.object(lt, "post", return_value={"choices": [{"message": {"content": out}}]}), mock.patch.object(lt, "drawer"):
                return [c[0] for c in lt.plan(q)]
        self.assertEqual(plan("good job, now open the calculator and show me something interesting.", "open notepad; picture a cat on the moon"), ["open_app"])
        self.assertEqual(plan("show me a picture of a fox", "picture a cat on the moon"), ["draw_picture"])


if __name__ == "__main__":
    unittest.main()
