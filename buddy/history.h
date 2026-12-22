// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// The last two hours, one sample a minute, for the dashboard's graphs: room
// light, sound, chip temperature, and whether you were there or focusing.
// The same minute tick counts desk time (stats.h), the minutes towards the
// next "water?", and today's longest sitting stretch. RAM only: a reboot
// starts the graphs afresh, the desk minutes are saved.

const int HIST_N = 120;
uint8_t g_hLight[HIST_N];   // photoresistor %, 255 = unknown
int8_t  g_hSound[HIST_N];   // average dB over the minute, -128 = unknown
uint8_t g_hTemp[HIST_N];    // chip C, 0 = unknown
uint8_t g_hFlags[HIST_N];   // bit 0 here, bit 1 focusing
uint8_t g_hMoves[HIST_N];   // movements that counted as you being there (sense_cam.h)
int g_hHead = 0, g_hCount = 0;
int g_longestSit = 0, g_longestSitDay = 0;   // minutes, today

static unsigned long s_histAt = 60000, s_histSecAt = 0;
static uint32_t s_movesSeen = 0;
static float s_soundSum = 0;
static int s_soundN = 0;

void historyService(unsigned long now) {
  if (!before(now, s_histSecAt)) {           // sound: one reading a second, averaged over the minute
    s_histSecAt = now + 1000;
    if (g_micOk) { s_soundSum += g_micDb; s_soundN++; }
  }
  if (before(now, s_histAt)) return;
  s_histAt = now + 60000;

  bool here = present(now);
  int i = g_hHead;
  g_hLight[i] = g_ldr >= 0 ? (uint8_t)(g_ldr / 40.95f + 0.5f) : 255;
  g_hSound[i] = s_soundN ? (int8_t)constrain((int)lroundf(s_soundSum / s_soundN), -127, 0) : -128;
  g_hTemp[i]  = isnan(g_chipC) ? 0 : (uint8_t)constrain((int)lroundf(g_chipC), 1, 255);
  g_hFlags[i] = (here ? 1 : 0) | (g_state == ST_FOCUS ? 2 : 0);
  uint32_t mv = g_camMoves;
  g_hMoves[i] = (uint8_t)min(mv - s_movesSeen, (uint32_t)255);
  s_movesSeen = mv;
  g_hHead = (g_hHead + 1) % HIST_N;
  if (g_hCount < HIST_N) g_hCount++;
  s_soundSum = 0;
  s_soundN = 0;

  // Grudges (brain.h): minutes at the desk with no attention.
  unsigned long care = max(g_lastPetAt, max(g_lastPressAt, g_askAt));
  if (care && sinceMs(now, care) < 60000) g_ignoredMin = 0;
  else if (here && !asleep() && g_state != ST_FOCUS && g_state != ST_BREAK && ++g_ignoredMin >= SULK_AFTER_MIN)
    startSulk(now);

  if (here && !asleep()) {
    recordDeskMinute(now);
    if (g_state != ST_BREAK) g_waterMin++;
    int today = todayNum();
    if (today != g_longestSitDay) { g_longestSitDay = today; g_longestSit = 0; g_sulking = false; g_ignoredMin = 0; }
    if (g_seenMotionAt) g_longestSit = max(g_longestSit, (int)(sinceMs(now, g_sitSince) / 60000));
  }
}

// Oldest first.
String historyJson() {
  String j;
  j.reserve(2900);
  j += "{\"step\":60,\"light\":[";
  int start = (g_hHead - g_hCount + HIST_N) % HIST_N;
  for (int k = 0; k < g_hCount; k++) {
    int i = (start + k) % HIST_N;
    if (k) j += ',';
    if (g_hLight[i] == 255) j += "null"; else j += g_hLight[i];
  }
  j += "],\"sound\":[";
  for (int k = 0; k < g_hCount; k++) {
    int i = (start + k) % HIST_N;
    if (k) j += ',';
    if (g_hSound[i] == -128) j += "null"; else j += (int)g_hSound[i];
  }
  j += "],\"temp\":[";
  for (int k = 0; k < g_hCount; k++) {
    int i = (start + k) % HIST_N;
    if (k) j += ',';
    if (!g_hTemp[i]) j += "null"; else j += g_hTemp[i];
  }
  j += "],\"moves\":[";
  for (int k = 0; k < g_hCount; k++) {
    if (k) j += ',';
    j += g_hMoves[(start + k) % HIST_N];
  }
  j += "],\"flags\":[";
  for (int k = 0; k < g_hCount; k++) {
    if (k) j += ',';
    j += g_hFlags[(start + k) % HIST_N];
  }
  j += "]}";
  return j;
}
