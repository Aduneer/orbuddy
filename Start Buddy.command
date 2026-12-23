#!/bin/bash
# Sets Buddy up on a Mac and starts it. The first time it gets a Python of its own (with uv, checked
# against its SHA-256) into ~/.buddy, and the packages in brain/requirements.txt into brain/.venv.
# Then it makes Buddy.app in your own Applications folder: open that from then on.
cd "$(dirname "$0")/brain" 2>/dev/null || { echo "Buddy's other files aren't here."; exit 1; }
fail() { echo; echo "$1"; exit 1; }
[ "$(uname -m)" = arm64 ] || fail "Buddy needs a Mac with an Apple chip (M1 or newer)."
[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 14 ] || fail "Buddy needs macOS 14 or newer."
B="$HOME/.buddy" UV="$HOME/.buddy/uv/uv" PY=.venv/bin/python
export UV_PYTHON_INSTALL_DIR="$B/python" UV_CACHE_DIR="$B/uv-cache" UV_NO_CONFIG=1 UV_PYTHON_INSTALL_BIN=0

if ! "$PY" -c "import sys; sys.exit(sys.version_info < (3, 12))" >/dev/null 2>&1; then
  echo
  echo "      .-------."
  echo "     /         \\      Hi! Buddy is getting ready."
  echo "    |   #   #   |"
  echo "     \\         /      First Python, the language it's written in: about 40 MB."
  echo "      '-------'"
  echo
  if ! "$UV" --version >/dev/null 2>&1; then
    mkdir -p "$B/uv"
    curl -fL --retry 3 -# -o "$B/uv.tar.gz" https://github.com/astral-sh/uv/releases/download/0.14.0/uv-aarch64-apple-darwin.tar.gz || fail "Is the internet on? Start this again to retry."
    echo "9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1  $B/uv.tar.gz" | shasum -a 256 -c - >/dev/null || { rm -f "$B/uv.tar.gz"; fail "The download arrived damaged. Start this again to retry."; }
    tar -xzf "$B/uv.tar.gz" -C "$B/uv" --strip-components 1 && rm -f "$B/uv.tar.gz"
  fi
  "$UV" venv -q --clear --seed --managed-python --python 3.15 .venv || fail "Python didn't install. Is the internet on? Start this again to retry."
  rm -rf "$UV_CACHE_DIR"
fi

if ! cmp -s requirements.txt .venv/installed.txt; then
  if [ -z "$BUDDY_PLAIN" ] && "$PY" -c "import tkinter; tkinter.Tcl()" >/dev/null 2>&1; then
    echo "A small window with a progress bar comes next. You can close this one."
    nohup "$PY" setup_window.py >/dev/null 2>&1 &
    exit 0
  fi
  rm -f .venv/installed.txt
  "$PY" -m pip install -q --disable-pip-version-check -r requirements.txt &&
  "$PY" -m pip install -q --disable-pip-version-check --no-deps faster-whisper==1.2.1 || fail "The lines above say what went wrong. Often it's the internet. Start this again to retry."
  cp requirements.txt .venv/installed.txt
fi
"$PY" shortcut.py || fail "Buddy.app couldn't be made."
[ -n "$BUDDY_NO_OPEN" ] || open "$HOME/Applications/Buddy.app"
echo "Look for the two eyes in the menu bar. Next time, open Buddy from your Applications."
