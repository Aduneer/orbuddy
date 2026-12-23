"""Set up: what it downloads, how it carries on, and that it doesn't say "ready" too early."""

import hashlib
import os
import ssl
import threading
import unittest
import urllib.error
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import sandbox  # noqa: F401  first
import engine
import installer

DATA = os.urandom(1 << 16) * 128              # 8 MB
SHA = hashlib.sha256(DATA).hexdigest()


class Site(BaseHTTPRequestHandler):
    """DATA at every address. `ranges`: carries on where asked; `cut`: hangs up after so many
    bytes; `wrong`: this many answers arrive damaged; `code`: says that instead."""
    ranges, cut, wrong, code, asked = True, 0, 0, 0, []

    def do_GET(self):
        Site.asked.append(self.headers.get("Range"))
        if Site.code:
            return self.send_error(Site.code)
        at = int(self.headers["Range"][6:-1]) if self.headers.get("Range") and Site.ranges else 0
        body = DATA[at:]
        if Site.wrong:
            Site.wrong -= 1
            body = b"\0" * len(body)
        self.send_response(206 if at else 200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body[:Site.cut] if Site.cut else body)
        except OSError:
            pass

    def log_message(self, *a):
        pass


class Downloads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.item = (f"http://127.0.0.1:{cls.server.server_port}/f", "f.bin", len(DATA), SHA)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        Site.ranges, Site.cut, Site.wrong, Site.code, Site.asked = True, 0, 0, 0, []
        self.dir = sandbox.ROOT / self.id()
        self.dir.mkdir()
        self.part = self.dir / "f.bin.part"
        self.told = 0
        p = mock.patch.object(installer.time, "sleep")
        p.start()
        self.addCleanup(p.stop)

    def tell(self, n):
        self.told += n

    def fetch(self):
        return installer.fetch(self.item, self.dir, self.tell)

    def good(self):
        self.assertEqual(self.fetch().read_bytes(), DATA)
        self.assertEqual(self.told, len(DATA))             # the bar ends at 100%, whatever happened
        self.assertFalse(self.part.exists())

    def test_whole(self):
        self.good()

    def test_carries_on(self):
        self.part.write_bytes(DATA[:5_000_000])
        self.good()
        self.assertEqual(Site.asked, ["bytes=5000000-"])

    def test_site_that_cant_carry_on(self):
        Site.ranges = False
        self.part.write_bytes(DATA[:5_000_000])
        self.good()

    def test_damaged_half(self):
        self.part.write_bytes(b"\0" * 5_000_000)
        self.good()

    def test_too_big_half(self):
        self.part.write_bytes(DATA + b"more")
        self.good()

    def test_many_interruptions(self):
        """Six and more are fine while it gets further each time."""
        Site.cut = 1_200_000
        self.good()
        self.assertGreater(len(Site.asked), 5)

    def test_always_damaged_ends(self):
        Site.wrong = 99
        with self.assertRaisesRegex(RuntimeError, "damaged"):
            self.fetch()
        self.assertEqual(len(Site.asked), 3)
        self.assertFalse((self.dir / "f.bin").exists())

    def test_errors_say_what_to_do(self):
        Site.code = 404
        with self.assertRaisesRegex(RuntimeError, "address"):
            self.fetch()
        Site.code = 503             # busy: worth another try later
        with self.assertRaisesRegex(RuntimeError, "503.*later"):
            self.fetch()

    def test_no_internet_keeps_the_half(self):
        self.part.write_bytes(DATA[:1000])
        with mock.patch.object(installer.urllib.request, "urlopen", side_effect=urllib.error.URLError("no route")):
            with self.assertRaisesRegex(RuntimeError, "internet"):
                self.fetch()
        self.assertEqual(self.part.stat().st_size, 1000)
        self.assertEqual(self.told, 0)

    def test_disk_full(self):
        with mock.patch.object(installer.urllib.request, "urlopen", side_effect=OSError(28, "No space left on device")):
            with self.assertRaisesRegex(RuntimeError, "disk is full"):
                self.fetch()

    def test_unknown_certificate_asks_windows(self):
        real, seen = installer.urllib.request.urlopen, []

        def urlopen(req, timeout, context):
            seen.append(context)
            if context is None:
                raise urllib.error.URLError(ssl.SSLCertVerificationError("unable to get local issuer certificate"))
            return real(req, timeout=timeout)
        with mock.patch.object(installer.urllib.request, "urlopen", urlopen), \
                mock.patch.object(installer, "windows_certificates", return_value="windows"):
            self.good()
        self.assertEqual(seen, [None, "windows"])
        self.told = 0
        (self.dir / "f.bin").unlink()
        with mock.patch.object(installer.urllib.request, "urlopen", urlopen), \
                mock.patch.object(installer, "windows_certificates", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "clock"):
                self.fetch()


@unittest.skipIf(installer.mac.MAC, "Windows' files; mac/trial.py does the real thing on a Mac")
class SetUp(unittest.TestCase):
    """The button, on a PC with nothing on it."""

    def setUp(self):
        self.addCleanup(installer.shutil.rmtree, engine.BUDDY, True)
        engine.CONFIG.update(llama_dir="", models_dir="")
        self.ready = []
        p = mock.patch.object(installer, "nvidia", return_value=True)
        p.start()
        self.addCleanup(p.stop)
        small = [[(u, n, size // 1000, sha) for u, n, size, sha in items] for items in (installer.CUDA, installer.E2B)]
        for k, v in (("CUDA", small[0]), ("E2B", small[1]), ("MODELS", {"e2b": small[1]})):
            p = mock.patch.object(installer, k, v)               # the real files' sizes, in kB
            p.start()
            self.addCleanup(p.stop)
        self.it = installer.Installer(lambda: "", self.ready.append)

    def half(self, item, folder, size):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / item[1]).write_bytes(b"\0" * size)

    def test_room_counts_only_what_is_left(self):
        model = installer.E2B[0]
        fresh = self.it.room(["chat"])
        self.half((0, model[1] + ".part"), engine.OUR_MODELS, 3_000_000)
        self.assertEqual(fresh - self.it.room(["chat"]), 3_000_000)
        self.half((0, model[1] + ".part"), engine.OUR_MODELS, model[2] + 5)                       # nonsense: all of it again
        self.assertEqual(fresh, self.it.room(["chat"]))
        for i in installer.E2B:                                                                    # the model's in: only llama.cpp
            self.half(i, engine.OUR_MODELS, i[2])
        engine_only = self.it.room(["chat"])
        self.half((0, "llama.zip.part"), installer.HOME / "downloads", 200_000)
        self.assertEqual(engine_only - self.it.room(["chat"]), 200_000)

    def test_room_has_space_to_unpack(self):
        down = sum(i[2] for i in installer.E2B)
        self.assertGreater(self.it.room(["chat"]), down + 2 * sum(i[2] for i in installer.CUDA))
        self.assertGreater(self.it.room(["chat", "voice"]), self.it.room(["chat"]))

    def test_a_stopped_download_may_go_on(self):
        """Most of the model was there, and the disk check still asked for all of it."""
        self.half((0, installer.E2B[0][1] + ".part"), engine.OUR_MODELS, 3_000_000)
        need = self.it.room(["chat"])
        with mock.patch.object(self.it, "work"):
            with mock.patch.object(installer.shutil, "disk_usage", return_value=mock.Mock(free=need - 1)):
                with self.assertRaisesRegex(ValueError, "GB free on"):
                    self.it.start(["chat"], "e2b")
            with mock.patch.object(installer.shutil, "disk_usage", return_value=mock.Mock(free=need)):
                self.it.start(["chat"], "e2b")
                self.it.thread.join(5)

    def test_llama_that_doesnt_start_isnt_ready(self):
        """Unpacked, but a DLL is missing: it must not count as installed, now or at the next press."""
        def get(item, folder, what):
            folder.mkdir(parents=True, exist_ok=True)
            if item[1].endswith(".zip"):
                with zipfile.ZipFile(folder / item[1], "w") as z:
                    z.writestr(engine.EXE if item[1] == "llama.zip" else "x.dll", "not a program")
            return folder / item[1]
        with mock.patch.object(self.it, "get", get):
            self.it.work(["chat"])
        self.assertIn("Visual C++", self.it.error)
        self.assertEqual(self.ready, [])
        self.assertIsNone(engine.llama())
        self.assertTrue((installer.HOME / "downloads" / "llama.zip").exists())       # not downloaded again

    def test_ready_once_it_is(self):
        def get(item, folder, what):
            folder.mkdir(parents=True, exist_ok=True)
            if item[1].endswith(".zip"):
                with zipfile.ZipFile(folder / item[1], "w") as z:
                    z.writestr(engine.EXE if item[1] == "llama.zip" else engine.CUDA, "x")
            else:
                (folder / item[1]).write_bytes(b"x")
            return folder / item[1]
        with mock.patch.object(self.it, "get", get), mock.patch.object(installer, "run"):
            self.it.work(["chat"])
        self.assertEqual((self.it.error, self.ready), ("", ["chat"]))
        self.assertEqual((engine.llama(), engine.libs()), (engine.OUR_LLAMA, engine.OUR_LLAMA))
        self.assertFalse((installer.HOME / "downloads").exists())
        self.assertEqual(self.it.need("chat"), [])

    def test_the_voice_leaves_a_half_llama_alone(self):
        half = installer.HOME / "downloads" / "llama.zip.part"
        half.parent.mkdir(parents=True)
        half.write_bytes(b"half")

        def get(item, folder, what):
            folder.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(folder / item[1], "w") as z:
                z.writestr("uv.exe", "x")
            return folder / item[1]

        def run(cmd, env, stop, what):
            exe = engine.OUR_KOKORO / ".venv" / "Scripts" / "python.exe"
            exe.parent.mkdir(parents=True, exist_ok=True)
            exe.write_bytes(b"")
        with mock.patch.object(self.it, "get", get), mock.patch.object(installer, "run", run):
            self.it.work(["voice"])
        self.assertEqual((self.it.error, self.ready), ("", ["voice"]))
        self.assertTrue(engine.kokoro() and half.exists())

    def pretend(self, part):
        """Set up that part, with small files for the big ones: what went where."""
        def get(item, folder, what):
            folder.mkdir(parents=True, exist_ok=True)
            self.it.tell(item[2])
            inside = {"uv.zip": ["uv.exe"], "sd.zip": ["sd-server.exe"], "cudart.zip": [engine.CUDA],
                      **dict.fromkeys(("torch.zip", "torch-cu130.zip"), ["torch/lib/torch.dll", "torch/lib/big.lib", "torch/include/a.h", "torch/__init__.py"])}.get(item[1])
            if inside:
                with zipfile.ZipFile(folder / item[1], "w") as z:
                    for n in inside:
                        z.writestr(n, "x")
            else:
                (folder / item[1]).write_bytes(b"x")
            return folder / item[1]

        def run(cmd, env, stop, what):
            exe = engine.OUR_CARAMEL / ".venv" / "Scripts" / "python.exe"
            exe.parent.mkdir(parents=True, exist_ok=True)
            exe.write_bytes(b"")
            if what in self.fails:
                raise RuntimeError(f"{what} didn't work")
        self.it.total = self.it.bytes(part)
        with mock.patch.object(self.it, "get", get), mock.patch.object(installer, "run", run):
            self.it.work([part])

    fails = ()

    def test_caramel(self):
        self.addCleanup(installer.shutil.rmtree, engine.OUR_CARAMEL, True)
        self.pretend("caramel")
        self.assertEqual((self.it.error, self.ready, self.it.done), ("", ["caramel"], self.it.total))
        site = engine.OUR_CARAMEL / ".venv" / "Lib" / "site-packages" / "torch"
        self.assertEqual(sorted(f.name for f in site.rglob("*") if f.is_file()), ["__init__.py", "torch.dll"])
        self.assertTrue(engine.caramel() and (engine.OUR_CARAMEL / "weights" / "NOTICE").is_file())       # its licence asks for that one
        self.assertFalse((installer.HOME / "downloads" / "torch.zip").exists())
        self.assertEqual(self.it.need("caramel"), [])

    def test_caramel_on_a_card_that_cant(self):
        self.addCleanup(installer.shutil.rmtree, engine.OUR_CARAMEL, True)
        self.fails = ("the voice's check",)
        self.pretend("caramel")
        self.assertIn("driver", self.it.error)
        self.assertEqual((self.ready, engine.caramel()), ([], None))
        self.assertTrue((installer.HOME / "downloads" / "torch.zip").exists())        # not 2.6 GB again

    def card(self, cap, driver, name="NVIDIA GeForce RTX 3060 Laptop GPU"):
        self.it.hw = {**self.it.hw, "card": name}
        p = mock.patch.object(installer, "generation", return_value=(cap, driver))
        p.start()
        self.addCleanup(p.stop)

    def test_the_pytorch_for_that_card(self):
        """An RTX 50 got one without code for it: 5 GB, and then "update the driver"."""
        for cap, name, torch in ((8, "RTX 3060", installer.TORCH), (6, "GTX 1080", installer.TORCH), (12, "RTX 5070", installer.TORCH_NEW),
                                 (0, "NVIDIA GeForce RTX 5090", installer.TORCH_NEW), (0, "NVIDIA GeForce RTX 4050 Laptop GPU", installer.TORCH),
                                 (8, "NVIDIA RTX PRO 9999", installer.TORCH)):       # what the driver says comes before the name
            self.card(cap, 600, name)
            self.assertIs(self.it.torch(), torch, name)
            self.assertIn(torch, self.it.need("caramel"))

    def test_caramel_on_an_rtx_50(self):
        self.addCleanup(installer.shutil.rmtree, engine.OUR_CARAMEL, True)
        self.card(12, 580)
        self.pretend("caramel")
        self.assertEqual((self.it.error, self.ready, self.it.done), ("", ["caramel"], self.it.total))
        self.assertFalse((installer.HOME / "downloads" / "torch-cu130.zip").exists())

    def test_an_old_driver_is_told_before_the_download(self):
        self.card(12, 572)
        with mock.patch.object(self.it, "get") as get:
            self.it.work(["caramel"])
        self.assertIn("580 or later, this is 572", self.it.error)
        get.assert_not_called()

    def test_what_the_driver_says(self):
        for out, want in (("8.6, 621.47\n", (8, 621)), ("8.6, 591.10\n12.0, 591.10\n", (12, 591)), ("", (0, 0)), ("[N/A], [N/A]\n", (0, 0))):
            installer.generation.cache_clear()
            with mock.patch.object(installer.subprocess, "run", return_value=mock.Mock(stdout=out)):
                self.assertEqual(installer.generation(), want)
        installer.generation.cache_clear()
        with mock.patch.object(installer.subprocess, "run", side_effect=FileNotFoundError):
            self.assertEqual(installer.generation(), (0, 0))
        installer.generation.cache_clear()

    def test_pictures(self):
        self.addCleanup(installer.shutil.rmtree, installer.draw.HOME, True)
        self.pretend("pictures")
        self.assertEqual((self.it.error, self.ready, self.it.done), ("", ["pictures"], self.it.total))
        self.assertTrue(installer.draw.ready())
        self.assertEqual(self.it.need("pictures"), [])

    def test_what_wants_an_nvidia_card(self):
        with mock.patch.object(installer, "nvidia", return_value=False):
            for p in ("caramel", "pictures"):
                with self.assertRaisesRegex(ValueError, "NVIDIA"):
                    self.it.start([p])

    def test_disk_fills_up_while_unpacking(self):
        with mock.patch.object(self.it, "chat", side_effect=OSError(28, "No space left on device")):
            self.it.work(["chat"])
        self.assertIn("disk is full", self.it.error)

    def test_lm_studios_half_downloaded_engine(self):
        """A backend's folder without llama-server.exe in it is no engine."""
        self.addCleanup(installer.shutil.rmtree, engine.BACKENDS, True)
        name = "llama.cpp-win-x86_64-nvidia-cuda12-avx2-"
        for v, whole in (("2.9.0", True), ("2.10.0", True), ("2.11.0", False)):
            (engine.BACKENDS / (name + v)).mkdir(parents=True)
            if whole:
                (engine.BACKENDS / (name + v) / engine.EXE).write_bytes(b"")
        self.assertEqual(engine.llama().name, name + "2.10.0")

    def test_advice(self):
        for vram, ram, model in ((0, 4, "e2b"), (0, 16, "e2b"), (6, 16, "e2b"), (8, 16, "e4b"), (24, 64, "e4b")):
            self.assertEqual(installer.advice({"vram": vram, "ram": ram})[0], model)


if __name__ == "__main__":
    unittest.main()
