# The desk buddy (the ESP32 build)

A pair of eyes on the 128×32 OLED that keeps you company at the desk: a study timer
with breaks and a breathing guide, a clock, study stats that survive power cuts, and a
few senses. The camera tells it whether you're there and where you moved, the mic hears
claps and music, and WiFi lets Claude Code tell it when Claude needs you. A small LLM
on the laptop can give it words and answer you ([`brain/`](../brain/README.md)). A Seeed
XIAO ESP32-S3 Sense in a small figure, meant to stay plugged in.

| Folder | |
|---|---|
| [`buddy/`](../buddy/) | the firmware (an Arduino sketch: code only, see "Layout") |
| [`brain/`](../brain/README.md) | the laptop side: a tray program that runs the LLM |
| [`voice/`](../voice/README.md) | its voices: Caramel-2 on the graphics card, Kokoro on the processor |
| [`dashboard/`](../dashboard/) | the dashboard page's source, a preview with fake data, and the script that puts it into the firmware |
| `docs/` | [`ASSEMBLY.md`](ASSEMBLY.md), the parts and the full pin table ([`wiring.svg`](wiring.svg)); [`SOLDERING.md`](SOLDERING.md), the step-by-step soldering guide ([`soldering.svg`](soldering.svg)) |

## Controls

One button, one knob. A **double press** pets it, from any state.

| State | Press | Hold (1 s) | Knob |
|---|---|---|---|
| Idle | start a focus session | stats pages | focus length, 10–60 min (card with a slider) |
| Focus | show time left | cancel (sad eyes) | show time left (never changes the timer) |
| Done (hopping) | start the break now | — | — |
| Break | breathing guide on/off | end the break | show time left |
| Break over ("again?") | next focus, same length | back to idle | focus length |
| Stats pages | next page | back to idle | flip pages |
| "stretch?" nudge | done it: resets the sitting clock | snooze 20 min | — |
| "!" from Claude | acknowledge | — | — |
| Dozing / asleep | wake up | wake up | wake up |

**Talking to it:** hold its touch pad for a moment and talk, let go when you're done.
Your words appear on its screen (and in the chat) as you say them; the laptop's brain
answers on the screen, in the chat, and out loud if "Speak answers" is on, and often
has the answer ready by the time you let go. A touch let go within 0.7 s is a pat;
held longer, it listens instead, and that hold doesn't count as a pat. Needs the
laptop; see "The laptop's brain" below. The buddy's own mic is small and far away:
the brain's settings window (**Microphone**) can use a laptop mic or headset instead, still
started and stopped with the touch pad. The tray's **Mode** picks who it is: Normal,
Sprocket the tiny alien mechanic, Winston the butler, a drill-sergeant Coach, a sports Commentator, Zen, a Noir detective, a
Mad genius or an Unhinged foul-mouthed gremlin, each with its own voice; say "switch to sprocket mode" to it to switch. The presets **Smart**,
**Balanced** (the default) and **Fast** pick how clever and quick it is; **Unhinged** is
Balanced with an uncensored E2B and the Unhinged mode, so it swears; **Genius** swaps in a
much bigger model of your own that thinks before it answers, 10-20 s an answer.

**Talking face:** while the laptop speaks, the buddy shows its face instead of the
answer's text (that's in the chat): its eyes open and bob with the voice, a small
mouth opens between them, and the LED pulses along. The eyes and colour follow the
mode: lilac Normal, orange happy Sprocket, blue Winston, red
determined Coach, gold wide-eyed Commentator, green eyes-closed Zen, lamplit heavy-lidded
Noir, magenta one-brow-up Mad genius, lime winking Unhinged. Each answer also picks a feeling, which sets Caramel's tone (happy, excited,
serious, shouting) and, for the strong ones, the eyes while it talks (see "Modes" in
`brain/README.md`). `sim talk [mode]` shows the face for 6 s without the laptop.

**Grudges:** sit at the desk for two hours (focus sessions don't count) without a pat,
a press or a question for it, and it sulks: it squints, looks away from you, stops
its remarks and tricks, and the brain answers huffily. Pat it three times to win it
back (the first two get a "hmph."). A new day clears it. `sim sulk` starts one.

**Game mode:** when a game starts on the laptop, the brain frees the graphics card
(model, voice and ears unloaded) and the buddy says "gaming? i'll nap" and sleeps.
Movement and the room light don't wake it while you play; a pat does, and it dozes off
again a minute later. Questions get "gaming! ask me after". When the game closes it
says "gg!". `game on|off` (console, or `/game` in the chat) does it by hand; it also
ends if the laptop has been gone ten minutes.

**Stories:** with the brain on, it tells you things unasked, on the screen and in the
chat (and out loud if answers are spoken, outside quiet hours). In the morning, when it
first sees you: the dream it had last night, made of yesterday. After you've been away
20 minutes or more: what it "did" meanwhile, built on what its senses really caught
(a noise at 14:21, the room getting darker), at most once an hour. Ask it for a bedtime
story and it reads one out in two voices; say "debate pineapple on pizza" and two
modes argue it out loud, then you pick the winner (see `brain/README.md`).

**Gestures** (the camera, at arm's length):

| Gesture | What it does |
|---|---|
| wave (left-right, 3–4 swings) | waves back ("hi!"); stops a ringing timer; answers "stretch?" like a press; during focus just a wink |
| cover its eyes, uncover within 2.5 s | peekaboo ("boo!"); also stops a ringing timer |
| cover its eyes for 3–10 s | shh: quiet for an hour (the timer still rings); again to undo |

Covering only counts when the light comes back, so the room light going off isn't a
"shh". In a dark room it can't see either gesture.

**Quick timer:** hold the button and turn the knob (idle, "again?" or the stats pages)
to pick 1–60 minutes, let go to start it. It runs beside everything else, counts down
small in the bottom-right corner, and rings with an orange blink; any touch or a pat
stops it. Set it to "off" the same way to cancel one. Wiggling the knob back and forth
fast makes it dizzy.

## What it does on its own

- **Idle:** blinks, glances around, and does small things every so often (a curious
  tilt, a side-eye, a wink, a hop when it's happy).
- **Scenes:** every 4–9 minutes while you're there it plays a little scene on its own:
  a teleport (gone in a burst of sparks, pops up elsewhere, and back), a
  fly it chases and sometimes catches, nodding off and jolting awake, sliding off
  screen and peeking back in from the other side, whistling a tune, a sneeze. Any
  touch ends one at once; `set scenes off` stops them. They're silent (a "vwoop" out
  of nowhere startles), unless `set scenesound on`; one you ask for has its sounds.
- **Noticing you:** the first time it sees you each day it says "morning!" (or "hi!"),
  then the weather and today's goal. Leaning in close makes it jump a little. A hand
  over the light sensor gets "huh?", and taking it away "boo!". Ignored for two hours
  while you're right there, it gets bored and plays scenes more often. Back after half
  an hour or more, it says how long you were gone.
- **Clock:** every minute or so it blinks and shows the time and date for a few
  seconds, and again with a hop on the hour.
- **Eyes follow you:** the camera spots movement and the eyes turn toward it, but only
  a little while you're focusing.
- **Presence:** no movement for 5 minutes means you've left. A movement has to be
  3+ grid cells, or two smaller ones within 20 seconds, to count as you; and anything
  the camera sees right after its own light changes (LED flashes, scenes, the screen
  switching) or the room light switches is ignored, since that is light, not you. `motion` lists the last
  movements and whether they counted. It dozes off, then turns
  the panel off (no burn-in). When you come back it wakes up, with a proper "hi!" if
  you were gone 10+ minutes, or "morning!" after a night.
- **Lights off:** it says "night!" and goes to sleep within seconds; lights on wakes it.
  A pat while it sleeps in the dark only gets a grumble ("mmh..."); a second pat wakes it.
- **Sitting too long:** after 50 minutes at the desk without a study session it
  suggests a stretch. Getting up for 3+ minutes resets that clock.
- **Late:** between midnight and 5 it yawns and asks "bedtime?" every half hour.
- **The day:** "lunch?" once between 12:30 and 14:00, "water?" after 90 minutes at the
  desk (a break counts as water), a chime on the hour from 9 to 21, and from 21:00
  "nice day!" with a summary card: when it first saw you, focus time, sessions, desk
  time and pets. During focus sessions of 25+ minutes it reminds you every 20 minutes
  to look at something far away for 20 seconds (the light turns cyan until it's over).
  Each reminder can be switched off (`set water off`, dashboard Settings).
- **Quiet hours:** no sounds from 23:00 to 7:00 (`set quiet 23 7`); the quick timer
  still rings.
- **Sounds:** a bang startles it; **two claps** make it hop and say "hi!" (and wake
  it up); steady music makes it happy, and it bobs to the beat with little notes.
- **Mood:** pets and finished sessions cheer it up; hours without a pet make it a bit
  lonely, and it will ask "pet me?" now and then.
- **Study cycle:** focus (narrowed eyes, a line filling along the bottom) → confetti
  and "done! 2/4" (fireworks when you hit the daily goal) → break with tips
  (stretch, water, look away) and an optional 4-4-4-4 box-breathing guide where the
  eyes grow and shrink → "again?". Breaks are 5 minutes; every 4th is 15.
- **Too hot:** if the chip passes `CHIP_HOT_C` (75 °C) inside the closed case, it says
  "too hot!" every 15 minutes, the light blinks red, and the dashboard shows a warning.
- **Brightness:** the screen and the light follow the room through the photoresistor,
  dim with only the monitor on and full under the ceiling light (`bright N` fixes it).

## The light

The RGB LED is dark unless it has something to say, apart from a faint idle glow:

| When | It shows |
|---|---|
| Idle, you're there | a faint slow glow: purple, pinker when happy, bluer when lonely, amber in the evening (`set glow off`) |
| Turning the knob | the focus length as a colour, short green to long red |
| Setting / ringing quick timer | amber pulse / fast orange blink |
| Focus | dim, from red at the start to green near the end; pulses in the last minute |
| Eye break | cyan pulse for the 20 seconds |
| Done | a quick rainbow |
| Break | soft green breathing; follows your breath during the breathing guide |
| Break over | blue pulse: your turn |
| "stretch?" | slow cyan pulse |
| Music (idle or break) | a new colour on every beat |
| Pet | a pink flash, over anything else |
| Greetings, startles, claps, scenes, reminders, the hourly chime | a short flash or blink in a matching colour ("boo!" gets a rainbow) |
| Whistling | follows the tune's pitch |
| Claude done / waiting | two green blinks / amber pulse until you answer |
| Too hot | a short red blink every 2 s |
| Asleep or lights off | off |

`led off` (or the dashboard's switch) keeps it off; `led test` runs the colour check.

## Dashboard

`http://buddy.local` (or its IP, which the Dashboard stats
page shows), in six pages of frosted glass, with the state and a dot showing the
light's colour on top:

- **Home:** a live mirror of the screen with a progress bar, the study timer, quick
  timer buttons, today (sessions, focus, desk time, pets), "Talk to it" (ask it
  something and the laptop's brain answers on its screen, or just show your words
  there), and the weather.
- **Chat:** the conversation with the laptop's brain, and what it can do for you
  (see "The laptop's brain"), with the switch for speaking its answers out loud. Type
  **/** in the box for a menu of commands (`/mode sprocket`, `/debate`, `/story`, `/draw a fox`,
  `/timer 20 laundry`, `/fx confetti`, `/game on`...): arrows or Tab pick one, and it
  shows what each one takes. Some become a sentence for the brain; the rest go
  straight to the buddy's console, instantly and without the model.
- **Stats:** streak, all-time totals, mood, the last 7 days (desk time behind focus
  time, green when the goal was met), today in a line, the daily goal, and a button
  that shows the day's summary on its screen.
- **Senses:** what it senses right now, graphs of the last two hours (room light,
  sound, chip temperature, movement, when you were there and focusing), the camera view, and the
  system (chip, WiFi, uptime, memory).
- **Settings:** volume and "Mute 1 h", quiet hours, a sound player, the light (on/off,
  test, idle glow, brightness auto or fixed), scenes (on/off, their sounds, play one
  now), the reminders (water, lunch, eye breaks, evening), the laptop brain (on/off,
  speaking, and what it's doing), the weather status, and the firmware upload.
- **Live:** live talk, the laptop brain's real-time conversation (see
  `brain/README.md`): whether it's running, how it works, and a link that starts it.
  The link goes to the brain's launcher on `127.0.0.1`, so it works on the laptop.

Warnings for heat, Claude waiting, the timer ringing and eye breaks show at the top.
Sessions under 5 minutes and the unfinished part of a skipped session don't count.

The API (LAN only, mostly without a login: anyone on your WiFi can pet it, chat with it
and read the chat. The camera view, the photo, the recording, and starting to listen or
look need the login in `secrets.h`. So does being taken for you: a question without it can
chat, plot and set timers, but not use the laptop, your memories or its picture maker. On
the page, the password you type under Senses, camera, counts for all of it, and "Forget it"
there makes the browser forget it. A command another website has your browser send is
refused, but that's a second lock, not the login: keep the buddy on a WiFi you trust):

```
GET  /api/state                 everything as JSON
GET  /api/history               the last 120 minutes, one sample a minute
GET  /api/chat                  the conversation with the laptop's brain (RAM only, last 12)
POST /api/ask?text=...          talk to it; the laptop's brain answers (&look=1: it looks first, login)
GET  /api/screen                the 512-byte OLED buffer
POST /api/focus?min=25          or ?sec=20 for a practice run (not recorded)
POST /api/stop   /api/skip   /api/pet
POST /api/goal?n=4
POST /api/event?type=waiting|done|clear|commit|msg&text=hi
POST /api/cmd?c=<console command>
POST /api/snap?wait=2500        take a "What's this?" photo after `wait` ms   (login)
GET  /api/snap                  that photo, a 640x480 JPEG (202 while taking)   (login)
POST /api/listen                record a spoken question, stops after a pause   (login; ?stop=1, which ends it, without)
GET  /api/rec                   that recording, a 16 kHz WAV, for the laptop   (login)
GET  /api/rec?from=N            while you talk: the raw samples from N on   (login)
POST /api/hearing?text=...      the laptop: what it has heard so far, for the screen
TCP  port 8081                  the brain's live line: "listen N" / "stop N" / "ping" out,
                                "mic laptop|buddy", "voice", "talk N|end", "feel NAME",
                                "mode NAME", "look EYES R G B" in (brain/README.md);
                                "scene NAME HAND BITS" and "react EYES MS" both ways, "hop",
                                "say MS TEXT", "base EYES" out: the pet on the screen follows
POST /api/heard?id=N&text=...   the laptop: what it heard
POST /api/tell?text=...&screen=...  the laptop says something unasked (a dream, a story):
                                shown and kept in the chat like an answer; 409 over an open question;
                                &private=1: only on its screen
POST /api/warm                  the chat page: you started typing, the laptop loads ahead
```

## The laptop's brain

Optional: [`brain/`](../brain/README.md) is a tray program for the laptop that runs a
small LLM (Gemma 4 E2B unless you pick another) through LM Studio, Bionic (its newer app) or another
model server. It:

- **answers** what you type on the Chat page: the whole answer there, the first
  sentence on its screen;
- **does things** when you ask: "remind me in 20 minutes to take the laundry out" (the
  timer rings with "take the laundry out"), "focus for 40 minutes", "be quiet for an
  hour", "do the teleport", "show me today", a new daily goal; and it knows your day
  and week for "how did I do this week?";
- **listens** when you hold its touch pad and talk, or press **Talk** on the Chat page
  (that one stops by itself after a pause): Parakeet (or Whisper) on the laptop turns it into words,
  which show in the chat. As soon as you start talking (or typing on the Chat page) the
  laptop starts loading the model, so the answer doesn't wait for that too;
- **looks** when you ask "what's this?" or press **Look** on the Chat page: it says
  "show me!", gives you about 2.5 seconds to hold the thing up, takes one colour photo
  (a white blink and a hop when it's taken) and Gemma says what it sees. The photo
  shows in the chat once you've entered the camera password on the Senses page;
- **writes fresh lines** about once an hour that it uses instead of its own: remarks
  out of nowhere (every 8–15 minutes while you're there and it's idle), the day's
  first greeting, now and then something after a pat, the evening's summing-up;
- **gets out of the way of games**: it spots one starting (Steam's running game, a
  game from its list in front, or anything else full screen that isn't a browser or
  video player), frees the graphics card and sends the buddy to nap until it closes;
- **answers at length when you ask for it** ("write 10 sentences about...", "give me
  examples", "explain...", "why..."): the whole answer, up to ~250 words,
  spoken out loud; the buddy's screen shows its first line and the chat its start, and
  a new question cuts the speech off. The settings window's Answer length makes it
  always one line or short, or as long as each message needs;
- **speaks its answers** out loud on the laptop with Caramel-2 when "Speak answers" is
  on ([`voice/`](../voice/README.md)), except while it's muted, through the laptop's
  speakers even while everything else plays on headphones (the brain's settings window picks
  the output, the voice and has a test line).

The model and the voice are only loaded while they're needed, and "Laptop brain" on the
Settings page (or the tray icon) switches it all off and frees the memory. Without the
laptop it uses its own words, as before. `laptop.h` is the buddy's side.

## Claude Code

Three hooks in `~/.claude/settings.json` let it react to Claude: a "!" bubble when
Claude is waiting on you (a small blinking "!" while you're focusing), a hop and a
tick when Claude finishes, and the bubble clears when you answer. If Claude finishes
while it's asleep, you get the tick when you come back.

```json
{
  "hooks": {
    "Notification": [{ "hooks": [{ "type": "command", "command": "curl -s -m 2 -X POST \"http://buddy.local/api/event?type=waiting\" > /dev/null || true" }] }],
    "Stop": [{ "hooks": [{ "type": "command", "command": "curl -s -m 2 -X POST \"http://buddy.local/api/event?type=done\" > /dev/null || true" }] }],
    "UserPromptSubmit": [{ "hooks": [{ "type": "command", "command": "curl -s -m 2 -X POST \"http://buddy.local/api/event?type=clear\" > /dev/null || true" }] }]
  }
}
```

`-m 2` caps the wait at 2 seconds if the buddy is unplugged. A git `post-commit` hook
can post `type=commit` to make it chomp.

## Privacy

The camera runs at 160×120 in grayscale and every frame is averaged down to a 16×12
grid of brightness values, compared with the previous one, and dropped. Nothing is
stored. The one exception is the dashboard's camera view: while that panel is open, the
latest frame (still 160×120 grayscale) is sent to the page every 300 ms, from
`/api/cam`, which asks for the firmware-upload login in `secrets.h`. Close the panel and
frames are dropped again within 3 seconds. The mic works the same way, as a loudness number, except while you talk to it: from
"listening..." until you let go (15 s at most) it records into RAM, and the laptop
fetches that recording, behind the same login, turns it into words and drops it; the
buddy keeps only the latest one, until a restart. The other camera exception is
"What's this?": when you ask it
to look, it takes one 640×480 colour photo, keeps only that latest one in RAM (gone at
a restart) and hands it, behind the same login, to the laptop's brain, which shows it
to the model on the laptop and keeps nothing. The mic is reduced to one
loudness number per 16 ms the rest of the time. Set `USE_CAMERA` or `USE_MIC` to 0 in
`config.h` to switch either off entirely; everything else keeps working.

The laptop's brain keeps a memory in a folder of notes on the laptop
(`~/Documents/Buddy`): what you told it to remember and a diary of your chats. You can
read, edit or delete any of it, or switch it off in the brain's settings.

Two things leave your network: it asks a time server for the time, and, only if you
set a location, open-meteo.com for the weather: the coordinates in `secrets.h` go to `api.open-meteo.com` every 30
minutes (after a failure it backs off up to an hour, and `weather refresh` works at
most once in 10 minutes). Leave them out and it talks to nothing but your LAN and the time server.

## Setup, build, flash

1. In `buddy/`, copy `secrets.h.example`, name the copy `secrets.h` and fill in a **2.4 GHz** WiFi network (the
   ESP32-S3 has no 5 GHz radio) and a password for firmware uploads. `secrets.h` is
   gitignored. Without WiFi there's no clock or dashboard, and the rest works.
2. Time zone (Central Europe by default: change it), presence and sound thresholds are all in `config.h`.
3. Optional, for weather: `WEATHER_LAT` and `WEATHER_LON` in `secrets.h` (your town's
   coordinates are plenty; see `secrets.h.example`).

4. Once: the compiler, the ESP32 core and the libraries (open a new terminal after the first line).

```
winget install ArduinoSA.CLI
arduino-cli config init
arduino-cli config add board_manager.additional_urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli core update-index
arduino-cli core install esp32:esp32@4.0.0
arduino-cli lib install "Adafruit GFX Library@2.0.1" "Adafruit SSD1306@2.5.18" "ArduinoJson@7.4.3"
```

5. Build it and put it on the board, from the repo root:

```
arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32S3:PSRAM=opi --output-dir build buddy
arduino-cli upload  --fqbn esp32:esp32:XIAO_ESP32S3:PSRAM=opi -p <PORT> buddy
```

`<PORT>` is the board's (`arduino-cli board list` shows it). The versions above are the ones it was
built and tested with.

6. Tell the laptop where it is: in Buddy's settings, under **General**, put `http://buddy.local` in
   **Buddy's address** (or its IP address). Keep `secrets.h` in `buddy/`: the app reads the password
   there, for the mic and the camera.

Adding or removing any file in `buddy/`, even a text file, makes arduino-cli
rebuild the whole core (about 10 minutes on Windows), which is why docs live
elsewhere; edits to existing files take a minute or two.

**Over WiFi** (handy once it's closed up in the enclosure): `http://buddy.local/update`
takes `build/buddy.ino.bin` (from the compile command above) in a browser, with the login from `secrets.h`. From PowerShell, curl needs
the `Origin` header for the updater's CSRF check. It asks for the password, so that doesn't end up in your history:

```powershell
curl.exe -u buddy -H "Origin: http://buddy.local" -F "update=@build/buddy.ino.bin" http://buddy.local/update
```

Stats live in NVS, so reflashing (by USB or WiFi) keeps them.

## Console and testing

Serial at 115200 accepts one command per line (`help` lists them); `/api/cmd` takes
the same commands. Useful ones:

```
state                      JSON status
focus s20                  20-second practice session
skip                       end the current phase now
expr love 3000             show an expression (normal focus happy sleepy sad surprised
                           drowsy love dizzy squint wink curious)
anim yawn|stretch|nom|hop|breathe     fx hearts|confetti|firework|z|note
sim away|here|dark|light|move|spike|clap2|wave|peek|shh|sit|off     fake the senses for 2 minutes
sim talk [mode]                                                     the talking face for 6 s, with a fake voice
sim sulk                                                            start sulking now (three pats end it)
game on|off                game mode: says so and naps; motion and light don't wake it
volume 0-3   play NAME     buzzer level (0 off), and any sound by name
led on|off|test   led R G B    light switch, colour check, hold a colour 10 s
bright auto|0-100          brightness follows the room, or a fixed level
temp   light   touch       chip temperature, photoresistor, touch pad readings
scene teleport|fly|nodoff|peek|whistle|sneeze     play a scene now
timer 5   timer off   timer    quick timer: start, cancel, time left
timer 20 laundry           a timer that says "laundry" when it rings
mute 60   mute off   mute  no sounds for an hour (the timer still rings), sounds back on
summary                    the day's summary card
motion                     the last movements, whether each counted as you, and the waves it saw
ask TEXT   lines           talk to it through the laptop's brain; the lines it has from it
look [TEXT]                "what's this?": it takes a photo and the brain says what it sees
listen   listen stop       record a spoken question (stops after a pause), or end it now
weather   weather refresh  the last forecast, or fetch a new one now
set glow|scenes|scenesound|water|lunch|eyes|evening|brain|voice on|off   switch a behaviour (saved)
set quiet 23 7             quiet hours, no sounds (equal hours = never quiet)
resetstats yes             wipe sessions, streak and pets
```

Every 30 s the console prints a `[status]` line with the light level, the last
movement, the mic levels and the chip temperature. Those are what to look at when tuning `DARK_LEVEL`,
`MOTION_CELL_DIFF` or the clap thresholds. For bench testing, `FAST_TIMERS 1` in
`config.h` makes every minute a second.

## Layout

One translation unit: `buddy.ino` includes every header, in dependency order, and a
header may only use what the ones above it define (no `extern`, no forward declarations):
`config.h` → `secrets.h` → `display.h` → `eyes.h` → `fx.h` → `input.h` → `clock.h` →
`settings.h` → `stats.h` → `sound.h` → `led.h` → `sense_cam.h` → `sense_mic.h` →
`weather.h` → `screens.h` → `touch.h` → `ldr.h` → `health.h` → `laptop.h` → `brain.h` → `life.h` →
`history.h` → `face.h` → `commands.h` → `web.h` → `lights.h` → `buddy.ino`.
`led.h` is the LED's hardware and saved settings, early so the console can change
them; `lights.h` decides what it shows, last so it can read the buddy's state.

- `brain.h` is the behaviour: one state machine (idle, focus, break, dozing, …) with
  timed reactions layered on top, so a reaction can never leave the face stuck. It
  also runs the quick timer.
- `life.h` is what it does unprompted: the scenes, noticing you, and the day's
  rhythm. `face.h` draws a frame from all of that; `commands.h` is the console and
  `/api/state`. `history.h` keeps the last two hours for the graphs and counts desk
  time; `settings.h` holds the switches `set` changes, saved in NVS.
- The camera and mic run as tasks on core 0 and publish plain counters and
  timestamps; the 30 fps UI loop on core 1 only reads them.
- Web requests use the loop's `g_now`, not a fresh `millis()`. A timestamp from the
  "future" made `now - g_stateAt` wrap and ended dashboard-started sessions instantly.

## Ideas not built yet

- **Wake word.** "hey buddy" on its own mic, instead of holding the touch pad.
- **A voice of its own.** A small speaker in the case instead of the laptop's.
  Caramel could also speak the idle remarks and greetings, not only answers.
- A git hook for commit chomps.
- The blobling creature replacing the eyes.
