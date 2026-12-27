# The buddy's brain

A tray program for the laptop that gives the desk buddy (`../buddy/`) words and a few
skills, from a local LLM in LM Studio, Bionic (its newer app) or another model server:

- **Chat:** type on the dashboard's Chat page (or "Talk to it" on Home). The whole answer
  shows in the chat, its first sentence on the buddy's screen.
- **Doing things:** a timer or reminder with a label, a focus session, stopping one, the
  daily goal, being quiet for a while, a scene, the day's summary. It knows today, the
  last 7 days, the weather and what's running, so "how did I do this week?" works.
- **Hearing:** hold the buddy's touch pad and talk (or **Talk** on the Chat page). The
  buddy records with its own mic; the brain fetches the recording (with the same login
  as the photo), Parakeet turns it into words on the CPU (below), and those go to the chat and
  into the answer. The moment you start talking (or typing on the Chat page) it starts
  loading Gemma and the voice, so they're ready when you're done.
- **Looking:** "what's this?" (or **Look** on the Chat page) makes the buddy say "show
  me!" and take one colour photo 2.5 s later; Gemma gets it with the question. The
  photo comes from the buddy behind its camera login, which the brain reads from
  `../buddy/secrets.h` (or `buddy_login` in `config.json`); it's never saved here.
- **Fresh lines:** about once an hour while you're at the desk, ~20 short lines (remarks
  out of nowhere, tomorrow's greetings, reactions to a pat, the evening's summing-up)
  that it uses instead of its built-in ones.
- **Speaking:** with "Speak answers" on, it says its answers out loud with Caramel-2
  ([`../voice/`](../voice/README.md)), through the laptop's speakers even while
  everything else plays on headphones. Not while the buddy is muted.

All of it is optional. When the laptop is off, asleep, or the brain is switched off, the
buddy works as before, with its own words.

## The pet on your screen

Live talk's glass orb, small, floating at the bottom right of the screen with Buddy's
eyes glowing through it: the buddy for a laptop without one, and a second face with one.
Its eyes are the ESP32's (the same shapes, blinks and glances as live talk's), and it
gets the same signals as the ESP32's face: asleep when the brain's off, eyes up and
aside with "thinking..." while it answers, "thinking hard" when the Genius has it,
talking in time with the voice with the answer's feeling (happy arcs, a frown, wide
eyes) and a little mouth, the mode's colour and look, a timer or focus session counting
down underneath. It floats gently and hops when it has something to say. Its eyes follow the mouse when it's near
and glance about otherwise; rubbing the mouse back and forth over it is a pat.

**Click it**, or press **Ctrl+Alt+B** anywhere, for the **mini chat**: the end of the app's
conversation in a glass panel above it, pictures included, with a line to type in. Enter
asks, the answer writes itself there, Esc or a click elsewhere closes it, and a click on
the conversation opens the whole chat. Move the mouse over the pet and two buttons show
under it: the chat, and a **mic** for a voice message, which goes off when you stop
talking (click again to send it sooner).

With the mini chat closed, answers and the things it says unasked pop up in a glass
bubble (long ones are cut, the rest is in the chat), unless the Buddy window is in front.
Drag it anywhere (it remembers where); double-click opens the chat; right click has the
same and **Do a trick**. Left alone it does the ESP32's little scenes every few minutes:
it teleports, chases a fly, nods off (more at night), peeks, whistles or sneezes. With an
ESP32 buddy connected the two act as one: the same scene at the same moment whoever starts
it (the fly is caught, or gets away, on both), and the pet follows the buddy's reactions,
hops, little messages and resting face. Pat the pet and the buddy enjoys it too. It hides
itself during game mode and while a full-screen window (a video, a game, slides) is in
front. **Pet on the screen** in the tray and under General switches it; the hotkey
brings it back. Clicking it never takes the keyboard from what you're typing in; only
the mini chat does.

## The chat

Shared by the app's Chat, the pet's mini chat and what the buddy says unasked. Answers
from the model show as they're written.

**Chats** (top left) lists your conversations: search, open, rename or delete them; **New**
or `/new` starts another. Each is its own context: follow-ups are about the open one. An
answer lands in the chat it was asked in, even if you've opened another meanwhile.

- **/** lists every command (`/image`, `/look`, `/timer`, `/think`, `/remember`...), and
  narrows as you type.
- **Paperclip**, paste or drop: a picture (for a model that can see) or a text file (its
  start goes into the question). The camera is the buddy's, or the laptop's without one.
  Photos stay in memory and are never saved. A photo the buddy takes to answer you shows
  in the chat too, before its answer ("what I saw").
- **Mic**: dictation. Words appear as you talk and land in the box for you to check;
  it stops when you do. Parakeet, on this laptop.
- **Graphs**: "plot sine of x", "graph x^2 from -3 to 3", or `/plot`. The model writes the
  formula, the page reads and draws it; point at the curve for the values. "Make it wider"
  or "add cosine" changes the last one. Formulas in answers are typeset.
- **Your screen**: "what does this error mean", "what's on my screen", or `/screen`. It
  takes one picture of the window you're in (not the buddy's own), shows it in the chat and
  answers about it. Only when you ask, never saved; needs a model that can see.
- **What you copied**: "make what I copied politer", "summarise what I copied", `/copied`:
  the result is in the chat and back on your clipboard. A question about it leaves the
  clipboard alone. What's marked as private, as most password managers do with a password, isn't
  read; a program that doesn't mark it can't be recognised.
- **Typing for you**: "write a haiku about rain in Notepad", "open Obsidian and type my
  shopping list", then "now add bread there"; `/write`. It opens or brings up the app,
  starts a new note (Notepad, Obsidian) and pastes the text in, then puts your clipboard back.
  After a colon ("write in Notepad: ...") it's your very words. Esc, or going to another window, stops
  it. It works in live talk too. Which apps is up to you (below); terminals, Settings, Explorer and the like never.
- **Stop** (or Esc): while it's answering, drawing, talking, typing or using an app, Send is
  Stop and ends it. What it had written stays in the chat.
- **Using apps**: "in Calculator, work out 18% of 240", "turn off the status bar in
  Notepad", then "now turn it back on"; `/use`. It presses the app's own buttons and menus
  by name (no mouse, no keys), shows every step in the chat and checks the result. In
  Calculator and Notepad until you allow more (the hand next to an app, under Laptop);
  never in browsers, terminals, Settings, stores or password managers. A button that
  sends, deletes, buys, saves or closes something waits for your **Yes, press it** in the
  chat; it knows them by English words, so it can miss one. Esc or Stop ends it. In live talk it does the same and says the result, except
  for buttons that need a yes. Short tasks only, one app at a time.
- **On Discord** (off until you set it up, under Discord in the settings: ~3 minutes): message
  your own bot from your phone, or @mention it in a server. Pictures, text files and voice
  messages work, and pictures it makes are sent there; "stop" stops it. It answers
  whoever made the bot. From there it can't touch the laptop: no typing, apps, music, screen,
  clipboard or camera. Those chats are in the app too, in a chat of their own. In a server,
  what it remembers about you stays out of it. The laptop has to be on.
  Your **friends** can @mention it too, in the servers you switch on there. They can chat and
  show it pictures or files, and ask for pictures if you allow that; they can't set timers,
  change its personality or learn anything about you, not even whether you're there. 12
  questions in 10 minutes each, one at a time. Pictures asked for on Discord, by you too, are
  kept clean: Gemma E2B (on the processor) checks the request and the finished picture, and
  without it an ordinary chat model does; with only an uncensored one, none are made.
  **Voice channels**: join one and write "join" (in a server: `@Buddy join`): live talk, over
  Discord. It hears only you; others hear its answers, so its memory, your day and the laptop
  stay out of it. "leave", or leaving yourself, ends it. Needs PyNaCl and davey
  (`requirements.txt`). Written questions still get answers during a call. Say or write "play the
  airhorn" for the soundboard ("soundboard" lists it); it also drums after its own jokes. An older
  bot may need the Connect, Speak and Use Soundboard permissions.
  `help` lists what it can do; its owner's `guide` posts that for everyone, pinned if it may.
  **It can write first** (off until you switch it on, or write "message me first"): at most twice
  a day, 9 to 21, privately, while you're away from the laptop; unanswered, it stops (`first.py`).
  In a server you tag it. With **Message Content Intent** on (developer page, Bot) you needn't in
  channels named after it (`#ask-buddy`) or in the chat of the voice channel it's in.
  **Graphs** come as pictures ("plot sin(x)"), also when asked for out loud. Pictures work during
  a call too, smaller, or right after it if there's no room. **Timers and focus
  sessions** set on Discord ping you there when they're over.
- **Pictures** it makes appear in the chat; click one to see it large, ask about it or
  make another.
- **Finish my sentences** (under Answers): the rest of your sentence in grey, Tab takes
  it. From things you've said before, or from the model if it's loaded and idle.

Chats are kept over restarts, a file each in `chats/`, while Memory is on; with it off
nothing new is written, and what you said meanwhile isn't written later either. `/clear`
empties the open one. The chats from the buddy's open page and from Discord servers are for
reading: what you type while one is open starts a new chat of your own, since whoever asks
there next is answered with that chat in mind.

## Without a buddy

The ESP32 buddy is optional too. With no address set (`buddy` in `config.json`, or
**Buddy's address** under General in the settings window), or while the buddy is off or
unplugged, the laptop is the buddy: **Chat...** in the tray (or a left click on the icon)
opens the brain's window at its chat, where you type to it, and it answers in
the chat and out loud. Live talk, memory, drawing, hands on the laptop, the Genius and
the stories work as before. Timers, focus sessions and "be quiet for 20 minutes" run on
the laptop and are said out loud when they end. What needs the hardware isn't offered:
its scenes, its summary screen, the daily goal, the camera's "what's this?", holding its
pad to talk (live talk is the way to talk to it). Brain on and Speak answers are kept in
`config.json` (`brain_on`, `speak`) instead of on the buddy.

With an address set, it looks for the buddy every 20 s (2 s at most each time) and
switches over the moment it answers; when it stops answering, the laptop takes over
again with the same switches. The app's chat stays its own either way: answers to it also
show on the buddy's screen, and what the buddy is asked shows in the app.

## Graphics card and RAM: you're in control

The model (Gemma 4 E2B to start with; E4B is a 6.3 GB file) and the voice, if it's one that
runs on the card (Caramel: ~3.5 GB), are only loaded while they're needed. Nothing loads when the brain starts: the big **Load**
button at the top of the settings window does, or a question, or starting to talk to it.
It stays for the keep-loaded time after your last question (10 minutes by default), the
voice likewise, and **Unload** in the same place frees it at once. Idle lines are only
written while the model is loaded anyway (after a mode switch, or hourly), never by
loading it just for them.

The tray icon shows it: **bright eyes** = model loaded, **dim** = on but not loaded,
**blue-grey** = waiting for Bionic, **grey** = off.
Its menu has what changes day to day, with the settings window's names: **Brain on** (off
unloads everything and stops), **Speak answers**, **Pet on the screen**, **Preset**, **Mode**, **Live talk**,
**Chat...**, **Desk buddy...** (with a buddy set), **Settings...**, **Start Bionic** (when
it's closed) and **Quit**.

**One window for all of it.** Chat..., Desk buddy... and Settings... (and a left click on
the icon, which opens the chat) open the same window at a different section. At the top
of its sidebar: **Chat** (above), **Live talk** (the
picks and the Start button; the conversation gets its own big window), **Desk buddy** (the
ESP32's dashboard, shown inside: its timer, stats, senses and settings; only with a buddy
set). Below, the settings. The window is a page the
brain serves on `127.0.0.1:47814`, opened as an app window (no address bar) in Edge or,
without Edge, in the default browser if it's Chromium-based (Chrome, Brave,
Vivaldi); otherwise a normal tab. It's laid out like a settings app: sections in a
sidebar, one section on the right at a time (the window remembers which), every setting a
row with its name and a line of help on the left and its control on the right. The search
box at the top of the sidebar (or `/`, Ctrl+F) matches names, help text and related words
("headphones", "tts", "llm"): every section with a match shows at once with only the
matching settings, the sidebar counts them, and Enter (or a click on a section) jumps to
the setting and highlights it. The sections:

- **General**: **Brain on**, **Speak answers**, **Stories** (below), **Game mode** (with the
  game running now), and tools: **Write new lines** (loads the model), **Open the log**,
  **Dashboard**;
- **Answers**: **Presets** (Smart / Balanced / Fast / Unhinged / Genius, tiles saying what
  each is like and what it's made of; one click sets model, voice engine, listening, length
  and sometimes the mode; "Your own mix" when the settings match none), **Model** (Everyday
  or Uncensored), **Listening** (Accurate or Instant; greyed out beside the Genius model,
  which always listens its own way) and **Answer length** (One line, Short, Long when
  asked, Always full), and **Your own models** (next section);
- **Personality**: the modes, a tile each with its two voices, Caramel and Kokoro, and
  your own (below);
- **Voice**: **Voice** (Caramel female or male, a Kokoro voice, or a Windows robot),
  **Feelings in the voice** (Caramel only), **Test the voice**, **Speaker** and
  **Microphone** (the buddy's mic or a laptop input, see below);
- **Live talk**: the start button and the personality, model, voice and mic it starts with;
- **Memory**: its switch and folder, what it knows about you (add or remove facts) and
  the diary's last days;
- **Images**: a box to make one from your exact subject, the pictures so far, and how
  they're made (below);
- **Laptop**: what it may do and which apps it may open (below);
- **Advanced**: what the model and Kokoro run on, how long things stay loaded, Caramel's
  quality, Kokoro's robot finish, the Windows voice's speed, what hears you (Parakeet or Whisper) and the two Whisper sizes, how
  often idle lines are written and when an away story starts. One list in the brain
  (`ADVANCED`) builds this section and checks its values.

Above every section sits the load bar: the model, mode and voice it would use, whether
they're loaded, and **Load** / **Unload**. Quitting from the tray closes the window too
(it sees `quitting` in the state; Quit waits 2 s so it can).

Only this computer can reach it, and changes need a token the page carries (another
website open in your browser can't change settings).

Choices made in the window or the menu are saved in `config.json`.

The dashboard has the same switches ("Laptop brain" on Settings, "Speak answers" on Chat),
so you can flip them from your phone. They're stored on the buddy, so both always agree.

If Gemma is already loaded by something else (Bionic's own chat), the brain uses that
copy instead of loading a second one, and "Unload" never touches it.

## LM Studio, Bionic, or neither

While LM Studio or Bionic is open, the brain uses it. When neither is, it runs the model itself (`local.py`), with the
same model files and llama.cpp, whoever put them there; so no other app has to be open. It never switches under a
loaded model, and **Run the chat model itself** makes it do that always. It never starts LM Studio on its own, unless
that's the only way it can think: then the desktop shortcut opens it, and with it closed a question gets "my brain's
asleep" at once. (Asked about its server while no app runs, LM Studio's `lms` command starts the app hidden in the
background, so the brain never asks.) Bionic's API server doesn't start with the app: the brain switches it on (port
1235, this computer only).

## Start

The **Buddy** shortcut on the desktop starts the brain in the tray, which does the rest; so does `start.cmd`. One copy runs
at a time, so a second double-click does nothing.

The first `start.cmd` sets up `.venv` with what `requirements.txt` lists, and again
when that changes or a setup stopped halfway. `setup_window.py` shows how far it is; what pip says is in `setup.log`. Then `.venv\Scripts\python shortcut.py`
makes the desktop shortcut; run it again after moving or renaming the folder. After
updating Buddy, quit it and run `start.cmd` once: the shortcut doesn't look for new packages. Without
Python on the PC, `start.cmd` gets a copy just for Buddy with uv, into `~/.buddy`.

The first time, the window opens by itself and you meet Buddy (`meet.js`): a hello, the model and voice,
a flight through the app, and then it leaves the window and becomes the pet on your desktop. The orb in the
window is drawn like the pet, with the same shader and clock, so the pet can take over at that very pixel. You can skip it at
any moment, turn its sound or animations off, and use the keyboard (Enter goes on, Esc leaves). Its spoken lines are
recordings in `brain/meet`, so it talks before any voice is installed. **Help** in the sidebar has all of it again.

**What it thinks with:** LM Studio or Bionic with a model, another **Model server**, or its own llama-server
(`local.py`, port 18094, **Run the chat model itself**). **Set up** (`installer.py`) is for a PC with none of them: it reads
the graphics card and RAM from Windows, suggests E4B from 8 GB on the card and E2B below, and downloads llama.cpp
(the CUDA 12 build with an NVIDIA card, else the Vulkan one), the model with its eyes, and Kokoro with a Python of its
own. All of it goes into `~/.buddy`; the versions are fixed and each file is checked against its SHA-256 before use.
Only the 6 GB case is measured; the rest of the advice follows from the files' sizes. Before it starts it checks the disk
for what's left to download plus room to unpack; a stopped download carries on where it was, and llama.cpp has to start once
before it counts as installed. Kokoro on Windows runs on the
processor: first sound after ~0.5-0.7 s, the same as in WSL. With an NVIDIA card it also offers Caramel (our PyTorch version,
`../voice/README.md`) and the pictures' engine and models. PyTorch is downloaded and unpacked by Buddy itself, so that
carries on after a break too; one small calculation on the card has to work before Caramel counts as installed.

**Its ears** are NVIDIA's Parakeet TDT 0.6B v2 (int8, about 650 MB), which Set up brings with a Python of its own, because
onnxruntime has no build for Python 3.15 yet. `hearing.py` starts it (`../voice/parakeet_ears.py`) and talks to it over a
pipe; it goes when the model goes. On 12 sentences in one voice and one mic it got 4 of 147 words wrong, as many as
Whisper small, and took 0.21 s a sentence on the processor instead of 1.8. It only knows English. So Whisper hears you without it, with another
`stt_language`, or for ten minutes after it broke; it downloads its model (464 MB for "small") the first time.
Below, where it says Whisper, that was measured before Parakeet.

To start it with Windows, put the Buddy shortcut in `shell:startup`.

## Your own models

The models named here are the ones it was tuned and measured with, on a 6 GB card. They're
recommendations: nothing is bundled, and a bigger card can run bigger and better ones.

- **Everyday model**: any chat model in LM Studio shows under **Model**. Presets whose
  model isn't installed are greyed out and say what they need.
- **Another server**: **Model server** takes the address of anything that speaks the
  OpenAI API (Ollama `http://127.0.0.1:11434`, llama.cpp, vLLM); its models fill the list.
  A key, if it wants one, goes in `config.json` as `server_key`. It's only sent to that server, and
  forgotten when you change the address: put the new one in after that. Your questions then go to
  that address, so a server elsewhere means they leave this laptop.
- **Genius**: any `.gguf` file; it runs with its experts in RAM, made for MoE models.
- **Live talk**: any `.gguf` in LM Studio's folder or your own **Models folder** can be picked.
- **llama.cpp folder**: live talk, the Genius and the picture helpers run llama-server
  themselves. Empty, that's the one LM Studio or Bionic brings; or enter the folder of your own
  (a CUDA 12 build, with the files of its `cudart` zip in it). `engine.py` finds both. A change
  counts from the next start of live talk or the Genius.

Tools need a model that supports tool calls, and photos one that can see.

## Settings

At the top of `buddy_brain.py`; a `config.json` next to it (gitignored) overrides any of
them, for example `{"gpu": "off"}` to keep the model off the graphics card:

| key | default | |
|---|---|---|
| `buddy` | `""` | the ESP32 buddy's address, like `http://192.168.1.50`; empty: no buddy, the laptop is it |
| `model` | `google/gemma-4-e2b` | an LM Studio model key, from `lms ls`; `google/gemma-4-e4b` is the smarter, slower one |
| `server` | `""` | another OpenAI-compatible server, like `http://127.0.0.1:11434`; empty: LM Studio/Bionic |
| `server_key` | `""` | its key, if it wants one (only here, never shown or logged; cleared when `server` is changed in the settings) |
| `hat`, `snow` | `true`, `false` | from the 1st of December to the 6th of January: a Santa hat on the orb (`xmas.py`), and snow in the window (`snow.js`) |
| `autocomplete` | `true` | finish your sentences in the chat; with a `server` on another computer only from what you've sent before, never by sending it a draft |
| `gpu` | `auto` | `auto` (LM Studio splits it by free GPU memory), `off` (CPU only), `max`, or 0–1 |
| `mode` | `normal` | who it is: a key of `MODES` (tray: Mode) |
| `character` | Normal's | replaces Normal mode's personality description |
| `chat_ttl_s` | `600` | how long the model stays loaded after you talk to it |
| `lines_every_s` | `3600` | how often it writes new lines while you're there |
| `voice` | `""` | who speaks: `""` = a Windows voice (nothing to install), `caramel-2-female`/`-male`, a Kokoro voice (`af_heart`, `bm_george`, `am_puck`...), or a Windows voice by name; set by the mode and preset |
| `escalate` | `auto` | hard questions to the Genius: `auto` (hard ones and when asked), `asked` (only "think hard..."), `off` |
| `style` | `careful` | `careful` (Accurate) or `quick` (Instant): how it listens (below); the Genius model ignores it |
| `speaker` | `""` | the output it talks through, by (part of) its name as Windows shows it; `""` = the default device |
| `voice_ttl_s` | `600` | how long the voice stays loaded after it last spoke |
| `ears` | `parakeet` | what hears you: `parakeet` (English, once Set up has brought it; else Whisper) or `whisper` |
| `heard_words` | hey body = hey buddy, ... | words it keeps getting wrong: `{"what it hears": "what you said"}`; yours replace the ones it comes with |
| `stt_live_model` | `base.en` | the quick Whisper that writes along while you talk |
| `kokoro_finish` | `0.6` | Kokoro's machine finish, 0 (clean) to 1, for a voice that isn't the mode's own (each mode has its own finish) |
| `robot_rate` | `1` | a Windows voice's speed, -10 to 10 |
| `kokoro`, `kokoro_port` | `~/kokoro`, `7862` | Kokoro's folder in WSL and its server's port |
| `kokoro_device` | `cuda` | where Kokoro runs: `cuda` (after `kokoro_setup.sh --gpu`; the CPU if that isn't set up) or `cpu` |
| `kokoro_in_wsl` | `false` | the Kokoro in WSL speaks even if Set up put one on Windows, which only runs on the processor |
| `mic` | `""` | what hears you: `""` the buddy's mic, or a laptop input by name (settings: Microphone) |
| `live_who` | `auto` | live talk's character: `auto` (the mode the chat is in) or any mode's name |
| `live_model` | `e4b` | live talk's model, `e4b` or `e2b` (Unhinged always brings the uncensored E2B) |
| `live_voice` | `lewis` | live talk's voice: `lewis` (Kokoro) or `caramel` (which brings E2B) for each personality's own, or one voice for all of them, like `af_heart` or `caramel-2-male` |
| `drawing` | `true` | "draw me a...": real pictures with Z-Image Turbo (settings: Drawing) |
| `draw_size` | `medium` | `small` 512, `medium` 768, `large` 1024, `wide` 1024×576, `tall` 576×1024; live talk at most 768 |
| `draw_quality` | `best` | `best` 8 steps, `fast` 4 (about half the time) |
| `draw_rewrite` | `true` | the uncensored E2B adds detail after your words; off: your words exactly |
| `draw_free` | `true` | the desk: unload the chat model and voices while drawing, so it gets the whole card |
| `draw_open` | `true` | open the picture on the laptop's screen when it's done (the desk) |
| `laptop` | `true` | let it press the media keys, change the volume, open apps and lock the screen (settings: Laptop) |
| `open_apps` | Calculator, Clock, Notepad, ... | the Start-menu names it may open; nothing else |
| `type_apps` | Notepad, Obsidian | of those, the ones it may type into when you ask |
| `discord` | off | Buddy on Discord; its token goes in `discord_token.txt`, not here |
| `discord_first` | off | it messages you first on Discord now and then |
| `discord_servers` | none | the servers (ids) where your friends can @mention it; `discord_draw`: they may ask for pictures |
| `use_apps` | Calculator, Notepad | of those, the ones whose buttons it may press when you ask |
| `screen` | `true` | may look at your window or clipboard, only when you ask |
| `live_mic` | `""` | live talk's mic, by (part of) its name; `""` = Windows' default (settings: Live talk) |
| `voice_steps` | `10` | the streamed voice's quality, 4–16: fewer starts sooner and runs faster |
| `stt_model` | `small` | Whisper's size for hearing: `tiny`, `base`, `small`, `medium` (bigger is slower and better) |
| `stt_language` | `en` | the language you speak to it in English; `""` lets Whisper guess (short questions get guessed wrong) |
| `answer_length` | `auto` | `line` (one sentence), `short` (~30 words), `auto` (long when asked) or `long` (as the message needs) |
| `game_mode` | `true` | spot games and free the graphics card while they run (settings: General) |
| `tool_web`, `tool_calc`, `tool_files` | `on`, `on`, `ask` | the tools: `off`, `ask` (first) or `on` (settings: Tools) |
| `searxng` | `""` | your SearXNG's address, for web search; empty: Wikipedia |
| `folders` | `[]` | where it may read text files; empty: nowhere |
| `memory` | `true` | remember what you ask it to and keep a diary of your chats (settings: Memory) |
| `vault` | `~/Documents/Buddy` | where the memory's notes live |
| `games` | Roblox, Minecraft | process names that are games even in a window; anything else counts only when full screen |
| `buddy_login` | from `../buddy/secrets.h` | `user:password` for the buddy's camera, for "what's this?" |
| `wsl_distro`, `caramel` | `""`, `~/caramel-2` | where the voices live; `""` = WSL's default distro |

Describe the character's style rather than giving example lines: the model copies
examples word for word. And leave out backstory: told it was a creature "afraid of
water", it brought up water in every other answer.

## Modes: who it is

**Mode** in the tray, or say "switch to sprocket mode", "talk like a detective", "be normal
again". Each mode is a personality and a voice:

| Mode | Who it is | Caramel voice | Kokoro voice |
|---|---|---|---|
| Normal | cheeky and confident, fairly sure it's the cleverest thing on the desk | female | Heart |
| Sprocket | a tiny alien mechanic stranded on your desk: lowercase, short excited bursts, baffled by human habits | male | Puck, full machine finish, a bit slow |
| Winston | a dry, polite British butler, in proper sentences | male | Lewis |
| Coach | a drill sergeant: short barked orders, calls you "recruit" | male | Onyx |
| Commentator | your desk life as live play-by-play | male | Eric |
| Zen | slow, soft, few words, images from nature | female | Emma |
| Noir | a world-weary 1940s detective, every question a case | male | Lewis |
| Mad genius | a theatrical mad scientist with no filter; the Genius preset's own | male | George |
| Unhinged | a foul-mouthed desk gremlin that roasts you with love; the Unhinged preset's own | female | Heart |

The preset picks the engine (Caramel or Kokoro), the mode picks which of its voices; a
voice chosen by hand under **Voice** lasts until the next mode or preset. A switch
clears the last few exchanges, so the old character doesn't leak in, and rewrites the
idle lines in the new one. The modes are `MODES` in `buddy_brain.py`.

**Your own.** Under Personality, **+ Make your own**: a name and a few words about them,
and **Write it up** has the model turn that into a whole character, with eyes, a colour
and voices that suit it. Change anything, then **Save and use**; or skip the model and
save your own words. It works like any other mode at once: "switch to captain biscuit",
debates, live talk (from its next start), the pet's and the buddy's eyes and light. They're
in `personalities.json`; the pencil on a tile changes or deletes one.

While it speaks, the brain sends the voice's loudness to the buddy 20 times a second
over the live line, and the buddy's face talks along: eyes and a small mouth moving
with the words, the LED pulsing in the mode's colour (see `../docs/BUDDY.md`).

**Feelings.** Every answer ends with how it was said, one word from its mode's list
("[excited]"), which the brain takes off before anything shows or is remembered. On
Caramel it picks the tone: happy, excited, serious or shout; calm and thinking are its
plain voice. Only a line that's really excited (an exclamation mark, no numbers) gets a tone: they
garble more. `saying.py` first turns numbers, units and dates into words, for both. On Kokoro, which has no tones, excited and shout speed it up a little and
serious slows it down. On the buddy, happy, excited and shout show in the eyes while it
talks (happy, wide, determined); the rest keep the mode's look, so Zen keeps its eyes
closed. **Feelings in the voice** in the settings window turns the voice part off (the eyes still
follow): the tones are less clear than Caramel's plain voice. Whisper heard 2 or 3 of 8
test lines wrong in happy, excited, serious or shout, and none in the plain voice.

| Mode | Feelings it can pick |
|---|---|
| Normal | happy, excited, thinking, serious, calm |
| Sprocket | happy, excited, thinking, serious |
| Winston | calm, thinking, serious, happy |
| Coach | shout, excited, serious |
| Commentator | excited, shout, serious, calm |
| Zen | calm, thinking |
| Noir | serious, thinking, calm |
| Mad genius | excited, thinking, serious, happy, shout |
| Unhinged | happy, excited, shout, serious |

The tag goes at the end because at the start it cost right answers: on E2B, 34 of 48
sums and quick facts were right with it first, 42 with it last, 45 without one. The
voice waits for the whole answer either way. Caramel's own "thinking" tone stays out
(lines came out ~75% longer, with stammers it made up), and so do its pause marks
(`<p:200>`): they're hints, and they stretched a 3.5 s line of Sprocket's to 11 s.

## Memory: what it remembers

Say **"remember that my sister is called Nora"** (or "don't forget...", "note that...", "add to memory that...";
"add that to memory" saves what you just told it;
"keep in mind...") and it saves it; **"forget about the exam"** takes it out again
("forget everything" empties it). From then on it knows: "what's my sister called?",
"what do you know about me?". It works the same at the desk and in live talk.

It all lives in a folder of plain Markdown notes on the laptop, `~/Documents/Buddy`
(`vault` in `config.json`), which Obsidian opens as a vault. **Open the memory folder**
in the settings window goes there:

- `About you.md`: what you asked it to remember, one line each, with the date. Edit it
  freely; it's read fresh before every answer.
- `Forgotten.md`: what you told it to forget, so a wrong forget can be undone by moving
  the line back.
- `Diary/2026-12-21.md`: every exchange of the day, one line each, marked "desk" or
  "live talk". A later day's first session (while the model is loaded anyway, never
  loading it just for this) adds a short summary of the day.

Recall is plain word overlap, no embeddings: the facts go into every answer while
they're few (the ones that match the question once they're many), and past days only
when the question shares words with them or asks about the past ("yesterday", "what did
I say...", "do you remember"), which brings the last week's summaries. "Remember that"
and "forget" are your own words caught by a pattern (`memory.command`), never the
model's decision: a small model asked to decide when to remember would save things
nobody asked it to. **Memory** in the settings window switches all of it off: nothing new is
written then, from the Memory page or the welcome either, until you switch it on again; what's there stays until you delete it. The
notes stay on the laptop; what it remembers can show up in its answers to you in Discord's
direct messages, and goes along with your questions if you point it at a model server
elsewhere.

Measured with E2B: it answers from the facts ("nora is her name"), lists them when
asked, says its memory is empty rather than guessing, and summed up a test day in
0.5 s.

## Drawing: real pictures

"Draw me a dragon reading in a cosy library", "generate an image of a red sports car",
"a picture of a castle", "can you paint a sunset": a real picture, by **Z-Image Turbo**
(6B, 8 steps) through stable-diffusion.cpp's `sd-server` (`draw.py`). The prompt is your own
words first, then detail (style, light, colours) from the **uncensored E2B** (the
Unhinged model), run on the CPU beside the drawing server so it takes nothing from the
card (~3 s to start, then ~2-3 s a prompt). The regular Gemma toned explicit asks
down when it wrote the whole prompt; now nothing can take your words out, and a
refusal is dropped (`draw.REFUSAL`). Z-Image Turbo has no safety filter of its
own, so what it draws on your own machine is up to you; on Discord requests and pictures are
checked first.

- **At the desk** (or `/draw a fox` in the dashboard chat, once that browser has the buddy's password) it answers "drawing it..." at once, paints at the chosen size, saves the
  picture in the memory folder's `Drawings`, shows it in the chat and, with **Open it when
  it's done** on, opens it on the laptop's screen too.
- **On the Images page** you type what you want; it lands in the gallery there.
- **In live talk** it paints at 512×512 on the whiteboard, with the prompt as its
  caption ("painting… N s"); click the picture to see it full size. Plots and diagrams
  stay the whiteboard's own drawings.

Plain requests ("draw me", "paint", "picture of", "generate an image of") always draw.
Vaguer ones ("show me what a cat on the moon would look like", "visualise a cyberpunk
city") go to the model as a `draw_picture` tool (live talk: a `picture` command), so it
decides; "I'm drawing a blank" or "the history of painting" never draw. Planned on a
guess while you're still talking, the drawing server starts loading right away
(`Drawer.warm`).

The **Images** section of the settings window has the switch, Size, Quality, "Add detail to
my words", "Free the graphics card while drawing", "Open it when it's done" and the
drawings folder. Freeing the card makes the desk faster than live talk: the chat model
and voices step aside (they load again on the next question) and the picture gets the
whole card; after a picture the idle server keeps only ~0.2 GB of it.

Measured on the RTX 3060 Laptop: 512×512 in ~5 s and 768×768 in ~12 s on an empty card;
beside live talk's E4B, 8 s and 21 s (E4B kept answering). The weights live in RAM
(`--offload-to-cpu`, ~6.5 GB) and go to the card while it paints, so it fits beside a
chat model; the server stops after 5 idle minutes. The very first picture after the
files left Windows' disk cache took 61 s. Beside live talk (E2B, Whisper, Kokoro: ~1.5 GB
free) a cat once took 83 s: with no VRAM budget it spilled into shared memory.
`--max-vram -0.3` keeps 0.3 GB free and streams the rest from RAM instead (same speed
where there's room: 8 s for 512 with ~1.2 GB free). Files: `~/.buddy/draw` (`sd/`: the
`sd-master-f5917dd` CUDA 12 build, using Bionic's CUDA runtime; `models/`: the Q4_K
diffusion model, Qwen3-4B Q4_K_M as its text encoder, the FLUX VAE; 6.7 GB in all).
Z-Image Turbo has no safety filter of its own.

## Hands on the laptop

"Pause the music", "skip this song", "volume down", "set the volume to 30 percent", "mute
the laptop", "open Obsidian", "lock my screen": at the desk and in live talk (`laptop.py`).
Music is the keyboard's media keys, so it works with whatever player is in front
(Spotify, YouTube in a browser, ...); the volume is the volume keys (2% a press: "set to
30" goes to 0 first, since reading the level would need COM). Apps open by their
Start-menu name, and only the ones in `open_apps` that are installed (**Apps it may open** under Laptop in the settings window: × takes one off, the box adds an installed one); web links
in the Start menu are never offered, so nothing opens the browser. "Open Chrome" gets
"that isn't one of the apps you allowed". **Hands on the laptop** in the settings
window's Laptop section switches it off.

The app comes from your own words when they name an allowed one: live talk's planner
copied its "open notepad" example for every app, and the brain's tool step dropped the
number from "volume up by 20". Tested with E2B on 20 requests (keys and apps stubbed):
right in both after that, and "be quiet", "stop the focus" and "let's play a game"
stayed the buddy's or nothing.

## Tools: looking things up, sums, files

Under **Tools**, each one is off, asks first (yes or no in the chat), or allowed. Your words ask for them (`web.ask`,
`tools.sum_in`, `tools.files_ask`), never the model, a page or a file. In the chat, not in live talk yet.

- **Web search** (`web.py`): "look up...", "search the web for...", "google...", "look it up", or `/web`. The model turns
  what you said into search words, the chat shows them, and the answer comes from what was found, with links. Without a
  setup it's Wikipedia: the article of that name, or the first two its search finds, cut to the paragraphs that fit the
  question. With the address of a [SearXNG](https://docs.searxng.org) (its `settings.yml` needs `json` under `search: formats`)
  it's the whole web: the first four sites, three of them opened. Pages are only fetched from public addresses, never from your own
  network. What a page says is handed over as something to read, in a call without any tools, so it can't make Buddy do things;
  it can still be wrong, and a small model can misread it.
- **Calculator:** sums in numbers ("17 times 23", "15% of 80", "square root of 2") are worked out exactly. Word problems go
  to the model as before.
- **Files** (`tools.py`): lists and reads text files (notes, code, CSV; no PDF or Word) in the folders you pick, and in the ones
  inside them. Not there at all: hidden files, links that lead out of the folder, and names that look like passwords or keys.
  A long file is cut to the parts your question is about. It writes and deletes nothing. Only at the laptop.

From Discord you can use the first two if they're on "allowed"; friends only the calculator.

## Stories: things it tells you unasked

With **Stories** on in the settings window (the default), the brain writes these in the current
mode and puts them on the buddy and in the chat (`/api/tell`); with **Speak answers**
on it says them too, unless the buddy is muted or in its quiet hours.

- **A dream.** At night, once the buddy has gone to sleep (napping, or you've been gone
  half an hour, after 21:00), it writes tonight's dream out of the day: the focus time,
  the head pats, and the last few things you asked it. In the morning (5 to 14 h), ten
  seconds after it first sees you, it tells it. If the laptop was off at night, it
  writes one then from yesterday's figures. Only the dream is saved, in `dream.json`
  (gitignored); what you asked stays in memory, today's and yesterday's, at most 12.
- **While you were away.** Back after 20 minutes or more (`away_story_min`), it tells
  you what it "did", built on what its senses caught in that time, from the buddy's
  two-hour history: noises (a minute 6 dB over the usual), the light changing, things
  moving, with their times. Levels and counts only, never the camera's picture. At
  most once an hour, and not the morning's first sighting, which gets the dream.

Examples from E2B: Sprocket, back after 40 minutes with a noise at 14:36: "bang loud. i
saw it. then i fixed wire." Noir's dream: "the sun turned into a rubber duck.
then the photosynthesis turned into a parade of tiny, sweating beetles."

## Bedtime stories

"Tell me a bedtime story about a cat, a rocket and cheese", "story time", "make up a
story about...": with **Speak answers** on, it writes a one-minute script and reads it
out in voices. The narrator speaks in the current voice and the characters in another
(Caramel's other voice, or a Kokoro voice of their own), each line with its feeling, in
the eyes too. The next line is made while one plays, so there's no wait between them
(0.0 to 0.1 s, measured). A new question stops it after the line it's on. The screen shows
the first line, the chat the start of the story. With answers not spoken, it answers in
text as usual.

E2B writes `NAME [feeling]: line` scripts reliably when shown an outline with `...` in
place of the words. Described in prose, it gave the telling to the characters; with a
named character in the outline, it used that name for whoever spoke.

## The debate show

"Debate pineapple on pizza", "sprocket vs the detective: is a hot dog a sandwich", "have
winston and zen debate whether mornings are better": two modes argue it out loud, three
turns each. Each mode writes its own turn as the one before plays, in its own voice
(when two modes share a Caramel voice, the second gets the other one), and the buddy
shows that mode's eyes and colour while it speaks. Name two modes, one (it debates the
current mode), or none (the current mode against a random one with another voice); no
topic gets a random one. Afterwards it asks who won: name the winner within five
minutes, and the winner gloats, the loser sulks, and the buddy throws confetti. Needs
**Speak answers**; otherwise it answers in text as usual.

## Languages

English only. German and Romanian were built (Piper, then XTTS-v2 on the graphics
card) and removed on 2026-12-20: neither language's voice was good enough. The
buddy's screen still spells out what its ASCII font can't show (ä → ae, é → e).

## Live talk

A real-time conversation at the laptop (`live_talk.py`, its page `live.html`): it
writes down what you say as you say it (Parakeet on the processor, or Whisper base.en on the card), guesses how your
sentence ends and whether you're done (Gemma 4 E4B), writes the answer to its best
guess and has Lewis voice the first words, all before you stop. When the guess was
right, the answer plays about half a second after your last word (0.35-0.7 s; 0.7-0.8 s on
average over all test questions, offline, 13 of 14 guesses right; [`../docs/LIVE-TALK.md`](../docs/LIVE-TALK.md)
has every measurement). That was with **Kokoro on the graphics card** (`kokoro_setup.sh --gpu`, in WSL). Set up's Kokoro runs on
the processor, where the first sound takes 0.47-0.69 s by itself instead of ~0.2 s, so expect more: 1.09-1.65 s,
1.4 s on average, over six questions with exactly what Set up installs (its llama.cpp, Gemma 4 E2B, its Kokoro). It finishes your
sentence out loud when it's sure, you can talk over it, and its page shows the words,
its guesses, the answer it has ready and where each turn's wait went. It remembers
between runs while Memory is on (`live_memory.json`; Forget on the page deletes it).

**Before it starts**, the launcher (the dashboard's Live link, `/live`) and the
settings window's Live talk card show the same picks, saved as you click: **Who**
(the same as the chat, or any personality, yours too), **Model** (E4B, or E2B, the fastest),
**Voice** (Kokoro, or Caramel, which brings E2B since there's no room for it beside
E4B) and **Mic**. The brain turns them into `live_talk.py`'s `--who --llm --voice`
(`live_args`). The page's own switches still change voice and character while it runs.

It does things on the buddy too, with the brain's tools minus the camera and modes:
timers ("set a timer for 25 minutes for the laundry"), focus sessions, the daily goal,
quiet, tricks, today's summary. What to do is decided on the guess, as the buddy's
own console commands ("timer 10 laundry", 0.1-0.2 s, only for words that could ask for
one), the answer is written as if it's done, and the commands run on the buddy only
when your final words are the guess's (or you let it finish your sentence); the page
shows each as a chip. Asked about the time, the weather or your day, it reads them from
the buddy first. When its page opens it says hello (the time of day, the weather if
it's worth it), unless you're already talking; muted, it only shows it.

Math: it writes formulas in LaTeX between `$` signs; the page typesets them (KaTeX,
kept in `brain/katex/`, so it works offline) and the voice reads them as words
(`mathspeak.py`: "$\frac{dy}{dx} + 2xy = x^3$" is "d y by d x plus 2 x y equals x
cubed"). Ask it to draw or plot something ("draw a house with the sun above it", "plot
sine of x") and its whiteboard slides out at the bottom left: drawings arrive shape by
shape (SVG from E4B, 5-14 s; simple objects work, animals don't), graphs are plotted
by the page from the formula it writes (about a second). The tab at the bottom left
slides the board in and out; drag its top right corner to size it, or its expand
button for big (the size is kept).

Stop (the button at the bottom, or Esc) ends what it's busy with: the answer and its
voice, and a drawing; the answer card and the board show how far along they are.

Typing is as good as talking, and faster: start typing anywhere on its page and a chat
bar slides in at the bottom with what you typed; Enter sends it as your turn. Your words
show where spoken ones do, and it's answered like a sentence you've just finished
saying: it stops an answer in progress (like talking over it), does what you asked on
the buddy, draws, remembers. It predicts ahead while you type as it does while you talk:
half a second after your last key it guesses how you'll finish (shown faintly after
your text in the bar; Tab takes it), plans and writes that answer, and the "answer
ready" line appears. Send that sentence and the answer plays at once; send anything
else and it's answered afresh. Nothing runs on the buddy on a guess, and it never
finishes a typed sentence out loud. While you type the mic is muted (until 3 s after your
last key), so the keyboard's clicks don't count as talking. The bar stays open for the
next line; Esc hides it (a second Esc is Stop), and so does clicking away from it empty.
Keys with Ctrl, Alt or the Windows key stay shortcuts.

The voice switch on its page: Lewis (Kokoro) goes with Gemma 4 E4B, Caramel (the
female voice) with E2B, because Caramel's 3.9 GB don't fit beside E4B. Switching restarts
its llama-server with the other model, ~20 s in which it doesn't answer; the voice left
behind is stopped. Caramel and E2B fill 5.8 of the card's 6 GB; E2B writes ~115
tokens a second there.

Who it is, in the menu beside the voice switch: any of the brain's personalities, your own
too; or say "switch to Noir" and it hands over. Unhinged is the brain's foul-mouthed mode on
the uncensored E2B (with either voice: on Kokoro it's Heart, and the voice button says
so), with its own quick acknowledgements ("hell yeah.") in place of "Certainly.".
Switching to or from it restarts llama-server like a voice switch does. Started while
**Who** is "Same as the chat", it starts as whoever the chat is (`--who unhinged`).

Start it from the tray (Live talk), the settings window (Live talk card, with its mic)
or the dashboard's Live page, whose link opens `http://127.0.0.1:47814/live` on the
laptop: a launcher that starts it on a click (never on a bare visit: it opens a
microphone) and goes to its page once it's up (~20 s). It runs as its own process with
its own llama-server (LM Studio's or Bionic's bundled one, or yours: **llama.cpp folder**) and its own Kokoro,
and takes the whole graphics card (5.2 of 6 GB): the brain unloads its model and
voices first and loads nothing while it runs; the buddy's own questions get "talk to
me there". Its voice moves the buddy's face, in Winston's look. It stops on its End
button, from the tray or settings, 45 s after its page closes, or after 10 minutes if
its page never opened. Its log: `live_talk.log`, `live_llama.log`.

By hand, for testing: `.venv\Scripts\python live_talk.py --mic none` (no mic) or
`--wav q.wav` (offline: q.wav is fed in as if spoken, the reply is written to
q.reply.wav, nothing plays).

## Game mode

Every 5 s it looks for a game: Steam's `RunningAppID` in the registry (with the
game's name), a process from `games` in front, or anything in front and full screen
that Windows also counts as busy (`SHQueryUserNotificationState`) and that isn't in
`NOT_GAMES` (browsers, video players, Explorer, editors). Seen twice in a row, it
sends `game on`: the buddy naps, and the brain unloads its model, the voice and
Whisper and loads nothing until the game's process has ended (or Steam's flag drops),
then sends `game off`. Questions meanwhile get a fixed "ask me after" with no model.
`game off` from the dashboard mid-game is respected until that game closes; `game on`
by hand frees the card the same way. The settings window's Game mode switches it off.

## Model, voice, style, and the presets

Three choices in the settings window, mixed as you like:

- **Model**: Gemma 4 E4B, smarter, but it doesn't fit the 6 GB card whole, so part runs
  on the CPU (~18 tokens/s). Or Gemma 4 E2B, a little less clever, all on the card
  (~70 tokens/s): it decides in 0.1–0.9 s and writes an answer in ~0.4 s, against
  1.3–2 s. Both see photos and called the right tools in the same ten test questions.
- **Voice**: Caramel (graphics card, the most natural), a Kokoro voice
  (CPU, quicker to start, with a machine finish that depends on the mode), or a Windows
  voice made robotic (instant, dated). Caramel and E2B fit on the card together (5.7 GB) with no
  slowdown for either.
- **Listening**, Accurate or Instant (`careful` / `quick` in `config.json`; it was "answer
  style" and set the length too, until 2026-12-21):

  | | Accurate | Instant |
  |---|---|---|
  | what you said | once more, on the whole recording (Whisper small: ~2.5 s after you stop) | the live words, already written as you talked |
  | tools | Gemma decides for every question | only when the words sound like a command (timer, focus, quiet, look...) |
  | commands | Gemma says what it did, in character | confirmed at once: "timer set: 20 minutes" |

- **Answers → Length**: *Long when asked* (the default) answers in a sentence or two,
  but in full (up to ~250 words) when the message asks for more: a number of
  sentences, items or examples, a list, "explain", "describe", "why", "how does",
  "write a poem/email/story..." (`LONG_ASK`). Asked for
  10 sentences, E2B now writes 10 (before: 1-2, told "one or two sentences"). *One line* (one sentence, up to 15 words) and *Short* (up to 30 words)
  never do; *Always full* lets the model judge every message. A long answer
  is spoken whole, piece after piece as one stream (each piece asked for as the one
  before has arrived, so there's no gap), and a new question cuts it off at once. The
  buddy's screen gets its first sentence, the chat its first ~390 bytes, the history
  its first 300 letters.

Three everyday one-click combinations of model, voice and style: **Smart** (E4B +
Caramel female + Accurate), **Balanced** (E2B + Caramel female + Accurate), and
**Fast** (E2B + Kokoro Lewis + Instant + One line; picking another preset after it goes back
to Long when asked). A new install is Balanced
with a Windows voice, since Caramel and Kokoro have to be installed first. While Caramel isn't there, Smart and Balanced
speak with Kokoro, and say so. Those voices are the presets' own; Unhinged and Genius bring their
mode's. A mode switch afterwards brings that mode's voice on the same engine. The window shows "your
own mix" when the settings match none of them.

**Unhinged** (uncensored E2B + Kokoro Heart + Accurate, and the Unhinged mode) is Balanced
with Gemma 4 E2B's refusals taken out (Q4_K_M: 4 refusals in 100 against 98, close to the original otherwise), so it
actually swears; plain Gemma mostly won't. Same size as E2B: it loads through Bionic and
sits beside a voice the same way (Caramel too, if you pick it). As clever as E2B, which isn't very (it made 15% of 240
into 360).

**Genius** (a big model of yours + Kokoro + the Genius style, and the Mad genius mode)
is for fun, and greyed out until you pick a file under **Genius model file** in the settings. It was built and measured with
Qwen4 35B-A3B at 2 bits (AD-IQ2_XS). That's a mixture of experts: 35B weights but only ~3B
used per token, so it runs at ~30 tokens/s mostly from RAM. Two shards: the 12.7 GB model
and Qwen4's 11.5 GB n-gram table, which is only looked up and stays on disk. It isn't
Bionic's: the brain runs it on that same llama-server itself (`Genius`, port 18092,
`genius.log`), with the experts in RAM and llama.cpp's MoE cache keeping the busiest ones
on the card (~5 GB of it; the numbers are in `Genius`' docstring). Kokoro speaks from the
CPU beside it (the card is full), which is fine: it speaks once the answer is written. It thinks briefly before each answer: ~10-20 s an answer, plus ~12 s to load. Past
45 s the buddy gets "genius at work..." and the answer arrives afterwards, as something
said unasked. The Genius model listens like Accurate, but without the tools step for every question and
without guessing ahead while you talk. While it works, the chat's "thinking..." shows
how far along it is (loading, thinking, writing, with tokens and seconds). It stops
after the keep-loaded time like the others. It replaced Muse
Glimmer 30B (dense, ~4.7 tokens/s, a minute an answer) on 2026-12-21.

**Hard questions borrow the Genius.** With any other model, a hard question goes to the
Genius by itself: maths ("17 * 23 + 144 / 12", "solve..."), code and debugging, "why
does...", "how does ... work", "explain why", differences and pros and cons, word problems
(two numbers and "how much/many/long/far"), anything 30 words or longer, and whatever you
ask it to "think hard" about or "ask the genius". Small talk isn't ("why are you so
mean", "why is it so cold"). The everyday model and Caramel make room (the card can't
hold them beside it), the Genius starts (~10 s), thinks and answers in the current mode's
character, right first and then why, in up to ~80 words unless you ask for detail; Kokoro
says it from the CPU in the mode's own Kokoro voice. Measured: 37 s from cold, 14 s once
loaded. Follow-ups within 3 minutes ("why?", "so what about the sun?", "and...") stay
with it; the next everyday question sends it away and brings the usual model and voice
back. **Hard questions to the Genius** under Answers in the settings window: Hard ones
(the default), When I ask, or Never (`escalate`: `auto`, `asked`, `off`).

Both styles tell the model to answer at once, never offer ("i can show you...") and
take "yes" or "do it" as doing what it offered; a bare "go on" or "tell me more" is
rewritten into a request for something new. E2B still tends to rephrase on "go on":
Smart follows a conversation better.

From the end of your speech to the first sound, the test clips through a fake mic:

| | a question | a timer |
|---|---|---|
| Smart | 7.2–11.2 s | 8.0–9.7 s |
| Balanced | 4.4–5.2 s | 5.4 s |
| Fast | 3.2–3.8 s | 2.5–3.1 s |

## Hearing you with the laptop's mic

The buddy's mic (a tiny PDM mic, from arm's length) often mishears. **Microphone**
in the settings window picks a laptop input instead: ASUS's "AI Noise-cancelling Input" or
the mic array, or a headset. You still talk by holding the touch pad (or Talk in the
chat): the buddy says "listen" over the **live line** (a TCP connection to its port
8081 that the brain keeps open) the moment it starts listening, the brain opens the mic
then and closes it at "stop". The mic is open only for that stretch. While it hears
you, the brain says "voice" back, so the buddy's own "you've paused" rule (Talk button)
still works.

A Bluetooth headset's mic switches it into hands-free mode while it's open: phone-call
sound, and its "Headphones" output pauses until the mic closes.

## Predict-ahead: answering before you've finished

Spoken questions don't wait for you to let go:

1. While you talk, the brain fetches what the buddy has recorded so far every ~0.2 s,
   and Whisper base.en (~0.8 s a pass) writes it down: the words show on the buddy's
   screen and in the chat as you say them.
2. When you pause (~0.35 s) or let go, it guesses you're done and starts on those
   words: it plans the tools (without doing anything yet) and, for a plain question,
   writes the whole answer.
3. Meanwhile Whisper small writes down the whole recording properly. If it heard the
   same words (and the very same numbers), the early answer counts; if not, it
   answers the normal way, so a wrong guess costs nothing but GPU time.
4. The answer is spoken streamed: the voice starts ~0.5–1 s after the answer, while
   Caramel is still working on the rest of the line.

`brain.log` says how it went: "guessed early: ...", "answer on screen N s after you
stopped talking", "voice started N s after you stopped talking".

## How it decides

Every question is two calls. First a plain one, with no character: does the message ask
for one of the tools? Then the in-character answer, told what was actually done. In one
call, in character, Gemma acted requests out instead ("\*teleports\* ...popped back!")
and got 2–5 of 7 test requests right; split, 7 of 7. The tool's result (from the buddy)
goes into the answer, so it only says what really happened.

## Measured (RTX 3060 Laptop 6 GB, Ryzen 9 5900HX, 16 GB)

The same 7 requests (5 actions, 2 plain questions):

| setup | right | answer |
|---|---|---|
| Gemma 4 E4B, GPU auto | 7/7 | 2.0–3.5 s |
| Gemma 4 E4B, beside Caramel on the GPU | 7/7 | 2.0–6.4 s; Caramel still about real time |
| Gemma 4 E4B, CPU only | 7/7 | 4.0–7.8 s |
| Qwen3.5 2B, CPU only | 6/7 | 2.8–4.8 s, but muddled answers ("55 minutes" for 20, emoji); dropped |

Hearing: Bionic takes only text and pictures, so Gemma can't listen through it, though
Gemma 4 could. Whisper "small" (faster-whisper, int8, 8 CPU threads) loads in ~3 s and
writes down a 3 s question in ~2 s, word for word on Windows' own test voice. Simulated with the same clips fed in as if spoken live (a fake buddy, the real model):
the live words were complete as the speech ended; the guess started ~1 s after it and
agreed with Whisper small both times; the answer was ready 4.0–4.3 s after the speech
ended, about 1–1.5 s sooner than without. Streamed voice with Gemma loaded: first
sound 0.7–1.0 s after it starts (10 steps; 0.5 s with 7), generating 1.4x (2.4x) faster
than it speaks. "What's this?": about 8 s with the model loaded (2.5 s to hold it up, ~1.5 s for the
photo, ~3 s for Gemma); it called a remote control a remote control. Loading Gemma:
10–18 s (23 s beside Caramel). A batch of lines: ~10 s. Gemma 4 "thinks"
before answering by default, which took 30+ s for a batch; the brain asks it not to
(`reasoning_effort: none`).

## Tests

`.venv\Scripts\python -m unittest discover -s ../tests` from this folder: Set up's downloads, the settings, Memory off,
the docs' links and `start.cmd`, in a few seconds. They run on a copy in a temporary folder with a home of its own and don't go
online, so your settings, chats and a running Buddy are left alone.

## Logs

`brain.log` has what it did: loads, unloads, batches, questions, actions (200 KB, one
old copy). `voice.log` and `kokoro.log` are the voices' (they start afresh past 1 MB, and have the first words of each
line spoken), `live_talk.log` is live talk's last run, word for word, `engine.log` the chat model's. Speaking leaves
no files: each clip is deleted in WSL as soon as it's read and played from memory.
