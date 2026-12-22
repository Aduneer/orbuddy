# Buddy

![Buddy's personalities: nine glass orbs with eyes, each its own colour](docs/img/orbs.jpg)

A local AI companion for a Windows laptop: it chats, talks, draws, remembers, uses your apps
when you ask, and lives on your screen as a small glass orb. If you like soldering, it also
gets a body: a pair of eyes on your desk, built around an ESP32.

The models run on your own machine. No account, no subscription.

![A chat: a question about cats, and a picture of a fox it was asked to draw](docs/img/chat.jpg)

## What it does

- **Chat** with any model in LM Studio, or any OpenAI-compatible server (Ollama, llama.cpp,
  vLLM). Threads, pictures, files, formulas, graphs you can ask for in words.
- **Live talk:** a real-time conversation. It guesses how your sentence ends while you're
  still speaking, so the answer can start soon after your last word: 0.7-0.8 s on average on the laptop it was built
  on, with the voice on the graphics card. The voice Set up installs runs on the processor and is slower:
  expect 1.1 to 1.7 s. You can talk over it.
- **A pet on your screen** that talks along, follows the mouse, takes naps and has moods.
- **Personalities:** a butler, a drill sergeant, a noir detective and more, each with its own
  voice, or write your own.
- **Pictures** with Z-Image Turbo: "draw me a fox in the snow".
- **Hands on the laptop:** music, volume, opening apps, typing into Notepad, pressing buttons
  in the apps you allow. Buttons it recognises as sending, deleting or buying wait for your yes.
- **Your screen and clipboard,** only when you ask: "what does this error mean?"
- **Looks things up** when you ask: "look up how tall the Eiffel Tower is". Wikipedia out of the box, the whole
  web with the address of your own [SearXNG](https://docs.searxng.org). The chat links what it read.
- **A calculator and your files:** exact sums, and "summarise biology.md" from folders you pick. Each tool can be
  off, ask first, or allowed.
- **Memory** as plain Markdown notes you can read, edit or delete.
- **Discord:** message it from your phone, talk to it in a voice channel, let friends use it
  with limits, or have it message you first now and then.
- **Stays out of the way:** it frees the graphics card when a game starts (not during Live talk or a Discord call), and loads nothing
  until you need it.

| | |
|---|---|
| ![The orb on the desktop, with its small chat](docs/img/pet.jpg) | ![A graph of two functions, asked for in the chat](docs/img/graph.jpg) |
| ![The personalities to choose from](docs/img/people.jpg) | ![Pictures it made](docs/img/images.jpg) |

The app's own pages, with example chats answered by Gemma 4 E2B; the pictures are Z-Image Turbo's.

Everything is described in [`brain/README.md`](brain/README.md).

## The desk buddy (optional)

A Seeed XIAO ESP32-S3 Sense with a tiny screen, a camera, a mic, a light and a buzzer in a small
case of your choice. It has a study timer, notices when you sit down, reacts to claps and head pats, and
its face talks along with the voice. It works alone too, without the laptop.

- [`docs/BUDDY.md`](docs/BUDDY.md): what it does, the controls, building and flashing the firmware
- [`docs/ASSEMBLY.md`](docs/ASSEMBLY.md): the parts, the pins and how it all goes into a case
- [`docs/SOLDERING.md`](docs/SOLDERING.md): the soldering guide, step by step

## What you need

**To chat**, with a voice, the pet, memory and its hands in Notepad:

| | |
|---|---|
| Windows 11, 64-bit | the app is Windows only |
| 8 GB of RAM | the least the smaller model should manage with; tried only with 16. Without a graphics card it answers, only slower |
| Disk space | 9 GB free for Set up with the smaller model and an NVIDIA card, 11 with the bigger one; some of that comes back once it's done |
| Python | nothing to do: `Start Buddy` gets Buddy its own if there's none (tested with 3.15; 3.12 and newer should work) |
| Microsoft's Visual C++ runtime | most PCs have it. If yours doesn't, `Start Buddy` says so and where to get it |
| A chat model | **Set up** downloads one: Gemma 4 E2B or E4B, whichever suits your PC. [LM Studio](https://lmstudio.ai), Bionic (its newer app), Ollama or your own llama.cpp work instead |

**For everything**, add:

| | |
|---|---|
| An NVIDIA card, 6 GB or more | for live talk, pictures and the Caramel voice |
| 16 GB of RAM | for live talk and pictures |
| More disk space | 0.6 GB for speech recognition; if you want them, 6.5 GB for Caramel, 7 GB for pictures |

It was built on one laptop (RTX 3060 6 GB, 16 GB of RAM) and hasn't been tried on many others
yet: other cards, or none, should work for the chat but are untested. If something doesn't work on yours, please open an issue.

## Start

1. Download **[Buddy-Windows.zip](../../releases/latest/download/Buddy-Windows.zip)**. Right-click it, **Extract All**.
   Inside is a folder called `Buddy`: put it where it can stay, your user folder for example.
2. Double-click **Start Buddy** in that folder ([Windows may warn you](#windows-warns-about-it)). The first run sets up its own
   Python environment, which takes a few minutes. A black window opens briefly, then one with Buddy and a progress bar.
   After that an icon with two eyes appears in the tray. If something goes wrong the window says what, and has a button to try again.
3. Buddy's window opens. Wake it up, and it says hello. It looks at your graphics card and memory, suggests a model, and one button
   downloads it with a natural voice (5.4 GB with the smaller model on an NVIDIA card). Stop whenever you like: it carries on
   later, under **Set up**. While it loads, Buddy can show you around; **Help** has the tour again. **Set up** can also put an
   icon on your desktop.
4. Say hello. No icon? Look behind the **^** next to the clock, or click the glass orb at the bottom right of the screen.

Got **LM Studio** or Bionic with a model already? Buddy finds it. It uses LM Studio while that's open. Closed, Buddy runs the
model itself, if it finds llama.cpp: LM Studio usually brings a build of it for NVIDIA cards, or Set up gets one.
Otherwise keep LM Studio open.

It can already chat. The rest is optional, and what's missing is greyed out or says what it needs.
The first time you talk to it instead of typing, it downloads its speech recognition (up to 0.6 GB), so that
once takes a few minutes and needs the internet.

### Windows warns about it

It probably will: Windows trusts downloads that are signed, a signature costs money every year, and Buddy is free.
You may get a small window that asks whether to **Run** it, or this blue one: **More info**, then **Run anyway**.

<img src="docs/img/warning.svg" width="640" alt="A drawing of Windows' blue warning. First click More info, then Run anyway">

You don't have to take my word for it. `Start Buddy.cmd` and the `brain/start.cmd` it calls are plain text: right-click,
**Edit**, and read what they do. They put Buddy's Python packages into its own folder, need no administrator rights and
change nothing in Windows itself. The engine, the models and the voice files that Set up downloads are checked against fixed fingerprints (SHA-256) first.

To check the ZIP itself, open PowerShell where you saved it and compare this with the SHA-256 on the
[release's page](../../releases/latest):

```powershell
Get-FileHash Buddy-Windows.zip
```

The ZIP is this repository without the desk buddy's firmware, its building guides and the tests ([how it's made](tests/make_zip.py)).

Stuck? [`docs/HELP.md`](docs/HELP.md) has the likeliest problems, how to update without losing anything,
and how to remove Buddy again.

## Try what you saw in the launch video

The video's dialogue is scripted. Buddy makes up its own words, so yours will say something else, and
small models get things wrong now and then. What it does in there, it does here:

- **It finishes your sentences** (NVIDIA card): press **Live talk**, then Start, and say half a sentence, like "How many legs does a…",
  and pause. When it's sure how it goes on, it says the rest. The chat has a quiet version for every PC: keep typing
  while the model is loaded, and Tab takes the grey words.
- **A real conversation** (NVIDIA card): the same window. Ask, interrupt, change the subject. Headphones help: then it can't hear itself.
- **It writes into Notepad:** in the chat or in live talk, "write a haiku about rain in Notepad", then
  "now add a line about snow there". Keep your hands off the keyboard while it does; Esc stops it.
- **The body** is the optional [desk buddy](#the-desk-buddy-optional), an ESP32 you solder yourself. Nothing else needs it.

## More voices, models and pictures

Set up's voice is Kokoro, on the processor. **Two more** run in WSL, Linux inside Windows, and want an NVIDIA card:
Kokoro on the graphics card, which starts speaking sooner, and Caramel-2, which sounds the most natural.

1. In PowerShell as administrator: `wsl --install`, then restart. It opens an Ubuntu window and asks for a
   user name and password for it. ([More on WSL](https://learn.microsoft.com/windows/wsl/install))
2. In that window, install [uv](https://docs.astral.sh/uv/getting-started/installation/), which brings the Python the voices need:
   `curl -LsSf https://astral.sh/uv/install.sh | sh`
3. Close it, open Ubuntu again, and go to Buddy's `voice` folder. `C:\` is `/mnt/c/` there:

```
cd /mnt/c/Buddy/voice
bash kokoro_setup.sh --gpu     # Kokoro on the graphics card (~2.5 GB)
bash setup.sh                  # Caramel-2: slower and more expressive (~6.5 GB, NVIDIA only, needs git)
```

Then pick one under Voice in the settings. While Set up's Kokoro is there, it's the one that speaks: delete
`.buddy\kokoro` in your user folder to use the one in WSL. Details in [`voice/README.md`](voice/README.md).

**Live talk** needs an NVIDIA card, Gemma 4 E4B or E2B (as Q4_K_M) and Kokoro: Set up brings all of it, and so does
LM Studio with the voice from Set up.

**Your own llama.cpp and models** go in the settings under Answers: **llama.cpp folder** (for live talk a CUDA 12 build, with the files
of its `cudart` zip in it) and **Models folder**. Switch on **Run the chat model itself** and the chat uses them too. The
Genius takes any big `.gguf` under **Genius model file**.

**Pictures** need about 7 GB in `.buddy\draw` in your user folder:

| Put this | here |
|---|---|
| a CUDA 12 build of [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp/releases) (`sd-…-bin-win-cuda12-x64.zip`; without LM Studio also its `cudart-sd-bin-win-cu12-x64.zip`), both unpacked so that `sd-server.exe` is right in | `sd\` |
| [`z_image_turbo-Q4_K.gguf`](https://huggingface.co/leejet/Z-Image-Turbo-GGUF/tree/main) | `models\` |
| [Qwen3-4B, Q4_K_M](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/tree/main), renamed to `qwen3-4b-Q4_K_M.gguf` | `models\` |
| the VAE of [FLUX.1-schnell](https://huggingface.co/black-forest-labs/FLUX.1-schnell/tree/main), `ae.safetensors` | `models\` |

**Discord:** the settings have a Discord page that walks you through making your own bot, in
about three minutes.

Models are recommendations and none are included. Two presets, Unhinged and Genius, expect models
you'd have to find yourself, and stay greyed out without them.

## Privacy

- The models run on your computer, and what you say, type and show it stays there. What goes out:
  - **Downloads:** Python packages, voices, speech recognition and models, when you set them up.
  - **Web search,** only when you ask for one: the search words go to Wikipedia, or to your SearXNG and then the first
    pages it finds are opened. After "look it up" the model makes those words from the last things you two said, so they
    can hold a detail from there; the chat shows them. Switch it off or to "ask first" under **Tools**.
  - **Discord,** if you use it: your messages there, its answers and pictures, both sides of a voice call, and
    what it writes to you first. In a direct message to you, an answer can hold what it remembers about you.
  - **Another model server,** if you point it at one on another computer: your questions with everything
    that goes along, such as attachments, what it remembers, and your screen or clipboard when you ask about them.
    What you're still typing isn't sent.
  - **The ESP32** asks a time server for the time, and open-meteo.com for the weather if you give it a location.
- The app's page is only reachable from your own computer.
- With Memory on it keeps a diary and your chats as files (`Documents/Buddy`, `brain/chats`). With it
  off it writes no new ones, but the logs (`brain/*.log`) still hold parts of what was said, and pictures you ask
  for are still saved. Don't post a log in an issue without reading it first.
  [Where everything is](docs/HELP.md#where-buddy-keeps-things) lists all of it.
- The ESP32's page is open to everyone on your WiFi: they can chat with it, set timers and read the
  chat on it, which includes what you say to the desk buddy itself. What you ask in the app only
  shows on its little screen. The camera, photos, recordings, starting to listen, and anything on
  the laptop need its password. Please don't expose it to the internet.
- The yes before risky buttons goes by a list of English words. It can miss one, above all in apps in
  another language, so allow only apps where a wrong press wouldn't hurt.
- A personality you write yourself is part of what it's told on Discord too, also when friends ask.
  Leave private things out of it.
- The image model has no filter of its own. Pictures asked for on Discord are checked before and
  after they're made; at your own desk they aren't.

## Credits

| | licence |
|---|---|
| [Gemma 4](https://huggingface.co/google/gemma-4-E2B-it) by Google | Apache 2.0 |
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M), [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) | Apache 2.0, MIT |
| [Caramel-2](https://github.com/naklecha/caramel-2) by [Cloudy](https://cloudy.so), distilled from [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) by OpenBMB | Apache 2.0 |
| [Z-Image Turbo](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo), [Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507), the VAE of [FLUX.1-schnell](https://huggingface.co/black-forest-labs/FLUX.1-schnell) | Apache 2.0 |
| [Whisper](https://github.com/openai/whisper) by OpenAI, in [Systran's versions](https://huggingface.co/Systran) | MIT |
| [llama.cpp](https://github.com/ggml-org/llama.cpp), [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp), [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | MIT |
| [onnxruntime](https://github.com/microsoft/onnxruntime), [CTranslate2](https://github.com/OpenNMT/CTranslate2) | MIT |
| [eSpeak NG](https://github.com/espeak-ng/espeak-ng), which tells Kokoro how words sound (kokoro-onnx brings it) | GPL 3 |
| [uv](https://github.com/astral-sh/uv), which fetches Python | Apache 2.0 or MIT |
| [discord.py](https://github.com/Rapptz/discord.py), [davey](https://github.com/Snazzah/davey) | MIT |
| [pystray](https://github.com/moses-palmer/pystray) | LGPL 3 |
| [KaTeX](https://github.com/KaTeX/KaTeX), included in `brain/katex` | MIT |
| KaTeX's fonts, included in `brain/katex/fonts` | SIL OFL 1.1 |
| Adafruit [GFX](https://github.com/adafruit/Adafruit-GFX-Library) and [SSD1306](https://github.com/adafruit/Adafruit_SSD1306), [ArduinoJson](https://github.com/bblanchon/ArduinoJson) | BSD, MIT |
| Weather data by [Open-Meteo](https://open-meteo.com) (its free service is for non-commercial use) | CC BY 4.0 |

KaTeX, and the lines Buddy speaks in the welcome (`brain/meet`, recorded with Caramel-2), are included here; everything else is downloaded from its makers when you set it up.

Built with a lot of help from Claude.

## Licence

[MIT](LICENSE). KaTeX and its fonts keep their own, in [`brain/katex`](brain/katex).
