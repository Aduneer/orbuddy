// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// Study stats and mood, kept in NVS so they survive power cuts and reflashes
// (uploading firmware does not erase the NVS partition).
//
// Days are local day numbers from clock.h. Until the clock is known (no WiFi
// yet), finished sessions wait in g_pend* and are credited to today as soon as
// it is; lifetime totals count them straight away.

struct DayRec {
  uint16_t day;       // local day number, 0 = empty slot
  uint16_t minutes;   // focused minutes
  uint8_t  sessions;  // finished focus sessions
  uint8_t  pets;
  uint16_t desk;      // minutes it saw you at the desk (was an unused field: old records read 0)
};
const int DAYS_KEPT = 14;

Preferences g_prefs;
DayRec   g_days[DAYS_KEPT];
uint32_t g_totalSessions = 0, g_totalMinutes = 0, g_totalPets = 0;
uint16_t g_streak = 0, g_streakDay = 0, g_bestStreak = 0;
uint8_t  g_goal = DEFAULT_DAILY_GOAL;
float    g_mood = 60;           // 0..100
uint16_t g_pendSessions = 0, g_pendMinutes = 0, g_pendPets = 0;
bool     g_statsDirty = false;
unsigned long g_statsDirtyAt = 0;
bool     g_prefsOk = false;
int      g_firstSeenDay = 0, g_firstSeenMin = -1;   // when it first saw you today (minute of day)

void statsSave() {
  if (!g_prefsOk) return;
  g_prefs.putBytes("days", g_days, sizeof(g_days));
  g_prefs.putUInt("tSes", g_totalSessions);
  g_prefs.putUInt("tMin", g_totalMinutes);
  g_prefs.putUInt("tPet", g_totalPets);
  g_prefs.putUShort("streak", g_streak);
  g_prefs.putUShort("streakDay", g_streakDay);
  g_prefs.putUShort("best", g_bestStreak);
  g_prefs.putUChar("goal", g_goal);
  g_prefs.putUChar("mood", (uint8_t)constrain((int)g_mood, 0, 100));
  g_statsDirty = false;
}

void statsLoad() {
  memset(g_days, 0, sizeof(g_days));
  g_prefsOk = g_prefs.begin("buddy", false);
  if (!g_prefsOk) {
    Serial.println("[stats] NVS unavailable, stats will not be kept");
    return;
  }
  if (g_prefs.getBytesLength("days") == sizeof(g_days)) g_prefs.getBytes("days", g_days, sizeof(g_days));
  g_totalSessions = g_prefs.getUInt("tSes", 0);
  g_totalMinutes  = g_prefs.getUInt("tMin", 0);
  g_totalPets     = g_prefs.getUInt("tPet", 0);
  g_streak        = g_prefs.getUShort("streak", 0);
  g_streakDay     = g_prefs.getUShort("streakDay", 0);
  g_bestStreak    = g_prefs.getUShort("best", 0);
  g_goal          = g_prefs.getUChar("goal", DEFAULT_DAILY_GOAL);
  g_mood          = g_prefs.getUChar("mood", 60);
  g_firstSeenDay  = g_prefs.getUShort("fsDay", 0);
  g_firstSeenMin  = g_prefs.getShort("fsMin", -1);
  Serial.printf("[stats] loaded: %lu sessions, %lu min, %lu pets, streak %u (best %u), goal %u\n",
                (unsigned long)g_totalSessions, (unsigned long)g_totalMinutes, (unsigned long)g_totalPets,
                g_streak, g_bestStreak, g_goal);
}

void statsTouch(unsigned long now) {
  if (!g_statsDirty) g_statsDirtyAt = now;
  g_statsDirty = true;
}

// Pets and mood change often; batch them into one write every 30 s at most.
void statsService(unsigned long now) {
  if (g_statsDirty && now - g_statsDirtyAt > 30000) statsSave();
}

DayRec* dayRec(int day, bool create) {
  if (day <= 0) return nullptr;
  for (auto& r : g_days) if (r.day == day) return &r;
  if (!create) return nullptr;
  DayRec* oldest = &g_days[0];
  for (auto& r : g_days) if (r.day < oldest->day) oldest = &r;
  *oldest = {(uint16_t)day, 0, 0, 0, 0};
  return oldest;
}

void bumpStreak(int today) {
  if (g_streakDay == today) return;
  g_streak = (g_streakDay == today - 1) ? g_streak + 1 : 1;
  g_streakDay = today;
  if (g_streak > g_bestStreak) g_bestStreak = g_streak;
}

// The streak as it stands today: still alive if the last study day was
// yesterday (today's session may not have happened yet).
int streakNow() {
  int today = todayNum();
  if (today < 0) return g_streak;
  return (g_streakDay >= today - 1) ? g_streak : 0;
}

void todayCounts(int& sessions, int& minutes, int& pets) {
  DayRec* r = dayRec(todayNum(), false);
  sessions = (r ? r->sessions : 0) + g_pendSessions;
  minutes  = (r ? r->minutes  : 0) + g_pendMinutes;
  pets     = (r ? r->pets     : 0) + g_pendPets;
}

// Called once when the clock first becomes valid.
void statsClockReady() {
  int today = todayNum();
  if (today < 0 || (!g_pendSessions && !g_pendMinutes && !g_pendPets)) return;
  DayRec* r = dayRec(today, true);
  r->sessions += g_pendSessions;
  r->minutes  += g_pendMinutes;
  r->pets     += g_pendPets;
  if (g_pendSessions) bumpStreak(today);
  g_pendSessions = g_pendMinutes = g_pendPets = 0;
  statsSave();
}

// Returns true if this session is the one that reached today's goal.
bool recordSession(int minutes) {
  g_totalSessions++;
  g_totalMinutes += minutes;
  int today = todayNum();
  DayRec* r = dayRec(today, true);
  if (r) {
    r->sessions++;
    r->minutes += minutes;
    bumpStreak(today);
  } else {
    g_pendSessions++;
    g_pendMinutes += minutes;
  }
  statsSave();
  int s, m, p;
  todayCounts(s, m, p);
  return s == g_goal;
}

void recordPet(unsigned long now) {
  g_totalPets++;
  DayRec* r = dayRec(todayNum(), true);
  if (r) r->pets++;
  else   g_pendPets++;
  statsTouch(now);
}

// Back to a fresh buddy: no sessions, streak or pets. The goal is kept.
void statsReset() {
  memset(g_days, 0, sizeof(g_days));
  g_totalSessions = g_totalMinutes = g_totalPets = 0;
  g_streak = g_streakDay = g_bestStreak = 0;
  g_pendSessions = g_pendMinutes = g_pendPets = 0;
  g_mood = 60;
  statsSave();
  Serial.println("[stats] reset");
}

// Desk time: history.h calls this once a minute while you're there.
void recordDeskMinute(unsigned long now) {
  DayRec* r = dayRec(todayNum(), true);
  if (!r) return;
  r->desk++;
  statsTouch(now);
}

int todayDesk() {
  DayRec* r = dayRec(todayNum(), false);
  return r ? r->desk : 0;
}

bool seenToday() { return todayNum() > 0 && g_firstSeenDay == todayNum(); }

// Returns true the first time it is called on a new day: the day's first sighting.
bool markSeenToday() {
  int today = todayNum();
  if (today <= 0 || g_firstSeenDay == today) return false;
  g_firstSeenDay = today;
  g_firstSeenMin = minuteOfDay();
  if (g_prefsOk) {
    g_prefs.putUShort("fsDay", (uint16_t)today);
    g_prefs.putShort("fsMin", (int16_t)g_firstSeenMin);
  }
  return true;
}

void addMood(float d, unsigned long now) {
  g_mood = constrain(g_mood + d, 0.0f, 100.0f);
  statsTouch(now);
}
