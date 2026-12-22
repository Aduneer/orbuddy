"""Buddy's code from a copy in a temporary folder, with a home folder of its own: the tests
never see your settings, chats, memories, logs, models or a Buddy that's running. Import this
before anything of Buddy's. Only this PC can be reached from here on (the tests' own servers)."""

import atexit
import logging
import os
import shutil
import socket
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ROOT = Path(tempfile.mkdtemp(prefix="buddy tests ü ")).resolve()      # a space and an umlaut, like some user names
HOME, BRAIN = ROOT / "home", ROOT / "app" / "brain"
HOME.mkdir()
BRAIN.mkdir(parents=True)
for f in (REPO / "brain").glob("*"):
    if f.suffix in (".py", ".html", ".js", ".txt", ".ps1") and not f.name.startswith("discord_token"):
        shutil.copy(f, BRAIN)

for k in ("USERPROFILE", "HOME"):
    os.environ[k] = str(HOME)
for k, d in (("LOCALAPPDATA", "Local"), ("APPDATA", "Roaming")):
    os.environ[k] = str(HOME / "AppData" / d)
os.environ["HF_HOME"], os.environ["HF_HUB_OFFLINE"] = str(HOME / "hf"), "1"
sys.path.insert(0, str(BRAIN))
sys.dont_write_bytecode = True

_connect = socket.socket.connect


def connect(self, address):
    if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "localhost", "::1"):
        raise OSError(f"the tests don't go online ({address[0]})")
    return _connect(self, address)


socket.socket.connect = connect
logging.getLogger("brain").propagate = False                 # its log is the copy's own
logging.getLogger("brain").addHandler(logging.NullHandler())


@atexit.register
def clean():
    logging.shutdown()
    shutil.rmtree(ROOT, ignore_errors=True)
