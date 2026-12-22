"""Makes the "Buddy" shortcut on the desktop: a double-click starts the brain in the
tray, which does the rest. Only where Buddy can't run a model without LM Studio or Bionic
does it open that too. The button under Set up does the same. Again after moving or renaming the folder:

    .venv\\Scripts\\python shortcut.py

Needs the .venv that start.cmd sets up on its first run.
"""
import os
import subprocess
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent


def make(bb):
    """bb is buddy_brain, which the app has running already. Returns where the shortcut is."""
    # The tray icon's face, scaled up in big pixels like the buddy's own screen.
    ico = HERE / "buddy.ico"
    face = bb.icon_image(bb.COLORS["loaded"]).resize((256, 256), Image.NEAREST)
    face.save(ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

    pythonw = HERE / ".venv" / "Scripts" / "pythonw.exe"
    script = HERE / "buddy_brain.py"
    # pythonw, not start.cmd: no console window flashing up.
    # The paths go through the environment: a $ or a quote in a folder's name stays what it is.
    ps = (
        "[Console]::OutputEncoding = [Text.Encoding]::UTF8;"
        "$ErrorActionPreference = 'Stop';"
        "$f = [Environment]::GetFolderPath('Desktop') + '\\Buddy.lnk';"
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($f);"
        "$s.TargetPath = $env:B_EXE; $s.Arguments = $env:B_ARGS; $s.WorkingDirectory = $env:B_DIR;"
        "$s.IconLocation = $env:B_ICO + ',0'; $s.Description = 'Starts Buddy'; $s.Save(); $f"
    )
    env = dict(os.environ, B_EXE=str(pythonw), B_ARGS=f'"{script}"' + (" --start-bionic" if bb.lm_studio() and not bb.can_run_itself() else ""), B_DIR=str(HERE), B_ICO=str(ico))
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, encoding="utf-8",
                         check=True, env=env, creationflags=bb.NO_WINDOW)
    return out.stdout.strip()


if __name__ == "__main__":
    import buddy_brain
    print("made", make(buddy_brain))
