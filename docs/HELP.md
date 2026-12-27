# Help: problems, updating, removing

On a Mac? [Buddy on a Mac](../MAC.md) has starting, updating, removing and what to do when something's wrong.

- [When something doesn't work](#when-something-doesnt-work)
- [Updating](#updating)
- [Where Buddy keeps things](#where-buddy-keeps-things)
- [Removing Buddy](#removing-buddy)
- [What it can't do](#what-it-cant-do)

## When something doesn't work

**Installing**

| What you see | What helps |
|---|---|
| "Windows protected your PC" | It isn't signed. **More info**, then **Run anyway** ([why, with a picture](../README.md#windows-warns-about-it)) |
| "Buddy's other files aren't here" | You started it inside the ZIP. Right-click the ZIP, **Extract All**, and double-click **Start Buddy** in the folder that makes |
| "Windows is missing Microsoft's Visual C++ runtime" | Install [Microsoft's](https://aka.ms/vs/17/release/vc_redist.x64.exe) (x64), then double-click **Start Buddy** again |
| "Setting up didn't work" | The lines above it say why. Usually the internet: start it again. If it keeps failing, quit Buddy, delete the folder `brain\.venv` and start once more |
| Nothing happens, or no icon | The icon can hide behind the **^** next to the clock. Buddy runs once: starting it again does nothing if it's there already. Else look at the end of `brain\brain.log` |
| It greets you at every start, and forgets settings | `brain\config.json` can't be read (`brain.log` says so). Fix it or delete it: that resets the settings, not your chats or memories |

**Set up's downloads**

| What you see | What helps |
|---|---|
| "The download keeps failing" | Press the button again: it carries on where it was, also after a restart |
| "…can't be verified" | The PC's clock is wrong, or an antivirus or company network looks into the connection |
| "…keeps arriving damaged" | Something on the way changes it. Try another connection |
| "That needs … GB free" | It counts what's left to download and room to unpack. The same model in LM Studio isn't downloaded again |
| "llama.cpp doesn't start on this PC" | Usually the Visual C++ runtime (above) or an old graphics driver |

**Using it**

| What you see | What helps |
|---|---|
| "i have no model to think with yet" | **Set up**, and press the button |
| "my brain's asleep… (LM Studio is closed)" | Buddy has no model of its own to fall back on. Open LM Studio (or Bionic), or press the button under **Set up** |
| "brain fog…", or the model didn't start | Close what else uses the graphics card. A newer driver helps too; or **Advanced**, **Model runs on**, CPU only. `brain\engine.log` has the reason |
| The first answer is slow | The model is loading. It stays for 10 minutes after you last talked |
| It sounds like a robot | That's a Windows voice. **Set up** adds a natural one; if it's there and doesn't speak, see `brain\kokoro.log` |
| It doesn't hear you | Windows **Settings**, **Privacy & security**, **Microphone**: let desktop apps use it. Then pick the mic under **Voice**, and under **Live talk** for that. Without Parakeet (**Set up**), speech recognition is still downloading the first time |
| Live talk doesn't start | It needs an NVIDIA card and most of its memory: close games and other AI apps. Then `brain\live_talk.log` |
| It interrupts itself in live talk | It hears its own voice from the speakers: use headphones, or turn it down |

Still stuck? Open an issue and say what you did, what happened, and which Windows, graphics card and
RAM you have. **Read a log before you post it and take out what's private:** logs have your questions, its answers, your
Windows user name in paths, and names of your files and apps in them.

## Updating

Your settings, chats, memories and models aren't in the ZIP, so a new version doesn't touch them.

1. Quit Buddy: right-click its icon next to the clock, **Quit**.
2. Download the new ZIP and extract it. Copy what's in its folder over your `Buddy` folder and let Windows replace the files.
   Don't delete the old folder first: your settings and chats are in it.
3. Double-click **Start Buddy** once. If the new version needs other Python packages, it gets them now.

If you've changed files yourself (`buddy\config.h`, say), keep a copy: those are replaced. With an ESP32, flash the new
firmware too ([how](BUDDY.md#setup-build-flash)); its stats stay.

To be safe, copy `brain\config.json`, `brain\personalities.json`, `brain\chats` and `Documents\Buddy` somewhere before you update.

## Where Buddy keeps things

`C:\Users\you` stands for your own user folder.

**With personal things in it**

| Where | What |
|---|---|
| `C:\Users\you\Documents\Buddy` | the memory: what you asked it to remember, what you asked it to forget (`Forgotten.md`), the diary, and `Drawings`. It's this folder also when OneDrive has moved your Documents. Another place if you set `vault` |
| `brain\chats` | your chats, a file each |
| `brain\live_memory.json` | the last things said in live talk |
| `brain\dream.json`, `brain\first.json` | last night's dream (it can mention what you talked about), and when it last wrote to you on Discord |
| `brain\personalities.json` | the personalities you made |
| `brain\config.json` | your settings; also a model server's key, or the camera's login, if you put one there |
| `brain\discord_token.txt` | your Discord bot's token: like a password |
| `buddy\secrets.h` | with an ESP32: your WiFi password, the login, and your location if you set it |
| `brain\*.log`, `brain\brain.log.1` | logs, with parts of what was said, also with Memory off |
| `C:\Users\you\.buddy\draw\*.log` | the picture maker's logs |

**Only programs and models**

| Where | What |
|---|---|
| `brain\.venv` | Buddy's Python packages |
| `C:\Users\you\.buddy` | what Set up downloaded: llama.cpp, models, the voices, Parakeet and their Python, the pictures' engine and models |
| `C:\Users\you\.cache\huggingface\hub` | Whisper, the speech recognition when Parakeet isn't there: `models--Systran--faster-whisper-small`, `-base.en` and `-tiny.en` (`-base` or `-medium` if you picked that one). Other AI programs keep things here too, sometimes the same models |
| WSL: `~/kokoro`, `~/caramel-2` | the voices from `voice/`, if you installed them there |

## Removing Buddy

Double-click `Uninstall Buddy.cmd` in the `Buddy` folder. It lists what goes and asks first, and keeps your notes in
`Documents\Buddy`. Then delete the folder. Want to keep your chats? Copy `brain\chats` somewhere first.

Or by hand (nothing went into Windows itself):

1. Quit it next to the clock.
2. Delete the `Buddy` folder. Your chats and settings are in there: keep `brain\chats` if you want them.
3. Delete `.buddy` in your user folder (type `%USERPROFILE%` into Explorer's address bar to get there).
4. Delete `Documents\Buddy` in your user folder, unless you want to keep the notes and pictures.
5. If they're there: the `Buddy` shortcut on the desktop and in `shell:startup`, the speech recognition folders named above (keep them if another program uses Whisper: it would only have to download them again), and the two folders in WSL.
6. Used Discord? Delete the bot on Discord's developer page, too.

LM Studio and its models are left as they were. If you only want the space back, `.buddy` is most of it: Set up gets it all again.

## What it can't do

- Windows 11 and Macs with an Apple chip only, and English only.
- It has been tried on one Windows laptop (RTX 3060 with 6 GB, 16 GB of RAM) and a base M2 Air (8 GB). On Windows, AMD and Intel graphics, PCs without a graphics card, and other NVIDIA cards are
  untested, and live talk, pictures and Caramel need an NVIDIA card ([on a Mac](../MAC.md#good-to-know) they don't).
- The models are small. They make things up, miscount and misunderstand: don't rely on them for anything that matters.
- Live talk takes nearly the whole graphics card while it runs. How fast it answers depends on yours
  ([what was measured, and how](../brain/README.md#live-talk)).
- The yes before risky buttons goes by a list of English words, and can miss one.
- It doesn't update itself, or tell you about new versions.
