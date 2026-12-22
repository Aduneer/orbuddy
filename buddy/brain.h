// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// The buddy's behaviour: one state machine for what it is doing (idle, a focus
// session, a break, asleep, ...), with reactions layered on top. A reaction is
// a temporary expression ("love" after a pet, "surprised" at a bang) that
// expires back to whatever the state's own expression is, so no reaction can
// leave the face stuck.

#if FAST_TIMERS
const unsigned long MINUTE_MS = 1000;   // bench testing: a "minute" is a second
#else
const unsigned long MINUTE_MS = 60000;
#endif

enum State { ST_IDLE, ST_FOCUS, ST_CELEBRATE, ST_BREAK, ST_WAITING, ST_CANCELLED,
             ST_STATS, ST_NUDGE, ST_DOZE, ST_NAP };
static const char* STATE_NAME[] = {"idle", "focus", "celebrate", "break", "waiting",
                                   "cancelled", "stats", "nudge", "doze", "nap"};

enum Anim { ANIM_NONE, ANIM_YAWN, ANIM_STRETCH, ANIM_NOM, ANIM_BREATHE };

State g_state = ST_IDLE;
unsigned long g_stateAt = 0;

int g_focusMinutes = 25;
unsigned long g_phaseLenMs = 0;   // length of the running focus or break
int g_phaseMinutes = 0;           // what that phase counts as
int g_cycleSessions = 0;          // sessions since the last long break

unsigned long g_lastInputAt = 0;
unsigned long g_perkUntil = 0;    // stay bright until then (something just happened)

// Gaze
unsigned long g_nextLookAt = 0;
float g_wanderX = 0, g_wanderY = 0;
float g_followX = 0, g_followY = 0;

// Face
Expr g_reactExpr = EXPR_NORMAL;
unsigned long g_reactUntil = 0;
Anim g_anim = ANIM_NONE;
unsigned long g_animAt = 0, g_animUntil = 0;
float g_hopY = 0, g_hopV = 0;

// Cards
char g_msg[28] = "";
unsigned long g_msgUntil = 0;
unsigned long g_knobCardUntil = 0;
unsigned long g_glanceUntil = 0, g_nextGlanceAt = 0;
int g_lastChimeHour = -1;

// Claude Code
bool g_attention = false;
bool g_doneWhileAway = false;
unsigned long g_attentionAt = 0, g_checkUntil = 0;

// Breaks
bool g_breathing = false;
unsigned long g_nextTipAt = 0;
int g_tipIdx = 0;
const unsigned long BREATH_PHASE_MS = 4000;
const int BREATH_CYCLES = 4;

// Presence and surroundings
unsigned long g_seenMotionAt = 0, g_sitSince = 0, g_snoozeUntil = 0;
bool g_dark = false;
unsigned long g_darkSince = 0, g_lightSince = 0;
unsigned long g_napAt = 0;
unsigned long g_nextLateAt = 0, g_nextLifeAt = 0, g_nextLonelyAt = 0;
unsigned long g_lastPetAt = 0, g_moodAt = 0;
int g_petRun = 0;

// Grudges: at the desk SULK_AFTER_MIN minutes (focus sessions not counted) with no
// pat, button press or question, it sulks: squints, looks away from you, no remarks
// or scenes, and the brain answers huffily. Three pats win it back; a new day clears
// it. Only real attention counts: waking up because it saw you move doesn't.
const int SULK_AFTER_MIN = 120;
int g_ignoredMin = 0;                  // history.h counts them, a minute at a time
bool g_sulking = false;
uint8_t g_sulkPats = 0;
unsigned long g_lastPressAt = 0;       // the button or the knob

// Game mode ("game on" from the laptop's brain, which spots games): it says so and
// naps, and neither movement nor the room light wakes it, since you're right there
// playing. A pat or a question still does, and it dozes off again a minute later.
// Cleared by "game off", or when the laptop has been gone ten minutes.
bool g_gaming = false;
bool g_gameNapNow = false;   // nap as soon as "gaming? i'll nap" has been shown
unsigned long g_nextHotAt = 0;
unsigned long g_leftAt = 0;        // your last movement before it dozed off because you'd gone
unsigned long g_lastGrumbleAt = 0;
int g_waterMin = 0;                // minutes at the desk since the last "water?" or break

// Messages waiting their turn (sayLater): each shows when the one before is done.
char g_queue[3][28];
unsigned long g_queueMs[3];
bool g_queuePrivate[3];
int g_queueN = 0;

// Whose eyes a message is for: an answer from the laptop's own chat is private, and stays
// off the open page (/api/screen) and the live line. Every message carries that itself, and
// so does the last frame drawn: a time limit could run out with the words still up.
bool g_sayPrivate = false;     // what's being said right now
bool g_msgPrivate = false;     // the message in g_msg
bool g_framePrivate = false;   // what the screen shows (face.h drawFrame)

// Quick timer: hold the button and turn the knob. Runs beside everything else.
unsigned long g_qtUntil = 0, g_qtLen = 0;   // g_qtLen 0 = none running
bool g_qtRinging = false;
char g_qtLabel[SCREEN_CHARS + 1] = "";       // what it's for ("laundry"), said when it rings
unsigned long g_qtRingAt = 0, g_qtNextRing = 0;
bool g_timerSetting = false;               // button held, knob picking the minutes
int g_timerSetMin = 5;
unsigned long g_timerCardUntil = 0;

unsigned long g_summaryUntil = 0;          // the day's summary card

// Microphone
uint32_t g_seenSpike = 0, g_seenClap2 = 0, g_seenBeat = 0;
unsigned long g_soundSince = 0, g_nextNoteAt = 0;
bool g_music = false;

// Stats pages
int g_page = 0;
unsigned long g_pageAt = 0;

// Test hooks ("sim" command): pretend presence or darkness for two minutes.
int g_simPresent = -1, g_simDark = -1;
unsigned long g_simUntil = 0;

// The loop's clock for this iteration. Web requests are handled mid-loop and
// must use this rather than a fresh millis(): a timestamp a few ms in the
// "future" of the loop's `now` used to make `now - g_stateAt` wrap to ~49
// days, so a focus started from the dashboard finished on the spot.
unsigned long g_now = 0;

// ---------------------------------------------------------------- helpers

// For timestamps written by the sensor tasks: they can be a hair newer than
// the `now` this loop read, and a negative age must not wrap to ~49 days.
static inline unsigned long sinceMs(unsigned long now, unsigned long t) {
  long d = (long)(now - t);
  return d < 0 ? 0 : (unsigned long)d;
}

void enter(State s, unsigned long now) {
  g_state = s;
  g_stateAt = now;
  Serial.printf("[state] %s\n", STATE_NAME[s]);
}

void say(unsigned long now, unsigned long ms, const char* fmt, ...) {
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(g_msg, sizeof(g_msg), fmt, ap);
  va_end(ap);
  g_msgUntil = now + ms;
  g_msgPrivate = g_sayPrivate;
  if (!g_fromLine && !g_msgPrivate) lineSend("say %lu %s", ms, g_msg);
  g_glanceUntil = 0;
  g_knobCardUntil = 0;
}

// Like say(), but waits for the current message to finish first.
void sayLater(unsigned long now, unsigned long ms, const char* fmt, ...) {
  char buf[28];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(buf, sizeof(buf), fmt, ap);
  va_end(ap);
  if (!before(now, g_msgUntil)) { say(now, ms, "%s", buf); return; }
  if (g_queueN >= 3) return;
  strcpy(g_queue[g_queueN], buf);
  g_queuePrivate[g_queueN] = g_sayPrivate;
  g_queueMs[g_queueN++] = ms;
}

// A longer text (the laptop's answers) as screen-sized pieces, split at
// spaces, one after another. At most four pieces: the queue holds three.
void sayLong(unsigned long now, const char* text) {
  const char* p = text;
  for (int piece = 0; *p && piece < 4; piece++) {
    while (*p == ' ') p++;
    int cut = strlen(p);
    if (cut > SCREEN_CHARS) {
      cut = SCREEN_CHARS;
      while (cut > 0 && p[cut] != ' ') cut--;
      if (cut == 0) cut = SCREEN_CHARS;  // one long word: just cut it
    }
    char buf[SCREEN_CHARS + 1];
    memcpy(buf, p, cut);
    buf[cut] = 0;
    unsigned long ms = max(1800UL, 700UL + 90UL * cut);
    if (piece == 0) say(now, ms, "%s", buf);
    else sayLater(now, ms, "%s", buf);
    p += cut;
  }
}

void react(Expr e, unsigned long ms, unsigned long now) {
  // Some call it every frame while something lasts: the pet hears of it once.
  if (!g_fromLine && (e != g_reactExpr || !before(now, g_reactUntil))) lineSend("react %s %lu", EXPR_NAME[e], ms);
  g_reactExpr = e;
  g_reactUntil = now + ms;
}

void hop(float strength) {
  if (g_hopY <= -0.5f) return;            // only from (near) the ground
  g_hopV = -strength;
  if (!g_fromLine) lineSend("hop");
}

void startAnim(Anim a, unsigned long ms, unsigned long now) {
  g_anim = a;
  g_animAt = now;
  g_animUntil = now + ms;
}

void perk(unsigned long now, unsigned long ms = 10000) {
  g_perkUntil = now + ms;
  setDim(false);
}

unsigned long remainingMs(unsigned long now) {
  unsigned long elapsed = sinceMs(now, g_stateAt);
  return elapsed >= g_phaseLenMs ? 0 : g_phaseLenMs - elapsed;
}

bool simActive(unsigned long now) { return before(now, g_simUntil); }

bool presenceKnown(unsigned long now) { return g_camOk || (simActive(now) && g_simPresent >= 0); }

// Without a camera, assume someone is there.
bool present(unsigned long now) {
  if (simActive(now) && g_simPresent >= 0) return g_simPresent == 1;
  if (!g_camOk) return true;
  return sinceMs(now, g_lastPresenceAt) < AWAY_AFTER_MS;  // from boot (0) too: assumed there at first
}

bool asleep() { return g_state == ST_DOZE || g_state == ST_NAP; }

bool awakeAndFree() {
  return g_state == ST_IDLE || g_state == ST_WAITING || g_state == ST_CANCELLED ||
         g_state == ST_STATS || g_state == ST_NUDGE;
}

void showRemaining(unsigned long now) {
  unsigned long s = (remainingMs(now) + 999) / 1000;
  if (FAST_TIMERS) s *= 60; // show what it would read at real speed
  say(now, 2000, "%lu:%02lu", s / 60, s % 60);
}

// ---------------------------------------------------------------- transitions

void goIdle(unsigned long now) {
  g_breathing = false;
  if (g_anim == ANIM_BREATHE || g_anim == ANIM_STRETCH) g_anim = ANIM_NONE;
  enter(ST_IDLE, now);
}

void startFocus(unsigned long now, unsigned long lenMs, int creditMinutes) {
  g_phaseLenMs = lenMs;
  g_phaseMinutes = creditMinutes;
  g_breathing = false;
  g_anim = ANIM_NONE;
  setPanel(true);
  perk(now, 3000);
  say(now, 1200, "focus %d", creditMinutes);
  soundPlay(SND_FOCUS_START, now);
  enter(ST_FOCUS, now);
}

void finishFocus(unsigned long now) {
  // Sessions under 5 minutes are practice (or testing) and are not recorded.
  bool counts = g_phaseMinutes >= 5;
  bool goal = counts && recordSession(g_phaseMinutes);
  if (counts) g_cycleSessions++;
  addMood(goal ? 20 : 10, now);
  setPanel(true);
  perk(now, 15000);
  int s, m, p;
  todayCounts(s, m, p);
  soundPlay(goal ? SND_GOAL : SND_FOCUS_DONE, now, true);
  if (goal) {
    say(now, 2500, "goal!");
    spawnFirework(28, 10, 16);
    spawnFirework(100, 12, 16);
    spawnConfetti(20);
  } else if (counts) {
    say(now, 1800, "done! %d/%d", s, g_goal);
    spawnConfetti(16);
  } else {
    say(now, 1500, "done!");
    spawnConfetti(10);
  }
  Serial.printf("[focus] finished, %d min%s, today %d/%d\n", g_phaseMinutes, counts ? "" : " (not recorded)", s, g_goal);
  enter(ST_CELEBRATE, now);
}

void startBreak(unsigned long now) {
  bool longBreak = g_cycleSessions >= LONG_BREAK_EVERY;
  if (longBreak) g_cycleSessions = 0;
  int mins = longBreak ? BREAK_LONG_MINUTES : BREAK_SHORT_MINUTES;
  g_phaseLenMs = (unsigned long)mins * MINUTE_MS;
  g_phaseMinutes = mins;
  g_nextTipAt = now + 20000;
  g_sitSince = now; // a study cycle has its own breaks; don't nudge on top of them
  g_waterMin = 0;   // and the break tips include water
  say(now, 1500, "break %d", mins);
  enter(ST_BREAK, now);
}

void endBreak(unsigned long now) {
  g_breathing = false;
  g_anim = ANIM_NONE;
  setPanel(true);
  perk(now, 15000);
  react(EXPR_SURPRISED, 800, now);
  hop(2.5f);
  soundPlay(SND_BREAK_OVER, now, true);
  g_nextTipAt = now + 1500;
  enter(ST_WAITING, now);
}

void cancelFocus(unsigned long now) {
  addMood(-4, now);
  say(now, 1200, "cancelled");
  soundPlay(SND_CANCEL, now);
  enter(ST_CANCELLED, now);
}

void doze(unsigned long now) {
  g_anim = ANIM_NONE;
  g_breathing = false;
  enter(ST_DOZE, now);
}

void napNow(unsigned long now) {
  setPanel(false);
  clearParticles();
  g_napAt = now;
  enter(ST_NAP, now);
}

void wake(unsigned long now, const char* why) {
  bool wasNap = g_state == ST_NAP;
  unsigned long slept = wasNap ? sinceMs(now, g_napAt) : 0;
  setPanel(true);
  perk(now, 15000);
  g_lastInputAt = now;
  goIdle(now);
  Serial.printf("[wake] %s, slept %lu min\n", why, slept / 60000);

  unsigned long away = g_leftAt ? sinceMs(now, g_leftAt) : slept;
  g_leftAt = 0;
  struct tm t;
  bool morning = timeNow(t) && t.tm_hour >= 5 && t.tm_hour < 12;
  if (g_timeValid && !seenToday()) {
    // The day's first sighting: life.h greets it properly (morning, weather),
    // as soon as it sees you.
  } else if (wasNap && slept > 3 * 3600000UL && morning) {
    startAnim(ANIM_YAWN, 1600, now);
    react(EXPR_DROWSY, 1600, now);
    say(now, 2000, "morning!");
    soundPlay(SND_YAWN, now);
    g_nextGlanceAt = now + 4000; // and then the time
  } else if (away > WELCOME_AFTER_MS) {
    react(EXPR_HAPPY, 1500, now);
    hop(2.5f);
    say(now, 1200, "hi!");
    soundPlay(SND_HI, now);
    ledFlash(now, 1, 0.45f, 0.15f, 1200);
    if (away >= 30 * 60000UL) {
      unsigned long m = away / 60000;
      if (m >= 60) sayLater(now, 1800, "away %luh%02lu", m / 60, m % 60);
      else sayLater(now, 1800, "away %lum", m);
    }
  } else {
    react(EXPR_SURPRISED, 600, now);
  }
  if (g_doneWhileAway) {
    g_doneWhileAway = false;
    g_checkUntil = now + 10000; // Claude finished something while you were gone
  }
}

void stopRinging(unsigned long now) {
  if (!g_qtRinging) return;
  g_qtRinging = false;
  g_msgUntil = 0;
  react(EXPR_HAPPY, 900, now);
}

void gameMode(unsigned long now, bool on) {
  if (on == g_gaming) return;
  g_gaming = on;
  Serial.printf("[game] %s\n", on ? "on" : "off");
  if (on) {
    if (asleep()) return;
    react(EXPR_SLEEPY, 2500, now);
    say(now, 2500, "gaming? i'll nap");
    g_gameNapNow = true;
  } else {
    if (asleep()) wake(now, "game over");
    react(EXPR_HAPPY, 1500, now);
    say(now, 1500, "gg!");
  }
}

void startSulk(unsigned long now) {
  if (g_sulking) return;
  g_sulking = true;
  g_sulkPats = 0;
  addMood(-15, now);
  react(EXPR_SQUINT, 2500, now);
  say(now, 2000, "hmph.");
  Serial.println("[sulk] ignored too long");
}

void pet(unsigned long now) {
  if (g_qtRinging) { stopRinging(now); return; }
  // Patted while asleep in the dark: grumbles and dozes off again. A second
  // pat soon after (it is dozing then, not napping) does wake it.
  if (g_state == ST_NAP && g_dark && sinceMs(now, g_lastGrumbleAt) > 15000) {
    g_lastGrumbleAt = now;
    recordPet(now);
    setPanel(true);
    doze(now);
    react(EXPR_DROWSY, 1600, now);
    say(now, 1500, "mmh...");
    soundPlay(SND_GRUMBLE, now);
    return;
  }
  if (asleep()) wake(now, "pet");
  if (g_sulking) {                       // grudging until the third
    g_lastPetAt = now;
    recordPet(now);
    g_msgUntil = 0;
    if (++g_sulkPats < 3) {
      react(EXPR_SQUINT, 1500, now);
      say(now, 1200, g_sulkPats == 1 ? "hmph." : "...one more.");
      return;
    }
    g_sulking = false;
    g_ignoredMin = 0;
    addMood(12, now);
    react(EXPR_LOVE, 2500, now);
    say(now, 1500, "fine. forgiven.");
    soundPlay(SND_PET, now);
    spawnHearts(8);
    hop(3);
    Serial.println("[sulk] forgiven");
    return;
  }
  g_petRun = (g_lastPetAt && sinceMs(now, g_lastPetAt) < 4000) ? g_petRun + 1 : 1;
  g_lastPetAt = now;
  recordPet(now);
  addMood(8.0f / g_petRun, now);
  perk(now);
  g_msgUntil = g_glanceUntil = g_knobCardUntil = 0; // show the face, not a card
  if (g_state == ST_FOCUS) { // quick and quiet: you're working
    react(EXPR_LOVE, 900, now);
    spawnHearts(1);
    return;
  }
  if (g_petRun >= 6) {       // too many at once: flustered
    react(EXPR_HAPPY, 1800, now);
    say(now, 900, "hehe!");
    soundPlay(SND_FLUSTER, now);
    spawnHearts(8);
    hop(3);
    g_petRun = 0;
    return;
  }
  react(EXPR_LOVE, 1800, now);
  if (g_petRun == 1) soundPlay(SND_PET, now); // once per petting, not per stroke
  if (g_petRun == 1 && random(0, 3) == 0) {    // now and then a word from the laptop's brain
    const char* l = takeLaptopLine(LK_PET, now);
    if (l) sayLater(now, 1800, "%s", l);
  }
  spawnHearts(2 + min(g_petRun, 3));
  hop(1.5f);
}

// ---------------------------------------------------------------- events

void onSpike(unsigned long now) {
  if (g_listening) return;       // you're talking to it
  if (g_state == ST_NAP) return; // one bang does not wake it
  if (g_state == ST_DOZE) { react(EXPR_DROWSY, 1200, now); return; } // peeks, dozes on
  if (g_state == ST_FOCUS) { react(EXPR_SURPRISED, 350, now); return; }
  react(EXPR_SURPRISED, 700, now);
  hop(2.0f);
  ledFlash(now, 1, 1, 1, 350);
  g_wanderX = random(-10, 11);
  g_nextLookAt = now + 900;
}

// "stretch?" answered: by the button, or a wave.
void nudgeDone(unsigned long now) {
  g_sitSince = now;
  addMood(3, now);
  react(EXPR_HAPPY, 1500, now);
  hop(2.5f);
  say(now, 1200, "nice!");
  goIdle(now);
}

// You waved at it (sense_cam.h waveTrack): it answers what's waiting (a ringing
// timer, "stretch?"), or waves back. During focus only a wink, so a wave can't
// break a session.
void onWave(unsigned long now) {
  Serial.println("[cam] wave");
  if (g_listening) return;
  if (g_qtRinging) { stopRinging(now); return; }
  if (asleep()) wake(now, "wave");
  setPanel(true);
  if (g_state == ST_NUDGE) { nudgeDone(now); return; }
  if (g_state == ST_FOCUS) { react(EXPR_WINK, 900, now); return; }
  static const char* HI[] = {"hi!", "hey!", "hello!", "hi there!", "*waves back*", "o/"};
  g_queueN = 0;
  react(EXPR_HAPPY, 1600, now);
  hop(2.5f);
  say(now, 1800, HI[random(0, 6)]);
  addMood(1, now);
}

// The words so far, from the laptop (/api/hearing), on the screen while you talk:
// the end of them, since that's what you just said.
void laptopHearing(const String& text, unsigned long now) {
  if (!g_listening && !(g_askOpen && g_askVoice && !g_askText[0])) return;
  String t = text;
  t.trim();
  if (!cleanLine(t.length() > sizeof(g_hearing) - 1 ? t.substring(t.length() - (sizeof(g_hearing) - 1)) : t,
                 g_hearing, sizeof(g_hearing))) return;
  size_t n = strlen(g_hearing);
  char tail[SCREEN_CHARS + 1];
  if (n <= SCREEN_CHARS) strcpy(tail, g_hearing);
  else { strcpy(tail, "..."); strcat(tail, g_hearing + n - (SCREEN_CHARS - 3)); }
  say(now, g_listening ? 16000 : 30000, "%s", tail);
}

// Hands over its eyes (sense_cam.h coverTrack). Briefly: peekaboo. For a few
// seconds: shh, quiet for an hour; again to undo.
void onPeekaboo(unsigned long now) {
  Serial.println("[cam] peekaboo");
  if (g_listening) return;
  if (g_qtRinging) { stopRinging(now); return; }
  if (asleep()) wake(now, "peekaboo");
  setPanel(true);
  g_queueN = 0;
  react(EXPR_SURPRISED, 500, now);
  hop(3.5f);
  say(now, 1500, random(0, 2) ? "boo!" : "peekaboo!");
  addMood(1, now);
}

void onShh(unsigned long now) {
  Serial.println("[cam] shh");
  if (g_listening) return;
  if (asleep()) wake(now, "shh");
  setPanel(true);
  g_queueN = 0;
  if (mutedNow(now)) {
    g_muteUntil = 0;
    react(EXPR_HAPPY, 1500, now);
    say(now, 1800, "sounds back on");
  } else {
    g_muteUntil = now + 3600000UL;
    react(EXPR_WINK, 1500, now);
    say(now, 2000, "shh... quiet 1h");
  }
}

void onDoubleClap(unsigned long now) {
  if (g_listening) return;
  if (asleep()) { wake(now, "clap"); return; }
  if (g_state == ST_FOCUS) return;
  react(EXPR_HAPPY, 1200, now);
  hop(3.0f);
  say(now, 900, "hi!");
  soundPlay(SND_HI, now);
  ledFlash(now, 1, 0.8f, 0.1f, 700, 2);
  addMood(2, now);
  perk(now);
}

// Claude Code hooks (and anything else) post these to /api/event.
bool claudeEvent(unsigned long now, const String& type, const String& text) {
  bool sleeping = asleep();
  if (type == "waiting" || type == "notification" || type == "attention") {
    g_attention = true;
    g_attentionAt = now;
    if (sleeping) wake(now, "claude waiting");
    perk(now);
    soundPlay(SND_ATTENTION, now);
    if (g_state != ST_FOCUS) { react(EXPR_SURPRISED, 700, now); hop(2.2f); }
  } else if (type == "done" || type == "stop") {
    g_attention = false;
    if (sleeping) { g_doneWhileAway = true; return true; }
    g_checkUntil = now + 6000;
    soundPlay(SND_DONE, now);
    if (g_state != ST_FOCUS) { react(EXPR_HAPPY, 1300, now); hop(2.5f); perk(now, 4000); }
  } else if (type == "clear" || type == "prompt") {
    g_attention = false;
  } else if (type == "commit") {
    if (sleeping) return true;
    startAnim(ANIM_NOM, 900, now);
    react(EXPR_HAPPY, 1200, now);
    addMood(1, now);
  } else if (type == "msg" || type == "hello" || type == "say") {
    if (sleeping) wake(now, "message");
    char clean[21];
    int n = 0;
    for (size_t i = 0; i < text.length() && n < 20; i++) {
      char c = text[i];
      if (c >= 32 && c < 127) clean[n++] = c;
    }
    clean[n] = 0;
    say(now, 3500, "%s", n ? clean : "hi!");
    soundPlay(SND_MSG, now);
    react(EXPR_HAPPY, 3500, now);
    perk(now);
  } else {
    return false;
  }
  Serial.printf("[event] %s\n", type.c_str());
  return true;
}

// ---------------------------------------------------------------- input

// The quick timer: minutes 0 cancels a running one. The label, if any, is
// what it says when it rings (the laptop's brain sets "laundry" and such).
void setQuickTimer(unsigned long now, int minutes, const char* label = nullptr) {
  stopRinging(now);
  if (minutes <= 0) {
    if (g_qtLen) say(now, 1000, "timer off");
    g_qtLen = 0;
    g_qtLabel[0] = 0;
    return;
  }
  g_qtLen = (unsigned long)minutes * MINUTE_MS;
  g_qtUntil = now + g_qtLen;
  strlcpy(g_qtLabel, label ? label : "", sizeof(g_qtLabel));
  say(now, 1200, "timer %d", minutes);
  soundPlay(SND_PET, now);
  ledFlash(now, 1, 0.5f, 0.05f, 800);
  Serial.printf("[timer] %d min\n", minutes);
}

void serviceQuickTimer(unsigned long now) {
  if (g_qtLen && !g_qtRinging && !before(now, g_qtUntil)) {
    g_qtLen = 0;
    g_qtRinging = true;
    g_qtRingAt = now;
    g_qtNextRing = now;
    if (asleep()) wake(now, "timer");
    setPanel(true);
    Serial.println("[timer] ringing");
  }
  if (!g_qtRinging) return;
  if (!before(now, g_qtNextRing)) {
    g_qtNextRing = now + 4000;
    soundPlay(SND_TIMER, now, true);
    say(now, 3600, "%s", g_qtLabel[0] ? g_qtLabel : "timer!");
    react(EXPR_SURPRISED, 600, now);
    hop(2.5f);
    perk(now, 5000);
  }
  if (sinceMs(now, g_qtRingAt) > 30000) stopRinging(now); // nobody's there: give up quietly
}

void handleInput(unsigned long now, ButtonEvent btn, bool knobMoved, bool spun) {
  // Letting go after "hold and turn" sets the quick timer. pollButton() may
  // have taken the release for the start of a press: that is cancelled here.
  if (g_timerSetting && !g_btnDown) {
    g_timerSetting = false;
    g_timerCardUntil = 0;
    g_pressPending = false;
    g_lastInputAt = now;
    setQuickTimer(now, g_timerSetMin);
    return;
  }
  if (btn == BTN_NONE && !knobMoved) return;
  g_lastInputAt = now;
  g_lastPressAt = now;
  if (g_state != ST_NAP) setDim(false);
  if (g_qtRinging) { stopRinging(now); return; }  // any touch silences the timer

  if (asleep()) {
    wake(now, btn != BTN_NONE ? "button" : "knob");
    if (btn == BTN_DOUBLE) pet(now);
    return;
  }

  // Hold the button and turn the knob: the quick timer. From idle, or from the
  // stats pages that the hold itself opens if the knob comes second.
  if (g_btnDown && knobMoved && !spun &&
      (g_timerSetting || g_state == ST_IDLE || g_state == ST_WAITING || g_state == ST_STATS)) {
    if (g_state != ST_IDLE) goIdle(now);
    g_timerSetting = true;
    g_timerSetMin = timerMinutesFromPot();
    g_timerCardUntil = now + 60000;
    g_knobCardUntil = g_msgUntil = g_glanceUntil = 0;
    return;
  }
  if (g_timerSetting) return; // the hold that comes while setting is not a hold
  if (btn == BTN_DOUBLE) { pet(now); return; }
  if (spun) { react(EXPR_DIZZY, 2200, now); g_knobCardUntil = 0; }

  // A press first acknowledges the "!" sign, rather than starting something.
  if (btn == BTN_PRESS && g_attention && g_state != ST_FOCUS) {
    g_attention = false;
    react(EXPR_HAPPY, 600, now);
    return;
  }

  switch (g_state) {
    case ST_IDLE:
    case ST_WAITING:
      if (knobMoved && !spun) {
        g_focusMinutes = focusMinutesFromPot();
        g_knobCardUntil = now + 1500;
        g_msgUntil = 0;
      }
      if (btn == BTN_PRESS) startFocus(now, (unsigned long)g_focusMinutes * MINUTE_MS, g_focusMinutes);
      if (btn == BTN_HOLD) {
        if (g_state == ST_WAITING) goIdle(now);
        else { g_page = 0; g_pageAt = now; enter(ST_STATS, now); }
      }
      break;

    case ST_FOCUS:
      if (btn == BTN_PRESS) g_attention = false;
      if (btn == BTN_PRESS || (knobMoved && !spun)) showRemaining(now); // peek, never changes the timer
      if (btn == BTN_HOLD) cancelFocus(now);
      break;

    case ST_CELEBRATE:
      if (btn == BTN_PRESS) startBreak(now);
      break;

    case ST_BREAK:
      if (knobMoved && !spun) showRemaining(now);
      if (btn == BTN_PRESS) {
        g_breathing = !g_breathing;
        if (g_breathing) {
          startAnim(ANIM_BREATHE, BREATH_PHASE_MS * 4 * BREATH_CYCLES, now);
          say(now, 1000, "breathe");
        } else {
          g_anim = ANIM_NONE;
        }
      }
      if (btn == BTN_HOLD) { say(now, 1200, "break over"); goIdle(now); }
      break;

    case ST_CANCELLED:
      if (btn == BTN_PRESS) goIdle(now);
      break;

    case ST_STATS:
      if (btn == BTN_PRESS || (knobMoved && g_potDir > 0)) g_page = (g_page + 1) % STATS_PAGES;
      else if (knobMoved && g_potDir < 0) g_page = (g_page + STATS_PAGES - 1) % STATS_PAGES;
      g_pageAt = now;
      if (btn == BTN_HOLD) goIdle(now);
      break;

    case ST_NUDGE:
      if (btn == BTN_PRESS) nudgeDone(now);
      if (btn == BTN_HOLD) {
        g_snoozeUntil = now + SIT_SNOOZE_MS;
        say(now, 1000, "later");
        goIdle(now);
      }
      break;

    default:
      break;
  }
}

// ---------------------------------------------------------------- per-tick

void updateDark(unsigned long now) {
  bool was = g_dark;
  // Both sources become a 0-100ish level with their own thresholds.
  bool ldr = USE_LDR && g_ldr >= 0;
  int level = ldr ? (int)(g_ldr / 40.95f) : g_light;
  int darkBelow = ldr ? LDR_DARK_PCT : DARK_LEVEL;
  int lightAbove = ldr ? LDR_LIGHT_PCT : DARK_LEVEL + LIGHT_MARGIN;
  if (simActive(now) && g_simDark >= 0) {
    g_dark = g_simDark == 1;
  } else if (!ldr && (!g_camOk || level < 0)) {
    g_dark = false;
  } else if (!g_dark) {
    // Dark for 15 s before it counts: walking past the lens is not night.
    if (level < darkBelow) { if (!g_darkSince) g_darkSince = now; }
    else g_darkSince = 0;
    if (g_darkSince && sinceMs(now, g_darkSince) > 15000) g_dark = true;
  } else {
    if (level > lightAbove) { if (!g_lightSince) g_lightSince = now; }
    else g_lightSince = 0;
    if (g_lightSince && sinceMs(now, g_lightSince) > 1500) g_dark = false;
  }
  if (g_dark == was) return;
  g_darkSince = g_lightSince = 0;
  Serial.printf("[light] %s (%s %d)\n", g_dark ? "dark" : "light", ldr ? "sensor %" : "camera", level);
  if (g_dark && awakeAndFree()) {
    say(now, 1500, "night!");
    react(EXPR_DROWSY, 1500, now);
    doze(now);
  } else if (!g_dark && asleep()) {
    if (!g_gaming) wake(now, "lights on");
  }
}

void updateSenses(unsigned long now) {
  // Sitting time: a gap in movement longer than SIT_RESET_MS means you got up.
  unsigned long m = g_lastPresenceAt;
  if (m && m != g_seenMotionAt) {
    if (!g_seenMotionAt || m - g_seenMotionAt > SIT_RESET_MS) g_sitSince = m;
    g_seenMotionAt = m;
  }

  // Wake on a real movement that happened after it fell asleep.
  if (asleep() && g_camOk && !g_dark && !g_gaming) {
    unsigned long bm = g_lastBigMotionAt;
    if (bm && sinceMs(now, bm) < 500 && (long)(bm - g_stateAt) > 1500) wake(now, "movement");
  }

  if (g_camOk) {
    static uint32_t s_seenWave = 0;
    uint32_t w = g_waveCount;
    if (w != s_seenWave) { s_seenWave = w; onWave(now); }
    static uint32_t s_seenPeek = 0, s_seenShh = 0;
    w = g_peekCount;
    if (w != s_seenPeek) { s_seenPeek = w; onPeekaboo(now); }
    w = g_shhCount;
    if (w != s_seenShh) { s_seenShh = w; onShh(now); }
  }

  if (g_micOk) {
    uint32_t c = g_spikeCount;
    if (c != g_seenSpike) { g_seenSpike = c; onSpike(now); }
    c = g_clap2Count;
    if (c != g_seenClap2) { g_seenClap2 = c; onDoubleClap(now); }

    // Music: sound most of the time for a few seconds. Speech has more gaps.
    if (g_soundFrac > 0.75f) { if (!g_soundSince) g_soundSince = now; }
    else g_soundSince = 0;
    bool music = g_soundSince && sinceMs(now, g_soundSince) > 4000;
    if (music != g_music) Serial.printf("[mic] music %s\n", music ? "on" : "off");
    g_music = music;

    c = g_beatCount;
    if (c != g_seenBeat) {
      g_seenBeat = c;
      if (g_music && (g_state == ST_IDLE || g_state == ST_BREAK)) hop(1.4f);
    }
  }

  if (g_attention && sinceMs(now, g_attentionAt) > ATTENTION_MAX_MS) g_attention = false;

  // Mood drifts: towards content while it gets petted, towards lonely without.
  if (sinceMs(now, g_moodAt) > 60000) {
    g_moodAt = now;
    float target = (g_lastPetAt && sinceMs(now, g_lastPetAt) < 4 * 3600000UL) ? 65 : 25;
    g_mood += (target - g_mood) * 0.015f;
  }
}

// Too hot inside the head (health.h): say so now and then. Never wakes it for
// this; the dashboard and the LED still show it.
void checkHeat(unsigned long now) {
  if (!g_hot) { g_nextHotAt = 0; return; }
  if (asleep() || before(now, g_nextHotAt) || before(now, g_msgUntil)) return;
  g_nextHotAt = now + HOT_NAG_EVERY_MS;
  say(now, 2500, "too hot!");
  react(EXPR_DIZZY, 2500, now);
  perk(now, 4000);
}

// Little things it does on its own while idle, so it never looks frozen.
void idleLife(unsigned long now) {
  if (before(now, g_nextLifeAt)) return;
  g_nextLifeAt = now + random(15000, 40000);
  if (before(now, g_reactUntil) || before(now, g_msgUntil) || g_attention) return;
  int r = random(0, 100);
  if (lateNight() && r < 40) { startAnim(ANIM_YAWN, 1600, now); return; }
  if (g_mood > 75 && r < 35) { react(EXPR_HAPPY, 900, now); hop(2.2f); return; }
  if (g_mood < 35 && r < 40) { react(EXPR_SAD, 2500, now); g_wanderX = 0; g_wanderY = 3; g_nextLookAt = now + 2500; return; }
  if (r < 45) react(EXPR_CURIOUS, 1800, now);
  else if (r < 60) { // side-eye
    react(EXPR_SQUINT, 1600, now);
    g_wanderX = random(0, 2) ? 14 : -14;
    g_wanderY = 0;
    g_nextLookAt = now + 1600;
  }
  else if (r < 67) react(EXPR_WINK, 600, now);
  else if (r < 80) { blinkNow(now); g_doubleBlink = true; }
}

void tickIdle(unsigned long now) {
  unsigned long sinceInput = sinceMs(now, g_lastInputAt);
  bool busyFace = before(now, g_msgUntil) || before(now, g_reactUntil) || before(now, g_knobCardUntil);

  if (g_gaming && (g_gameNapNow || sinceInput > 60000) && !busyFace) {   // (back) to its game nap
    g_gameNapNow = false;
    doze(now);
    return;
  }
  // Falling asleep: the room went quiet (camera) or nobody touched it (no camera).
  if (!g_attention) {
    bool knows = presenceKnown(now);
    if (knows && !present(now) && sinceInput > AWAY_AFTER_MS) {
      g_leftAt = g_lastPresenceAt ? g_lastPresenceAt : now;
      doze(now);
      return;
    }
    if (!knows && sinceInput > NAP_AFTER_MS) { doze(now); return; }
  }

  // Been sitting a long time without a study session: suggest a stretch.
  if (g_camOk && g_seenMotionAt && present(now) && !g_attention &&
      sinceMs(now, g_sitSince) > SIT_NUDGE_MS && !before(now, g_snoozeUntil) && sinceInput > 5000) {
    startAnim(ANIM_STRETCH, 60000, now);
    g_nextTipAt = now;
    // Snoozed from the start: however the nudge ends (ignored, cancelled from
    // the dashboard), it cannot come straight back. A press resets the clock.
    g_snoozeUntil = now + 15 * 60000UL;
    enter(ST_NUDGE, now);
    return;
  }

  if (lateNight() && present(now) && !before(now, g_nextLateAt) && !busyFace) {
    g_nextLateAt = now + LATE_NUDGE_EVERY_MS;
    startAnim(ANIM_YAWN, 1600, now);
    say(now, 3000, "bedtime?");
    return;
  }

  if (g_mood < 35 && !before(now, g_nextLonelyAt) && !busyFace && present(now)) {
    if (g_nextLonelyAt) { react(EXPR_SAD, 2500, now); say(now, 2000, "pet me?"); }
    g_nextLonelyAt = now + 20 * 60000UL;
    return;
  }

  // The clock: a glance every minute or so, and on the hour with a hop.
  struct tm t;
  if (timeNow(t) && !busyFace && !g_attention && present(now)) {
    bool chime = t.tm_min == 0 && t.tm_hour != g_lastChimeHour;
    if (chime || !before(now, g_nextGlanceAt)) {
      g_lastChimeHour = t.tm_hour;
      g_glanceUntil = now + 3500;
      g_nextGlanceAt = now + random(50000, 80000);
      blinkNow(now);
      if (chime) {
        hop(2);
        ledFlash(now, 1, 0.9f, 0.7f, 1200);
        if (t.tm_hour >= 9 && t.tm_hour <= 21) soundPlay(SND_CHIME, now);
      }
      return;
    }
  }

  if (g_music && !before(now, g_nextNoteAt)) {
    spawnNote();
    g_nextNoteAt = now + random(1200, 2600);
  }
  idleLife(now);
}

// Talking to it: hold the touch pad and talk, let go when you're done. Or Talk
// on the dashboard (/api/listen), which stops by itself after a pause. The mic
// task records (sense_mic.h); the laptop turns it into words and answers.
const unsigned long LISTEN_HOLD_MS = 700;     // a pat is shorter than this
static bool s_listenAuto = false;
static unsigned long s_listenAt = 0, s_touchHeldAt = 0, s_touchGoneAt = 0;
static bool s_holdUsed = false;

bool listenStart(unsigned long now, bool autoStop) {
  if (!g_micOk || !g_recBuf || g_listening || g_askOpen) return false;
  if (asleep()) wake(now, "listen");
  setPanel(true);
  g_queueN = 0;
  if (!g_set.brain || !brainConnected(now)) {
    react(EXPR_SAD, 1800, now);
    say(now, 2000, g_set.brain ? "brain's away" : "brain's off");
    return false;
  }
  g_recN = 0;
  g_recVoiceAt = 0;
  g_recReady = false;
  s_listenAuto = autoStop;
  s_listenAt = now;
  s_touchGoneAt = 0;
  g_hearing[0] = 0;
  g_listenSeq++;
  g_listening = true;
  lineSend("listen %lu", (unsigned long)g_listenSeq);
  react(EXPR_CURIOUS, 16000, now);
  perk(now, 16000);
  say(now, 16000, "listening...");
  ledFlash(now, 0.2f, 0.5f, 1, 300);
  return true;
}

void listenEnd(unsigned long now, bool keep) {
  if (!g_listening) return;
  g_listening = false;
  g_queueN = 0;
  lineSend("stop %lu", (unsigned long)g_listenSeq);
  // Less than half a second, or nothing louder than the room: nothing said. With
  // the laptop's mic, the laptop judges that (the buddy may be across the room).
  if (keep && (g_recVoiceAt || g_micLaptop) && g_recN > REC_RATE / 2) {
    recFinish();
    g_recSeq++;
    g_recReady = true;
    laptopAskVoice(now);       // brain.h's ask handling shows "hmm..." from here
  } else {
    react(EXPR_NORMAL, 1200, now);
    say(now, 1500, "hm? didn't hear");
  }
}

void listenUpdate(unsigned long now) {
  if (g_touched) {
    if (!s_touchHeldAt) s_touchHeldAt = now;
    s_touchGoneAt = 0;
  } else {
    // A pat is a touch let go before it became a listen. Counted on letting go, so
    // holding the pad to talk isn't also a pat (it was, when pats fired on touch).
    if (s_touchHeldAt && !s_holdUsed && sinceMs(now, s_touchHeldAt) <= LISTEN_HOLD_MS) {
      Serial.println("[touch] pat");
      pet(now);
    }
    s_touchHeldAt = 0;
    s_holdUsed = false;
    if (!s_touchGoneAt) s_touchGoneAt = now;
  }
  if (!g_listening && !s_holdUsed && s_touchHeldAt && sinceMs(now, s_touchHeldAt) > LISTEN_HOLD_MS) {
    s_holdUsed = true;          // one try per hold
    listenStart(now, false);
  }
  if (!g_listening) return;
  unsigned long len = sinceMs(now, s_listenAt);
  if (g_recN >= REC_MAX) listenEnd(now, true);
  else if (!s_listenAuto && s_touchGoneAt && sinceMs(now, s_touchGoneAt) > 250) listenEnd(now, true);  // let go
  else if (s_listenAuto && g_recVoiceAt && sinceMs(now, g_recVoiceAt) > 1300) listenEnd(now, true);  // a pause
  else if (s_listenAuto && !g_recVoiceAt && len > 6000) listenEnd(now, false);                       // said nothing
}

void tick(unsigned long now) {
  if (g_gaming && g_brainSeenAt && sinceMs(now, g_brainSeenAt) > 600000UL) gameMode(now, false);  // the laptop's gone
  updateDark(now);
  updateSenses(now);
  checkHeat(now);
  serviceQuickTimer(now);

  // Talking to it from the dashboard: the laptop's brain answers (laptop.h).
  listenUpdate(now);
  if (g_askNew) {
    g_askNew = false;
    if (asleep()) wake(now, "asked");
    g_queueN = 0;
    if (!g_set.brain || !brainConnected(now)) {
      g_askOpen = false;
      react(EXPR_SAD, 1800, now);
      say(now, 2000, g_set.brain ? "brain's away" : "brain's off");
    } else {
      react(EXPR_CURIOUS, 60000, now);
      say(now, 60000, "hmm...");
      perk(now, 60000);
    }
  }
  if (g_replyNew) {
    g_replyNew = false;
    if (asleep()) wake(now, "told");   // a question woke it already; a told dream may not have
    g_queueN = 0;
    react(EXPR_HAPPY, 3000, now);
    hop(2);
    g_sayPrivate = g_replyPrivate;
    g_replyPrivate = false;
    sayLong(now, g_replyScreen[0] ? g_replyScreen : g_replyText);
    g_sayPrivate = false;
    soundPlay(SND_MSG, now);
  }
  // A minute: loading the model takes ~15 s, then it may act (a timer, a
  // focus session) before it answers.
  // "What's this?" (sense_cam.h): show me, hold still, then a white flash once it's taken.
  static int s_snapShown = SNAP_NONE;
  if (g_snapState != s_snapShown) {
    if (g_snapState == SNAP_WAIT) {
      if (asleep()) wake(now, "photo");
      setPanel(true);
      g_queueN = 0;
      react(EXPR_CURIOUS, 3500, now);
      say(now, 1600, "show me!");
      sayLater(now, 1800, "hold still...");
      perk(now, 3500);
    } else if (g_snapState == SNAP_READY) {
      ledFlash(now, 1, 1, 1, 400);
      hop(2);
      react(EXPR_CURIOUS, 30000, now);
      g_queueN = 0;
      say(now, 30000, "hmm...");
    } else if (g_snapState == SNAP_FAILED) {
      react(EXPR_SAD, 1500, now);
      say(now, 1800, "can't see...");
    }
    s_snapShown = g_snapState;
  }
  if (g_askOpen && sinceMs(now, g_askAt) > 60000) {
    g_askOpen = false;
    react(EXPR_SAD, 1500, now);
    say(now, 1800, "lost my thought");
  }

  if (g_queueN && !before(now, g_msgUntil)) {
    g_sayPrivate = g_queuePrivate[0];
    say(now, g_queueMs[0], "%s", g_queue[0]);
    g_sayPrivate = false;
    for (int i = 1; i < g_queueN; i++) {
      strcpy(g_queue[i - 1], g_queue[i]);
      g_queueMs[i - 1] = g_queueMs[i];
      g_queuePrivate[i - 1] = g_queuePrivate[i];
    }
    g_queueN--;
  }

  unsigned long inState = sinceMs(now, g_stateAt);
  unsigned long sinceInput = sinceMs(now, g_lastInputAt);
  bool lit = before(now, g_perkUntil) || g_attention;

  switch (g_state) {
    case ST_IDLE:
      setDim(sinceInput > DIM_AFTER_MS && !lit);
      tickIdle(now);
      break;

    case ST_FOCUS:
      setDim(sinceInput > FOCUS_DIM_AFTER_MS && !before(now, g_perkUntil));
      if (remainingMs(now) == 0) finishFocus(now);
      break;

    case ST_CELEBRATE:
      if (inState > 6000) startBreak(now);
      break;

    case ST_BREAK:
      setDim(sinceInput > DIM_AFTER_MS && !lit && !g_breathing);
      if (g_breathing && !before(now, g_animUntil)) {
        g_breathing = false;
        react(EXPR_HAPPY, 1500, now);
        say(now, 1500, "nice.");
      }
      if (!g_breathing && !before(now, g_nextTipAt)) {
        g_nextTipAt = now + BREAK_TIP_EVERY_MS;
        switch (g_tipIdx++ % 4) {
          case 0: say(now, 2500, "stretch!"); startAnim(ANIM_STRETCH, 6000, now); break;
          case 1: say(now, 2500, "water?"); g_wanderX = 0; g_wanderY = -4; g_nextLookAt = now + 5000; break;
          case 2: say(now, 2500, "look away"); react(EXPR_SQUINT, 3000, now); g_wanderX = 15; g_nextLookAt = now + 5500; break;
          case 3: say(now, 2500, "press: breathe"); break;
        }
      }
      if (g_music && !before(now, g_nextNoteAt)) { spawnNote(); g_nextNoteAt = now + random(1200, 2600); }
      if (remainingMs(now) == 0) endBreak(now);
      break;

    case ST_WAITING:
      setDim(sinceInput > DIM_AFTER_MS && !lit);
      if (!before(now, g_nextTipAt)) { say(now, 1500, "again?"); g_nextTipAt = now + 5000; }
      if (inState > WAITING_GIVE_UP_MS) goIdle(now);
      break;

    case ST_CANCELLED:
      if (inState > 2500) goIdle(now);
      break;

    case ST_STATS:
      if (sinceMs(now, g_pageAt) > 4000) {
        g_pageAt = now;
        if (++g_page >= STATS_PAGES) goIdle(now);
      }
      if (inState > 60000) goIdle(now);
      break;

    case ST_NUDGE:
      if (!before(now, g_nextTipAt)) { say(now, 2500, "stretch?"); g_nextTipAt = now + 6000; }
      if (inState > 60000) goIdle(now);
      break;

    case ST_DOZE:
      setDim(true);
      if (!before(now, g_nextNoteAt)) { spawnZ(); g_nextNoteAt = now + 1600; }
      if (inState > (g_dark ? 4000UL : (unsigned long)SLEEPY_BEFORE_NAP_MS)) napNow(now);
      break;

    case ST_NAP:
      break;
  }
}
