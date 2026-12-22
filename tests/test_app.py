"""Settings, Memory, and a PC with nothing of Buddy's on it."""

import json
import subprocess
import sys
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
                       capture_output=True, text=True, encoding="utf-8", creationflags=0x08000000)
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
        for p in (bb.HERE, bb.CONFIG_FILE, engine.BUDDY, engine.LM_MODELS, memory.vault(bb.CONFIG), Path(bb.CONFIG["lms"]), Path(bb.CONFIG["bionic_exe"])):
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

    def test_only_the_page_may_change_things(self):
        self.assertEqual(self.post("/api/memory", {"add": "x y z"}, **{"X-Token": "guess"})[0], 403)
        self.assertEqual(self.post("/api/memory", {"add": "x y z"}, Host="evil.example")[0], 403)
        self.assertEqual(files(), [])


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

    def test_live_talk_without_the_card(self):
        with mock.patch.object(engine, "llama", return_value=Path("x")), mock.patch.object(bb.installer, "nvidia", return_value=False):
            self.assertIn("NVIDIA", bb.live_lacks("lewis"))


if __name__ == "__main__":
    unittest.main()
