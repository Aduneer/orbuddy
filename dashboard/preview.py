"""Serves the dashboard with fake data (mock.js) on http://127.0.0.1:8766,
to work on the page without the buddy. Reload the browser after editing;
nothing is cached. Stop with Ctrl+C.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = 8766


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        page = (HERE / "dashboard.html").read_text(encoding="utf-8")
        mock = (HERE / "mock.js").read_text(encoding="utf-8")
        # The mock has to replace fetch before the page's own script runs.
        page = page.replace("</main>", "</main><script>\n" + mock + "</script>", 1)
        body = page.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


print(f"dashboard preview on http://127.0.0.1:{PORT}  (Ctrl+C stops it)")
ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
