// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// Settings changed from the dashboard or the console ("set NAME VALUE"),
// kept in NVS. A firmware that adds a field changes the size, and a stored
// blob of the wrong size is ignored, so new settings start at their defaults.

struct Settings {
  bool    glow      = true;   // a faint glow on the LED while you're there, coloured by its mood
  bool    scenes    = true;   // little scenes on its own (teleport, fly, ...)
  bool    water     = true;   // "water?" after every 90 minutes at the desk
  bool    lunch     = true;   // "lunch?" once around midday
  bool    eyeBreaks = true;   // every 20 minutes of focus: look at something far away for 20 s
  bool    evening   = true;   // warm light in the evening, and the day's summary
  uint8_t quietFrom = 23;     // no chatter sounds from this hour...
  uint8_t quietTo   = 7;      // ...until this one; timer sounds always play
  bool    brain     = true;   // use the laptop's brain when it's running (laptop.h); off: it unloads its model
  bool    sceneSounds = false;  // beeps during scenes; off by default, since a sudden "vwoop" from nowhere startles
  bool    voice     = false;    // the laptop speaks its answers out loud (brain/buddy_brain.py)
};

Settings g_set;
static Preferences s_setPrefs;

void settingsLoad() {
  if (!s_setPrefs.begin("buddycfg", false)) return;
  // New fields go at the end, so an older, shorter record still fills the
  // fields it has and the rest keep their defaults.
  size_t n = s_setPrefs.getBytesLength("s");
  if (n > 0 && n <= sizeof(Settings)) s_setPrefs.getBytes("s", &g_set, n);
}

void settingsSave() { s_setPrefs.putBytes("s", &g_set, sizeof(Settings)); }

static bool hourIn(int h, int from, int to) {
  if (from == to) return false;
  return from < to ? (h >= from && h < to) : (h >= from || h < to);
}

// Quiet hours: chatter (pets, greetings, scenes) stays silent.
bool quietNow() {
  struct tm t;
  return timeNow(t) && hourIn(t.tm_hour, g_set.quietFrom, g_set.quietTo);
}

bool eveningNow() {
  struct tm t;
  return g_set.evening && timeNow(t) && hourIn(t.tm_hour, EVENING_HOUR, 5);
}

int minuteOfDay() {
  struct tm t;
  return timeNow(t) ? t.tm_hour * 60 + t.tm_min : -1;
}
