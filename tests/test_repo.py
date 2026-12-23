"""The repository itself: links, syntax, what git must never take, and start.cmd."""

import ast
import os
import re
import subprocess
import unittest
from pathlib import Path

import sandbox

REPO = sandbox.REPO
SKIP = {".git", ".venv", "venv", "chats", "build", "__pycache__", "katex"}
TEXT = {".py", ".md", ".html", ".js", ".cmd", ".sh", ".ps1", ".h", ".ino", ".txt", ".yml", ".example"}


def tracked():
    """The files that go out: git's list, or in a downloaded ZIP all of them."""
    r = subprocess.run(["git", "-C", str(REPO), "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True, encoding="utf-8")
    if r.returncode == 0:
        return [p for p in (REPO / f for f in r.stdout.splitlines()) if p.is_file()]
    return [p for p in REPO.rglob("*") if p.is_file() and not SKIP & set(p.relative_to(REPO).parts)]


def git(test):
    try:
        ok = subprocess.run(["git", "-C", str(REPO), "rev-parse"], capture_output=True).returncode == 0
    except OSError:
        ok = False
    return unittest.skipUnless(ok, "not a git checkout")(test)


class Docs(unittest.TestCase):
    def anchors(self, f):
        out = set()
        for h in re.findall(r"^#+ (.+)$", re.sub(r"```.*?```", "", f.read_text(encoding="utf-8"), flags=re.S), re.M):
            h = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h).replace("`", "").strip().lower()
            out.add(re.sub(r"[^\w\- ]", "", h).replace(" ", "-"))
        return out

    def test_links(self):
        bad = []
        for f in (p for p in tracked() if p.suffix == ".md"):
            text = re.sub(r"```.*?```", "", f.read_text(encoding="utf-8"), flags=re.S)
            for link in re.findall(r"\]\(([^)\s]+)\)", text):
                if re.match(r"[a-z]+:|\.\./\.\./releases/", link):      # GitHub's own pages
                    continue
                path, _, at = link.partition("#")
                to = (f.parent / path.replace("%20", " ")).resolve() if path else f
                if not to.exists() or at and to.suffix == ".md" and at not in self.anchors(to):
                    bad.append(f"{f.relative_to(REPO)}: {link}")
        self.assertEqual(bad, [])

    def test_the_settings_table(self):
        """Every setting in brain/README.md's table is one."""
        import buddy_brain as bb
        text = (REPO / "brain" / "README.md").read_text(encoding="utf-8").split("\n## Settings\n")[1].split("\n## ")[0]
        keys = [k for cell in re.findall(r"^\| (`.+?) \|", text, re.M) for k in re.findall(r"`(\w+)`", cell)]
        self.assertGreater(len(keys), 40)
        self.assertEqual([k for k in keys if k not in bb.CONFIG and k not in ("character", "buddy_login")], [])


class Download(unittest.TestCase):
    """Buddy-Windows.zip, from the last commit."""

    def test_zip(self):
        import make_zip
        import zipfile
        out, sha = make_zip.make("me/buddy", sandbox.ROOT)
        self.assertEqual(make_zip.make("me/buddy", sandbox.ROOT)[1], sha)
        with zipfile.ZipFile(out) as z:
            names = set(z.namelist())
            for f in ("Start Buddy.cmd", "LICENSE", "brain/start.cmd", "brain/requirements.txt", "voice/kokoro_server.py", "brain/katex/LICENSE"):
                self.assertIn("Buddy/" + f, names)
            self.assertFalse([n for n in names if n.startswith(("Buddy/tests", "Buddy/buddy", "Buddy/."))])
            for f in ("Start Buddy.cmd", "brain/start.cmd"):
                data = z.read("Buddy/" + f)
                self.assertEqual(data.count(b"\n"), data.count(b"\r\n"), f)
            for n in (n for n in names if n.endswith(".md")):
                for link in re.findall(r"\]\(([^)\s#]+)", re.sub(r"```.*?```", "", z.read(n).decode("utf-8"), flags=re.S)):
                    if not re.match(r"[a-z]+:", link):
                        to = make_zip.posixpath.normpath(make_zip.posixpath.join(make_zip.posixpath.dirname(n), link))
                        self.assertTrue(to in names or any(x.startswith(to + "/") for x in names), f"{n}: {link}")


class Files(unittest.TestCase):
    def test_python_parses(self):
        for f in (p for p in tracked() if p.suffix == ".py"):
            ast.parse(f.read_text(encoding="utf-8"), str(f), feature_version=(3, 12))

    def test_nobodys_computer(self):
        """No home folders and nothing that looks like a key."""
        bad = re.compile(r"[A-Z]:\\+Users\\+(?!you\b|name\b|%)\w+|/(?:mnt/c/Users|home)/\w+|gh[pous]_\w{30}|hf_\w{30}|sk-[\w-]{20}|"
                         r"-----BEGIN [A-Z ]*PRIVATE|[\w-]{23,28}\.[\w-]{6}\.[\w-]{27,}")
        found = [f"{f.relative_to(REPO)}: {m[0][:12]}..." for f in tracked() if f.suffix in TEXT and "katex" not in f.parts and f != Path(__file__).resolve()
                 for m in bad.finditer(f.read_text(encoding="utf-8", errors="replace"))]
        self.assertEqual(found, [])

    @git
    def test_git_leaves_yours_alone(self):
        yours = ["buddy/secrets.h", "secret.txt", ".env"] + ["brain/" + f for f in (
            "config.json", "config.tmp", "chats/20260101-120000.json", "chat.json", "personalities.json", "discord_token.txt", "first.json",
            "dream.json", "live_memory.json", "live_memory.tmp", "live_times.json", "brain.log", "brain.log.1", "live_talk.log", "live_llama.log", "engine.log",
            "genius.log", "kokoro.log", "voice.log", "buddy.ico", ".venv/x", "__pycache__/x.pyc")]
        r = subprocess.run(["git", "-C", str(REPO), "check-ignore", *yours], capture_output=True, text=True)
        self.assertEqual(sorted(set(yours) - set(r.stdout.splitlines())), [])


@unittest.skipUnless(os.name == "nt", "start.cmd is for Windows")
class Start(unittest.TestCase):
    """start.cmd up to where it would download something, with a Windows folder of our own:
    its curl isn't there, so nothing can be."""

    def setUp(self):
        self.cmd = (REPO / "brain" / "start.cmd").read_bytes()
        self.dir = sandbox.ROOT / self._testMethodName / "Zoë's Buddy"
        self.dir.mkdir(parents=True)
        (self.dir / "start.cmd").write_bytes(self.cmd)
        self.win = sandbox.ROOT / self._testMethodName / "Windows"
        (self.win / "System32").mkdir(parents=True)

    def start(self, runtime=True, whole=True):
        if whole:
            (self.dir / "requirements.txt").write_text("nothing\n")
        if runtime:
            for f in ("msvcp140.dll", "vcruntime140_1.dll"):
                (self.win / "System32" / f).write_bytes(b"")
        env = dict(os.environ, SystemRoot=str(self.win), PATH=str(self.win), PATHEXT=".COM;.EXE;.BAT;.CMD")
        r = subprocess.run([os.environ["COMSPEC"], "/d", "/c", ".\\start.cmd"], cwd=self.dir, env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=30, creationflags=0x08000000)
        self.assertEqual(r.returncode, 1)
        self.assertFalse((self.dir / ".venv").exists())
        return r.stdout.decode("utf-8", "replace")

    def test_line_ends(self):
        self.assertEqual(self.cmd.count(b"\n"), self.cmd.count(b"\r\n"))
        self.cmd.decode("ascii")

    def test_labels(self):
        text = self.cmd.decode()
        self.assertEqual(set(re.findall(r"goto (\w+)", text)) - set(re.findall(r"^:(\w+)", text, re.M)), set())

    def test_from_inside_the_zip(self):
        self.assertIn("Extract All", self.start(whole=False))

    def test_no_c_runtime(self):
        self.assertIn("vc_redist.x64.exe", self.start(runtime=False))

    def test_no_python_no_internet(self):
        said = self.start()
        self.assertIn("First, the language Buddy is written in", said)
        self.assertIn("is the internet on?", said)

    def test_the_same_uv(self):
        """start.cmd and Set up fetch the same file."""
        import installer
        self.assertIn(installer.UV[0].encode(), self.cmd)
        self.assertIn(installer.UV[3].encode(), self.cmd)


class StartOnAMac(unittest.TestCase):
    def test_the_same_uv(self):
        """Start Buddy.command and Set up fetch the same file, and it has a Mac's line ends."""
        text = (REPO / "Start Buddy.command").read_bytes()
        code = (REPO / "brain" / "installer.py").read_text(encoding="utf-8")
        for part in (re.search(rb"https://github.com/astral-sh/uv\S+", text)[0], re.search(rb"[0-9a-f]{64}", text)[0]):
            self.assertIn(part.decode(), code)
        for f in ("Start Buddy.command", "Uninstall Buddy.command", "mac/build.sh"):
            self.assertNotIn(b"\r", (REPO / f).read_bytes(), f)


class OtherFiles(unittest.TestCase):
    """What one file uses of another is there. Something moved to laptop.py broke live talk's typing,
    and only said so once somebody asked for a poem in Notepad."""

    @staticmethod
    def names(tree):
        """Everything a module has: also what's set inside an if, a try or a function's `global`."""
        out = set()

        def walk(node, top):
            for n in ast.iter_child_nodes(node):
                if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
                    if top:
                        out.add(n.name)
                    walk(n, False)
                    continue
                if isinstance(n, ast.Global):
                    out.update(n.names)
                if top and isinstance(n, (ast.Import, ast.ImportFrom)):
                    out.update((a.asname or a.name).split(".")[0] for a in n.names)
                if top and isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                    out.add(n.id)
                walk(n, top)
        walk(tree, True)
        return out

    def test_theyre_there(self):
        trees = {f.stem: ast.parse(f.read_text(encoding="utf-8")) for f in (REPO / "brain").glob("*.py")}
        there = {k: self.names(t) for k, t in trees.items()}
        gone = set()
        for file, tree in trees.items():
            called = {a.asname or a.name: a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names if a.name in trees}
            own = {a.arg for n in ast.walk(tree) if isinstance(n, ast.arguments) for a in n.args + n.kwonlyargs}
            own |= {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
            for n in ast.walk(tree):
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in called and n.value.id not in own:
                    if n.attr not in there[called[n.value.id]] and not n.attr.startswith("__"):
                        gone.add(f"{file}.py:{n.lineno} {n.value.id}.{n.attr}")
        self.assertEqual(gone, set())


if __name__ == "__main__":
    unittest.main()
