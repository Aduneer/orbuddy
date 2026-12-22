// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// ---- Features ----
// Each part degrades on its own: if one fails to start, the buddy carries on
// without it and says why on serial. Set one to 0 to not even try.
#define USE_WIFI   1   // clock, dashboard, Claude Code events (needs secrets.h)
#define USE_CAMERA 1   // presence, eyes that follow movement, lights on/off.
                       // Frames are reduced to a 16x12 grid on the board and
                       // dropped, except the dashboard's camera view and the
                       // "What's this?" photo, both behind the login.
#define USE_MIC    1   // claps, startles, dancing to music. Only loudness is
                       // measured, except while you talk to it: that recording
                       // stays in RAM and goes to the laptop, behind the login.

// ---- Pins (see docs/ASSEMBLY.md) ----
#define BUTTON_PIN 2   // D1, to GND, INPUT_PULLUP
#define POT_PIN    3   // D2, must stay on ADC1 (GPIO 1-10): ADC2 is useless with WiFi on
#define OLED_SDA   5   // D4
#define OLED_SCL   6   // D5
#define OLED_ADDR  0x3C
#define MIC_CLK_PIN  42   // PDM microphone on the Sense board
#define MIC_DATA_PIN 41

// Camera (XIAO ESP32S3 Sense)
#define PWDN_GPIO_NUM     -1
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM     10
#define SIOD_GPIO_NUM     40
#define SIOC_GPIO_NUM     39
#define Y9_GPIO_NUM       48
#define Y8_GPIO_NUM       11
#define Y7_GPIO_NUM       12
#define Y6_GPIO_NUM       14
#define Y5_GPIO_NUM       16
#define Y4_GPIO_NUM       18
#define Y3_GPIO_NUM       17
#define Y2_GPIO_NUM       15
#define VSYNC_GPIO_NUM    38
#define HREF_GPIO_NUM     47
#define PCLK_GPIO_NUM     13

// ---- Study timer ----
#define FOCUS_MIN_MINUTES   10   // the knob picks the length in steps across this range
#define FOCUS_MAX_MINUTES   60
#define FOCUS_STEP_MINUTES   5
#define BREAK_SHORT_MINUTES  5
#define BREAK_LONG_MINUTES  15
#define LONG_BREAK_EVERY     4   // every 4th finished session earns the long break
#define DEFAULT_DAILY_GOAL   4   // sessions; changeable from the dashboard

// Set to 1 to run every timer 60x faster (minutes become seconds) for bench
// testing. The dashboard's "focus?sec=" does the same for a single session.
#define FAST_TIMERS 0

// ---- Clock ----
// POSIX TZ string for Germany (CET/CEST with the EU switch dates). Change it to yours.
#define TZ_INFO  "CET-1CEST,M3.5.0,M10.5.0/3"
#define NTP_1    "pool.ntp.org"
#define NTP_2    "time.cloudflare.com"
#define HOSTNAME "buddy"          // mDNS serves it as buddy.local
#define LATE_FROM_HOUR   0        // from midnight to 5 it yawns and suggests bed
#define LATE_UNTIL_HOUR  5
#define LATE_NUDGE_EVERY_MS 1800000UL

// ---- Presence (camera) ----
// Flip these if the eyes look away from movement instead of toward it; it
// depends on how the camera ends up mounted in the enclosure.
#define CAM_MIRROR_X 1
#define CAM_FLIP_Y   0
// The board sits upside down in the figure's head, under the screen. The
// picture is turned the right way up in software before anything looks at it,
// so the eyes, the motion grid and the dashboard view all stay as they were.
#define CAM_ROTATE_180 1
#define MOTION_CELL_DIFF   7      // a 10x10-pixel cell must change this much (0-255) to count
#define MOTION_MIN_CELLS   2      // this many changed cells = someone moved
// A wave at it: the movement swings left-right WAVE_SWINGS times within
// WAVE_WINDOW_MS, each swing at least WAVE_MIN_STEP across (-1..1) and WAVE_MIN_CELLS big.
#define WAVE_MIN_CELLS     4
#define WAVE_MIN_STEP      0.15f
#define WAVE_SWINGS        3
#define WAVE_WINDOW_MS     2000
// Covering the camera with a hand: the picture drops to under COVER_DROP_PCT % of
// what it was (from at least COVER_MIN_LIGHT), then comes back. Back within
// PEEK_MAX_MS = peekaboo; after SHH_MIN_MS to SHH_MAX_MS = shh (quiet for an hour).
#define COVER_MIN_LIGHT    25
#define COVER_DROP_PCT     40
#define PEEK_MAX_MS        2500
#define SHH_MIN_MS         3000
#define SHH_MAX_MS         10000
#define WAKE_MOTION_CELLS  5      // a bigger movement is needed to wake it from a nap
#define LDR_JUMP           330    // a photoresistor step this big (of 4095, ~8%) is the room light, not you
#define LIGHT_JUMP_LEVEL   15     // the same from the camera alone: the whole picture this much brighter or darker
#define PRESENCE_MIN_CELLS 3      // to count as "still here": this many cells, or two smaller movements within 20 s
#define AWAY_AFTER_MS      300000UL   // no movement for 5 min = you left
#define WELCOME_AFTER_MS   600000UL   // away at least 10 min earns a proper "hi!"
#define SIT_NUDGE_MS       3000000UL  // 50 min at the desk without a study session -> "stretch?"
#define SIT_RESET_MS       180000UL   // gone 3 min counts as having got up
#define SIT_SNOOZE_MS      1200000UL  // holding the button on a nudge snoozes it this long
// The room read 19-26 in daylight on the first run (auto-exposure keeps the
// mean low), so "dark" sits well below that: missing a night is better than
// falling asleep on someone working in a dim room. Check the [status] lines.
#define DARK_LEVEL          8     // mean frame brightness below this = lights off
#define LIGHT_MARGIN        6     // and above DARK_LEVEL + this = lights back on

// Photoresistor on D8 with 100k to GND. When fitted it decides dark/light
// instead of the camera, whose auto-exposure pulls every scene toward mid-grey
// and so reads ~128 whatever the room. Measured with 100k: ceiling light 90%,
// only the monitor on 25%, phone torch 100%. Monitor-only counts as light on
// purpose: if the screen is on, you are probably still at the desk.
#define USE_LDR             1
#define LDR_DARK_PCT        12    // below this = lights off (guess: not yet measured in a fully dark room)
#define LDR_LIGHT_PCT       20    // above this = lights back on

// ---- Day rhythm and scenes (life.h) ----
#define EVENING_HOUR      21        // warm light and the day's summary from here (until 5)
#define WATER_EVERY_MIN   90        // "water?" after this many minutes at the desk; a break resets it
#define SCENE_MIN_MS      240000UL  // a little scene every 4-9 minutes while you're there
#define SCENE_MAX_MS      540000UL
#define BORED_AFTER_MS    7200000UL // 2 h of being ignored: bored, and scenes come twice as often
#define LEAN_CELLS        60        // a movement over this many of the 192 grid cells = you leaned in
#define LDR_PEEK_MIN      330       // peekaboo needs at least this much light (of 4095) to notice a hand

// ---- Heat ----
// The die runs 20-30 C over the room even when all is well. 75 is a guess with
// headroom (the chip is rated for 85 C around it); once the head has been
// closed for an hour, check the dashboard's reading and set this ~10 C above it.
#define CHIP_HOT_C        75
#define CHIP_COOL_MARGIN   5    // "hot" clears only this far below, so it can't flap
#define HOT_NAG_EVERY_MS 900000UL  // says so again every 15 min while it stays hot

// ---- Microphone ----
#define CLAP_DB_OVER    20    // a clap is this many dB above the room's background...
#define CLAP_FLOOR_DB  -30    // ...and louder than this in absolute terms (dBFS). The quiet room sits near -72.
#define MUSIC_DB_OVER    7    // music: this far over the quiet-room level, most of the time

// ---- Behaviour timings (ms) ----
#define HOLD_MS              1000
#define DOUBLE_PRESS_MS       300    // second press within this = double press (a pet)
#define DIM_AFTER_MS         60000
#define FOCUS_DIM_AFTER_MS   30000   // dims sooner while focusing: less distracting
#define NAP_AFTER_MS         600000  // no camera: no input this long -> naps
#define SLEEPY_BEFORE_NAP_MS 20000   // how long it droops before the screen goes off
#define WAITING_GIVE_UP_MS   300000  // break over and ignored this long -> back to idle
#define ATTENTION_MAX_MS     1200000 // a Claude "waiting" sign clears itself after this
#define BREAK_TIP_EVERY_MS   75000

// ---- Display ----
// Screen brightness is set in display.h from the room's level (below).
#define OLED_DIM_FACTOR   0.4f    // dimmed (no input for a while) = this share of the room's level
#define OLED_NIGHT_BELOW  0.15f   // below this level the panel switches to its low-power settings

// Brightness follows the room (lights.h): the photoresistor's % from
// BRIGHT_DARK_PCT (dimmest) up to BRIGHT_FULL_PCT (brightest). With the
// readings above, monitor-only sits near the bottom and the ceiling light at the top.
#define BRIGHT_DARK_PCT   10
#define BRIGHT_FULL_PCT   80
#define LED_MIN_LEVEL     0.12f   // the LED's brightness in a dark room, 0-1

// Always on USB power, so no need to scrape by at 80 MHz (the WiFi floor):
// 160 leaves headroom for camera, mic, WiFi and 30 fps eyes at once.
#define CPU_MHZ 160
