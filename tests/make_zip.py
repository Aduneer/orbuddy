"""Makes Buddy-Windows.zip, the download for people who only want the app:

    python tests/make_zip.py owner/name [folder]

From the last commit, not from the folder, so nothing of yours gets in. The same commit always gives the same file.
Left out: the ESP32 buddy's firmware, dashboard and building guides, and the tests. Links to those lead to GitHub.
"""
import hashlib
import io
import posixpath
import re
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
KEEP = ("Start Buddy.cmd", "Uninstall Buddy.cmd", "README.md", "LICENSE", "docs/HELP.md", "docs/img/", "brain/", "voice/")


def git(*a):
    return subprocess.run(["git", *a], cwd=REPO, capture_output=True, check=True).stdout


def links(name, text, there, base):
    """Links to files that aren't in the ZIP, made to lead to GitHub."""
    def one(m):
        path, _, mark = m[2].partition("#")
        if not path or re.match(r"[a-z]+:", path):
            return m[0]
        full = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
        if full in there or any(f.startswith(full + "/") for f in there):
            return m[0]
        return f"{m[1]}{base}/{full}{'#' + mark if mark else ''}{m[3]}"
    return re.sub(r"(\]\()([^)\s]+)(\))", one, text)


def make(repo, to):
    src = zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", "HEAD")))
    files = [i for i in src.infolist() if not i.is_dir() and i.filename.startswith(KEEP)]
    there = {i.filename for i in files}
    out = Path(to) / "Buddy-Windows.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for i in sorted(files, key=lambda i: i.filename):
            data = src.read(i)
            if i.filename.endswith(".md"):
                data = links(i.filename, data.decode("utf-8"), there, f"https://github.com/{repo}/blob/main").encode("utf-8")
            new = zipfile.ZipInfo("Buddy/" + i.filename, i.date_time)
            new.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(new, data)
    return out, hashlib.sha256(out.read_bytes()).hexdigest()


if __name__ == "__main__":
    if len(sys.argv) < 2 or "/" not in sys.argv[1]:
        sys.exit(__doc__)
    out, sha = make(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ".")
    print(f"{out}, {out.stat().st_size / 1e6:.1f} MB\nSHA-256: {sha}")
