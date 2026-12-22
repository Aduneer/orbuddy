// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// Passive buzzer on D0, switched by a PN2222 (D0 -> 1k -> base, buzzer from
// 5V through 100R to the collector, 1N4007 across it). A passive buzzer only
// makes the frequency it is fed, so each sound is a short list of notes
// played without blocking: soundService() moves to the next note from loop().
//
// LEDC channel 6 (timer 3) on purpose. The camera drives its clock from
// channel 0 / timer 0, and the Arduino core hands out free channels from 0
// upwards without knowing that, so anything auto-attached lands on the
// camera's timer and stops it. led.h takes channels 2-4 for the same reason.

#define BUZZER_PIN 1        // D0
#define BUZZER_CH  6
#define BUZZER_RES 10

struct Note { uint16_t hz; uint16_t ms; }; // hz 0 is a rest; {0, 0} ends a sound

// Note names, for reading the tunes below.
#define N_C6 1047
#define N_D6 1175
#define N_E6 1319
#define N_G6 1568
#define N_A6 1760
#define N_B5 988
#define N_C7 2093
#define N_E5 659
#define N_A5 880
#define N_FS6 1480
#define N_C5 523
#define N_D5 587
#define N_G5 784
#define N_D7 2349

static const Note SND_HELLO[]       = {{N_A5, 60}, {N_E6, 90}, {0, 0}};
static const Note SND_FOCUS_START[] = {{N_G6 / 2, 70}, {N_D6, 110}, {0, 0}};
static const Note SND_FOCUS_DONE[]  = {{N_C6, 110}, {N_E6, 110}, {N_G6, 110}, {N_C7, 260}, {0, 0}};
static const Note SND_GOAL[]        = {{N_C6, 90}, {N_E6, 90}, {N_G6, 90}, {N_C7, 180}, {0, 60},
                                       {N_G6, 90}, {N_C7, 320}, {0, 0}};
static const Note SND_BREAK_OVER[]  = {{N_E6, 140}, {N_B5, 200}, {0, 150}, {N_E6, 140}, {N_B5, 200}, {0, 0}};
static const Note SND_CANCEL[]      = {{N_E5, 90}, {N_A5 / 2, 160}, {0, 0}};
static const Note SND_PET[]         = {{N_G6, 40}, {0, 20}, {N_C7, 60}, {0, 0}};
static const Note SND_FLUSTER[]     = {{N_C7, 35}, {N_G6, 35}, {N_C7, 35}, {N_G6, 35}, {N_C7, 70}, {0, 0}};
static const Note SND_HI[]          = {{N_D6, 60}, {N_G6, 100}, {0, 0}};
static const Note SND_YAWN[]        = {{N_A5, 220}, {N_E5, 320}, {0, 0}};
static const Note SND_ATTENTION[]   = {{N_B5, 90}, {0, 40}, {N_FS6, 140}, {0, 0}};
static const Note SND_DONE[]        = {{N_E6, 80}, {N_A6, 140}, {0, 0}};
static const Note SND_MSG[]         = {{N_G6, 60}, {0, 40}, {N_G6, 60}, {0, 0}};
static const Note SND_TIMER[]       = {{N_C7, 80}, {0, 50}, {N_C7, 80}, {0, 50}, {N_C7, 80}, {0, 320},
                                       {N_C7, 80}, {0, 50}, {N_C7, 80}, {0, 50}, {N_C7, 80}, {0, 0}};
static const Note SND_BOO[]         = {{N_C6, 50}, {N_E6, 50}, {N_G6, 50}, {N_C7, 130}, {0, 0}};
static const Note SND_VWOOP[]       = {{N_C5, 25}, {N_E5, 25}, {N_G5, 25}, {N_C6, 25}, {N_E6, 25}, {N_G6, 25}, {N_C7, 60}, {0, 0}};
static const Note SND_VWOOP_BACK[]  = {{N_C7, 25}, {N_G6, 25}, {N_E6, 25}, {N_C6, 25}, {N_G5, 25}, {N_E5, 25}, {N_C5, 60}, {0, 0}};
static const Note SND_GRUMBLE[]     = {{294, 130}, {0, 40}, {262, 220}, {0, 0}};
static const Note SND_WHISTLE[]     = {{N_G6, 130}, {N_E6, 130}, {N_G6, 130}, {N_C7, 260}, {0, 90},
                                       {N_A6, 130}, {N_G6, 130}, {N_E6, 260}, {0, 90},
                                       {N_D6, 130}, {N_E6, 130}, {N_C6, 320}, {0, 0}};
static const Note SND_REMIND[]      = {{N_E6, 70}, {0, 50}, {N_A6, 110}, {0, 0}};
static const Note SND_CHIME[]       = {{N_C7, 60}, {N_G6, 140}, {0, 0}};
static const Note SND_SNEEZE[]      = {{N_A6, 60}, {0, 260}, {N_A6, 60}, {0, 260}, {N_D7, 30}, {N_E5, 90}, {0, 0}};
static const Note SND_WOW[]         = {{N_E6, 60}, {N_A6, 100}, {0, 0}};

struct NamedSound { const char* name; const Note* notes; };
static const NamedSound SOUNDS[] = {
  {"hello", SND_HELLO}, {"focus", SND_FOCUS_START}, {"done", SND_FOCUS_DONE},
  {"goal", SND_GOAL}, {"breakover", SND_BREAK_OVER}, {"cancel", SND_CANCEL},
  {"pet", SND_PET}, {"fluster", SND_FLUSTER}, {"hi", SND_HI}, {"yawn", SND_YAWN},
  {"attention", SND_ATTENTION}, {"claudedone", SND_DONE}, {"msg", SND_MSG},
  {"timer", SND_TIMER}, {"boo", SND_BOO}, {"vwoop", SND_VWOOP}, {"grumble", SND_GRUMBLE},
  {"whistle", SND_WHISTLE}, {"remind", SND_REMIND}, {"chime", SND_CHIME}, {"sneeze", SND_SNEEZE},
  {"wow", SND_WOW},
};

// Volume 0 (off) to 3. A passive buzzer gets quieter as the duty cycle drops
// away from 50%, which is the only volume knob it has.
static const uint16_t VOLUME_DUTY[] = {0, 12, 60, 512};
int g_volume = 2;

static Preferences s_soundPrefs;
static const Note* s_seq = nullptr;
static int s_noteIdx = 0;
static unsigned long s_noteEnd = 0;
static bool s_buzzerOk = false;
uint16_t g_noteHz = 0;   // what is playing right now (0 = nothing); the LED follows it while whistling

static void buzzerTone(uint16_t hz) {
  if (!s_buzzerOk) return;
  g_noteHz = g_volume > 0 ? hz : 0;
  if (hz == 0 || g_volume <= 0) { ledcWrite(BUZZER_PIN, 0); return; }
  ledcChangeFrequency(BUZZER_PIN, hz, BUZZER_RES);
  ledcWrite(BUZZER_PIN, VOLUME_DUTY[g_volume]);
}

void soundInit() {
  s_buzzerOk = ledcAttachChannel(BUZZER_PIN, 2000, BUZZER_RES, BUZZER_CH);
  if (s_buzzerOk) ledcWrite(BUZZER_PIN, 0);
  s_soundPrefs.begin("buddysnd", false);
  g_volume = constrain((int)s_soundPrefs.getUChar("vol", 2), 0, 3);
  Serial.printf("[sound] %s, volume %d\n", s_buzzerOk ? "ok" : "attach failed", g_volume);
}

void soundSetVolume(int v) {
  g_volume = constrain(v, 0, 3);
  s_soundPrefs.putUChar("vol", (uint8_t)g_volume);
}

// essential: the timers' own chimes, which are the point of having a buzzer.
// Everything else is chatter and stays silent in the quiet hours (settings.h).
// "mute 30": no sounds for a while. Like quiet hours, the timer still rings.
unsigned long g_muteUntil = 0;
// The mic is recording a question (brain.h listenStart): no beeps in the recording.
volatile bool g_listening = false;
bool mutedNow(unsigned long now) { return g_muteUntil && before(now, g_muteUntil); }

void soundPlay(const Note* seq, unsigned long now, bool essential = false) {
  if (!seq || g_volume <= 0) return;
  if (!essential && (quietNow() || mutedNow(now) || g_listening)) return;
  s_seq = seq;
  s_noteIdx = 0;
  buzzerTone(seq[0].hz);
  s_noteEnd = now + seq[0].ms;
}

void soundService(unsigned long now) {
  if (!s_seq || before(now, s_noteEnd)) return;
  const Note& n = s_seq[++s_noteIdx];
  if (n.ms == 0) { buzzerTone(0); s_seq = nullptr; return; }
  buzzerTone(n.hz);
  s_noteEnd = now + n.ms;
}

const Note* soundByName(const String& name) {
  for (const NamedSound& s : SOUNDS)
    if (name.equalsIgnoreCase(s.name)) return s.notes;
  return nullptr;
}
