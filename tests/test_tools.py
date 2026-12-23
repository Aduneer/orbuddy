"""The Tools page: the calculator, files in your folders, and the web, with nothing really fetched."""

import json
import os
import shutil
import subprocess
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

import sandbox  # first
import tools
import web


class Sums(unittest.TestCase):
    def test_sums(self):
        for q, want in (("what's 17*23?", "391"), ("17 times 23", "391"), ("what is 15% of 80", "12"), ("square root of 144", "12"), ("calculate 2^10", "1,024"),
                        ("what is 1,250.50 + 3", "1,253.5"), ("what is 0.1+0.2", "0.3"), ("5 factorial", "120"), ("what's 100/7", "14.2857142857"), ("(3+4)*2=", "14")):
            self.assertEqual((tools.sum_in(q) or [0, None])[1], want, q)

    def test_not_sums(self):
        for q in ("what's 9/11", "24/7", "2026-12-25", "set a timer for 5-10 minutes", "I have 3 apples and buy 2 more, how many?", "9**9**9**9",
                  "what is 2x + 3", "plot x^2 from -3 to 3", "version 3.15", "call 555-1234", "__import__('os')", "what is (1).__class__ + 1"):
            self.assertIsNone(tools.sum_in(q), q)


class Folders(unittest.TestCase):
    def setUp(self):
        self.top = sandbox.ROOT / self._testMethodName
        self.mine = self.top / "Uni"
        (self.mine / "Week 1").mkdir(parents=True)
        (self.top / "out").mkdir()
        (self.mine / "biology.md").write_text("cells")
        (self.mine / "Week 1" / "shopping.txt").write_text("eggs")
        (self.mine / "my passwords.txt").write_text("no")
        (self.top / "out" / "other.txt").write_text("no")

    def ask(self, q):
        x = tools.files_ask([str(self.mine)], q)
        return x and (x[0], getattr(x[1], "name", x[1]))

    def test_what_it_finds(self):
        self.assertEqual(self.ask("summarize biology.md"), ("read", "biology.md"))
        self.assertEqual(self.ask("what's in my shopping file?"), ("read", "shopping.txt"))
        self.assertEqual(self.ask("what files are in the Week 1 folder?"), ("list", "Week 1"))
        self.assertEqual(self.ask("what about biology.md ?"), ("read", "biology.md"))
        self.assertEqual(self.ask("and shopping?"), ("read", "shopping.txt"))
        for q in ("what is biology?", "how are you?", "how do i write a readme.md", "what's node.js?", "open the fridge"):
            self.assertIsNone(self.ask(q), q)

    def test_not_there(self):
        """What it can't see gets a fixed answer: the model made up three files for a folder that was gone."""
        for q in ("read my passwords.txt", "read other.txt", "read ../out/other.txt", "what's in the taxes folder?", "how many files are in the taxes folder?", "what did other.txt say it costs?"):
            self.assertIn((self.ask(q) or ("none",))[0], ("none",), q)
        self.assertEqual(self.ask("what about other.txt?"), ("none", "other.txt"))
        self.assertEqual(tools.files_ask([], "what is in the uni folder"), ("none", "uni folder"))
        self.assertEqual(tools.files_ask([], "read biology.md"), ("none", "biology.md"))

    def test_a_page(self):
        (self.mine / "p.html").write_text("<html><head><style>x{}</style><script>var a</script></head><body><h1>Hi</h1><p>There</p></body></html>")
        t = tools.read(self.mine / "p.html")[0]
        self.assertIn("There", t)
        self.assertNotIn("var a", t)

    def test_no_way_out(self):
        link = self.mine / "way out"
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(self.top / "out")], capture_output=True)
        else:
            link.symlink_to(self.top / "out")
        self.assertTrue(link.exists())
        try:
            self.assertEqual(self.ask("read other.txt"), ("none", "other.txt"))
            self.assertNotIn("way out", tools.listing(self.mine)[0])
        finally:
            link.rmdir() if os.name == "nt" else link.unlink()
        self.assertNotIn("password", tools.listing(self.mine)[0])

    def test_folders(self):
        for bad in ("", "Uni", "C:\\", str(sandbox.HOME.parent), "C:\\Windows\\System32", str(self.mine / "gone")):
            with self.assertRaises(ValueError, msg=bad):
                tools.folder_ok(bad)

    def test_only_text(self):
        (self.mine / "a.pdf").write_bytes(b"%PDF")
        (self.mine / "b.txt").write_bytes(b"\0\1\2")
        self.assertEqual([tools.read(self.mine / n)[0] for n in ("a.pdf", "b.txt", "biology.md")], ["", "", "cells"])

    def tearDown(self):
        shutil.rmtree(self.top, ignore_errors=True)


class Web(unittest.TestCase):
    def test_when(self):
        for q, want in (("Search the web for the population of Iceland", "the population of Iceland"), ("look it up", ""), ("look up photosynthesis for me please", "photosynthesis"),
                        ("google the newest phone", "the newest phone"), ("what does wikipedia say about capybaras?", "capybaras"), ("look up when she was born", "when she was born")):
            self.assertEqual(web.ask(q), want, q)
        for q in ("tell me a joke", "don't google it", "look up at the sky", "google maps is great", "can you look things up online?", "search for my keys", "I was searching the web for shoes"):
            self.assertIsNone(web.ask(q), q)

    def test_never_your_own_network(self):
        for u in ("http://127.0.0.1/", "http://localhost/", "http://192.168.1.1/", "http://10.0.0.1/", "http://[::1]/", "http://169.254.1.1/", "file:///C:/x", "http://a@example.com/", "http://example.com:8080/"):
            with self.assertRaises(ValueError, msg=u):
                web.get_page(u)

    def test_a_page(self):
        t = web.page_text("<head><title>x</title></head><nav>Home</nav><script>evil()</script><p>The tower is 330 metres tall, they say, on a good day.</p><footer>c</footer>")
        self.assertEqual(t, "The tower is 330 metres tall, they say, on a good day.")

    def test_searxng(self):
        class S(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                b = json.dumps({"results": [{"title": "One <b>two</b>", "url": "https://a.example/x", "content": "about it"}, {"title": "again", "url": "https://a.example/y"},
                                            {"title": "bad", "url": "javascript:alert(1)"}, {"title": "Closed", "url": "https://b.example/", "content": "only this"}]}).encode()
                self.send_response(200 if "format=json" in self.path else 403)
                self.end_headers()
                self.wfile.write(b)
        s = HTTPServer(("127.0.0.1", 0), S)
        threading.Thread(target=s.serve_forever, daemon=True).start()

        def page(u):
            if "b.example" in u:
                raise OSError
            return "<p>" + "The long story of it, told in full. " * 3 + "</p>"
        try:
            with mock.patch.object(web, "get_page", page):
                found, why = web.search(f"http://127.0.0.1:{s.server_port}", "it", "what is it", 3000)
        finally:
            s.shutdown()
            s.server_close()
        self.assertEqual([(t, u) for t, u, _ in found], [("One two", "https://a.example/x"), ("Closed", "https://b.example/")])
        self.assertIn("long story", found[0][2])
        self.assertEqual((found[1][2], why), ("only this", ""))
        self.assertIn("running", web.search("http://127.0.0.1:9", "it", "it", 3000)[1])

    def test_wikipedia_wants_a_break(self):
        err = web.urllib.error.HTTPError("u", 429, "no", {"Retry-After": "60"}, None)
        with mock.patch.object(web, "fetch_json", side_effect=err):
            self.assertEqual(web.search("", "Iceland", "iceland", 3000)[0], [])


if __name__ == "__main__":
    unittest.main()
