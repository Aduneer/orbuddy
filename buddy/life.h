// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// What makes it feel alive beyond the timer:
//   scenes     little acts it plays on its own while you're there:
//              teleporting, chasing a fly, nodding off, peeking in from the edge,
//              whistling, sneezing. Any input ends one at once.
//   noticing   the day's first greeting (with the weather), leaning in close,
//              peekaboo with a hand over the light sensor, getting bored.
//   rhythm     lunch, water, the evening summary, eye breaks during focus.
// After brain.h, whose state and helpers it uses; face.h draws the scenes.

// ---------------------------------------------------------------- scenes

enum Scene : uint8_t { SC_NONE, SC_TELEPORT, SC_FLY, SC_NODOFF, SC_PEEK, SC_WHISTLE, SC_SNEEZE, SC_COUNT };
static const char* SCENE_NAME[] = {"none", "teleport", "fly", "nodoff", "peek", "whistle", "sneeze"};
static const unsigned long SCENE_LEN[] = {0, 4200, 9000, 6500, 7000, 3400, 3000};
static const uint8_t SCENE_WEIGHT[] = {0, 3, 3, 2, 2, 2, 1};

Scene g_scene = SC_NONE, g_lastScene = SC_NONE;
unsigned long g_sceneAt = 0, g_nextSceneAt = 120000, g_sceneInputAt = 0, g_scenePetAt = 0;
bool g_sceneHide = false;           // eyes off the screen (mid-teleport, peeking)
int g_sceneBits = 0;                // its coin tosses, shared with the pet: 1 which side, 2 the fly is caught
int g_sceneStep = 0;                // the beats that have run, so one-shot actions fire once
float g_tpX = 0, g_tpY = 0;         // where the teleport landed
float g_flyX = 0, g_flyY = 0, g_flyVX = 0, g_flyVY = 0;
bool g_flyGone = false, g_flyCaught = false;

unsigned long g_eyeBreakUntil = 0;  // a 20-20-20 eye break is running (lights.h glows cyan)

static bool beat(int step) {
  if (g_sceneStep >= step) return false;
  g_sceneStep = step;
  return true;
}

static float ease(float x) { x = constrain(x, 0.0f, 1.0f); return x * x * (3 - 2 * x); }

static void sparksAtEyes(int n) {
  int cx = 64 + (int)g_cur.dx, cy = 15 + (int)g_cur.dy;
  spawnFirework(cx - EYE_SPACING, cy, n);
  spawnFirework(cx + EYE_SPACING, cy, n);
}

void endScene(unsigned long now) {
  if (g_scene == SC_NONE) return;
  g_scene = SC_NONE;
  g_sceneHide = false;
  g_wanderX = g_wanderY = 0;
  g_nextLookAt = now + 1500;
  bool bored = sinceMs(now, g_lastInputAt) > BORED_AFTER_MS;
  g_nextSceneAt = now + (bored ? random(SCENE_MIN_MS / 2, SCENE_MAX_MS / 2) : random(SCENE_MIN_MS, SCENE_MAX_MS));
}

// Scenes it starts on its own play silently unless "set scenesound on": a
// sudden "vwoop" out of nowhere startles. One you ask for ("scene fly", the
// dashboard) has its sounds.
static bool s_sceneByHand = false;
void sceneSound(const Note* snd, unsigned long now) {
  if (g_set.sceneSounds || s_sceneByHand) soundPlay(snd, now);
}

// bits: from the pet, which has started the same one; -1 for our own, which it hears of.
void startScene(Scene s, unsigned long now, bool byHand = false, int bits = -1) {
  s_sceneByHand = byHand;
  bool canWhistle = (g_set.sceneSounds || byHand) && !quietNow() && !mutedNow(now) && g_volume > 0;
  if (s == SC_WHISTLE && !canWhistle && bits < 0) s = SC_TELEPORT; // a silent whistle is just a face
  if (bits < 0) {
    bits = random(0, 2) + (random(0, 10) < 6 ? 2 : 0);
    lineSend("scene %s %d %d", SCENE_NAME[s], byHand, bits);
  }
  g_sceneBits = bits;
  g_scene = s;
  g_lastScene = s;
  g_sceneAt = now;
  g_sceneStep = 0;
  g_sceneInputAt = g_lastInputAt;
  g_scenePetAt = g_lastPetAt;
  g_sceneHide = false;
  g_msgUntil = g_glanceUntil = g_knobCardUntil = g_reactUntil = 0;
  Serial.printf("[scene] %s\n", SCENE_NAME[s]);
}

static Scene pickScene() {
  if (lateNight() && random(0, 2)) return SC_NODOFF;
  int total = 0;
  for (int i = 1; i < SC_COUNT; i++) if (i != g_lastScene) total += SCENE_WEIGHT[i];
  int r = random(0, total);
  for (int i = 1; i < SC_COUNT; i++) {
    if (i == g_lastScene) continue;
    if ((r -= SCENE_WEIGHT[i]) < 0) return (Scene)i;
  }
  return SC_TELEPORT;
}

// Called by face.h every frame while a scene runs, in place of the usual
// expression and gaze. Returns false once the scene is over (or interrupted).
bool sceneFrame(unsigned long now) {
  if (g_scene == SC_NONE) return false;
  unsigned long t = sinceMs(now, g_sceneAt);
  bool interrupted = g_state != ST_IDLE || g_attention || g_qtRinging || g_timerSetting ||
                     g_lastInputAt != g_sceneInputAt || g_lastPetAt != g_scenePetAt || before(now, g_msgUntil);
  if (interrupted || t >= SCENE_LEN[g_scene]) { endScene(now); return false; }
  g_sceneHide = false;
  selfLight(now, 800);   // eyes vanishing, sparks, flashes: all its own light

  switch (g_scene) {
    case SC_TELEPORT:
      // Squint, burst, gone; pop up somewhere else, look around; and back.
      if (t < 350) {
        setExpr(EXPR_SQUINT);
        if (beat(1)) { sparksAtEyes(7); sceneSound(SND_VWOOP, now); ledFlash(now, 0.6f, 0.1f, 1, 900); }
        lookAt(g_cur.dx, g_cur.dy);
      } else if (t < 900) {
        g_sceneHide = true;
      } else if (t < 2600) {
        if (beat(2)) {
          g_tpX = (g_sceneBits & 1 ? 1 : -1) * random(16, 27);
          g_tpY = random(-3, 4);
          g_cur.dx = g_tpX; g_cur.dy = g_tpY;
          g_cur.w = 6; g_cur.h = 4;               // pops up small and grows into place
          sparksAtEyes(6);
          ledFlash(now, 0.6f, 0.1f, 1, 600);
        }
        setExpr(t < 1300 ? EXPR_SURPRISED : EXPR_CURIOUS);
        lookAt(g_tpX + 4 * sinf(t * 0.004f), g_tpY);
      } else if (t < 2750) {
        setExpr(EXPR_SQUINT);
        if (beat(3)) { sparksAtEyes(7); sceneSound(SND_VWOOP_BACK, now); ledFlash(now, 0.6f, 0.1f, 1, 900); }
        lookAt(g_tpX, g_tpY);
      } else if (t < 3150) {
        g_sceneHide = true;
      } else {
        if (beat(4)) { g_cur.dx = 0; g_cur.dy = 0; g_cur.w = 6; g_cur.h = 4; sparksAtEyes(6); }
        setExpr(EXPR_HAPPY);
        lookAt(0, 0);
      }
      break;

    case SC_FLY: {
      // A fly wanders in and buzzes about; the eyes follow it, then either
      // catch it (nom) or watch it get away.
      if (beat(1)) {
        bool left = g_sceneBits & 1;
        g_flyX = left ? -3 : 131;
        g_flyY = random(5, 27);
        g_flyVX = (left ? 1 : -1) * frand(0.8f, 1.3f);
        g_flyVY = frand(-0.4f, 0.4f);
        g_flyGone = false;
        g_flyCaught = g_sceneBits & 2;
      }
      if (!g_flyGone) {
        if (t < 6500) {
          g_flyVX += frand(-0.22f, 0.22f);
          g_flyVY += frand(-0.18f, 0.18f);
          if (t > 1500) {                     // once in, it stays on the screen
            if (g_flyX < 4) g_flyVX = fabsf(g_flyVX);
            if (g_flyX > 123) g_flyVX = -fabsf(g_flyVX);
          }
          if (g_flyY < 3) g_flyVY = fabsf(g_flyVY);
          if (g_flyY > 28) g_flyVY = -fabsf(g_flyVY);
        } else if (g_flyCaught) {             // drifts down between the eyes...
          g_flyVX += ((64 + g_cur.dx) - g_flyX) * 0.02f;
          g_flyVY += (22 - g_flyY) * 0.02f;
          g_flyVX *= 0.85f; g_flyVY *= 0.85f;
        } else {                              // ...or gets away
          g_flyVX = g_flyX < 64 ? -2.5f : 2.5f;
          g_flyVY = -0.6f;
        }
        float sp = sqrtf(g_flyVX * g_flyVX + g_flyVY * g_flyVY);
        if (sp > 1.8f && t < 6500) { g_flyVX *= 1.8f / sp; g_flyVY *= 1.8f / sp; }
        g_flyX += g_flyVX;
        g_flyY += g_flyVY;
      }
      if (g_flyCaught && t >= 7400 && beat(2)) {
        g_flyGone = true;
        startAnim(ANIM_NOM, 900, now);
        sceneSound(SND_PET, now);
        ledFlash(now, 0.2f, 1, 0.2f, 700);
        spawnHearts(2);
      }
      if (!g_flyCaught && t >= 7600) g_flyGone = true;
      if (g_flyGone) {
        setExpr(g_flyCaught ? EXPR_HAPPY : EXPR_SAD);
        lookAt(0, g_flyCaught ? 0 : 2);
      } else {
        setExpr(t < 2500 ? EXPR_CURIOUS : EXPR_FOCUS);
        lookAt(constrain((g_flyX - 64) * 0.3f, -19.0f, 19.0f), constrain((g_flyY - 16) * 0.35f, -5.0f, 5.0f));
      }
      break;
    }

    case SC_NODOFF:
      // Heavier and heavier lids, a few z's, then a jolt: "I wasn't sleeping."
      if (t < 2500) {
        setExpr(EXPR_DROWSY);
        lookAt(0, 3 * ease(t / 2500.0f));
        if (t > 1200 && beat(1)) spawnZ();
      } else if (t < 4300) {
        setExpr(EXPR_SLEEPY);
        lookAt(0, 5);
        if (beat(2)) spawnZ();
        if (t > 3400 && beat(3)) spawnZ();
      } else if (t < 5000) {
        if (beat(4)) { hop(3.5f); sceneSound(SND_WOW, now); ledFlash(now, 1, 0.9f, 0.2f, 500); clearParticles(); }
        setExpr(EXPR_SURPRISED);
        lookAt(0, -2);
      } else {
        if (beat(5)) g_tpX = g_sceneBits & 1 ? 12 : -12;   // side-eye, one way or the other
        setExpr(EXPR_SQUINT);
        lookAt(g_tpX, 0);
      }
      break;

    case SC_PEEK:
      // Slides off to the right, gone, then peeks in from the left edge.
      if (t < 900) {
        setExpr(EXPR_NORMAL);
        lookAt(100 * ease(t / 900.0f), 0);
      } else if (t < 2600) {
        g_sceneHide = true;
        lookAt(100, 0);
      } else if (t < 5200) {
        if (beat(1)) { g_cur.dx = -95; lookAt(-95, 0); }
        setExpr(EXPR_CURIOUS);
        lookAt(-95 + 43 * ease((t - 2600) / 2000.0f), 0);
        if (t > 4600 && beat(2)) blinkNow(now);
      } else {
        if (beat(3)) { hop(2.5f); sceneSound(SND_BOO, now); ledFlash(now, 1, 0.3f, 0.8f, 800); }
        setExpr(EXPR_HAPPY);
        lookAt(0, 0);
      }
      break;

    case SC_WHISTLE:
      // Happy eyes bobbing along to a tune; lights.h colours the LED by pitch.
      if (beat(1)) sceneSound(SND_WHISTLE, now);
      setExpr(EXPR_HAPPY);
      lookAt(0, -1.5f * fabsf(sinf(t * 0.008f)));
      if ((int)(t / 550) + 2 > g_sceneStep && t < 2200) { g_sceneStep = t / 550 + 2; spawnNote(); }
      break;

    case SC_SNEEZE:
      // Ah... ah... choo! (the sound's "choo" lands at ~640 ms)
      if (beat(1)) sceneSound(SND_SNEEZE, now);
      if (t < 640) {
        setExpr(t < 200 ? EXPR_NORMAL : EXPR_SQUINT);
        lookAt(0, -1);
      } else if (t < 1500) {
        if (beat(2)) { hop(4); spawnFirework(64, 26, 14); ledFlash(now, 1, 1, 1, 400); }
        setExpr(EXPR_DIZZY);
        lookAt(0, 1);
      } else {
        setExpr(EXPR_HAPPY);
        lookAt(0, 0);
      }
      break;

    default:
      break;
  }
  return true;
}

// Extra things a scene draws on top of the eyes.
void sceneDraw(unsigned long now) {
  if (g_scene == SC_FLY && !g_flyGone) {
    int x = (int)g_flyX, y = (int)g_flyY;
    display.fillRect(x, y, 2, 2, SSD1306_WHITE);
    if ((now / 40) % 2) { display.drawPixel(x - 1, y - 1, SSD1306_WHITE); display.drawPixel(x + 2, y - 1, SSD1306_WHITE); }
    else { display.drawPixel(x - 1, y, SSD1306_WHITE); display.drawPixel(x + 2, y, SSD1306_WHITE); }
  }
}

// ---------------------------------------------------------------- noticing you

unsigned long g_nextBoredAt = 0;
static unsigned long s_leanSeen = 0, s_leanAt = 0;
static float s_ldrRef = -1;
static bool s_covered = false;
static unsigned long s_coveredAt = 0, s_peekCheckAt = 0;

static bool faceFree(unsigned long now) {
  return g_state == ST_IDLE && g_scene == SC_NONE && !g_attention && !g_qtRinging && !g_timerSetting &&
         !before(now, g_msgUntil) && !before(now, g_reactUntil) && !before(now, g_knobCardUntil) &&
         !before(now, g_summaryUntil) && !talking(now);
}

void greetDay(unsigned long now) {
  struct tm t;
  if (!timeNow(t)) return;
  const char* fresh = takeLaptopLine(LK_GREET, now);   // a line from the laptop's brain, if any
  if (fresh) {
    say(now, 2200, "%s", fresh);
    if (t.tm_hour < 10) startAnim(ANIM_YAWN, 1600, now);
    soundPlay(SND_HI, now);
  } else if (t.tm_hour < 12) {
    say(now, 1800, "morning!");
    if (t.tm_hour < 10) startAnim(ANIM_YAWN, 1600, now);
    soundPlay(t.tm_hour < 10 ? SND_YAWN : SND_HI, now);
  } else {
    say(now, 1500, t.tm_hour < 18 ? "hi!" : "evening!");
    soundPlay(SND_HI, now);
  }
  react(EXPR_HAPPY, 2000, now);
  hop(2.5f);
  ledFlash(now, 1, 0.55f, 0.2f, 1800);
  if (g_wxOk) {
    sayLater(now, 2200, "%d\xF8 %s", (int)lroundf(g_wxTemp), wxWord(g_wxCode));
    if (g_wxRain >= 60) sayLater(now, 1800, "umbrella!");
  }
  if (t.tm_hour < 14) sayLater(now, 1800, "goal: %d", g_goal);
  Serial.println("[life] first sighting today");
}

// A hand over the light sensor: "huh?"; taken away within 15 s: "boo!".
static void peekaboo(unsigned long now) {
  if (!USE_LDR || g_ldr < 0 || before(now, s_peekCheckAt)) return;
  s_peekCheckAt = now + 200;   // the photoresistor's own rate
  if (s_ldrRef < 0) s_ldrRef = g_ldr;
  if (!s_covered) {
    if (s_ldrRef > LDR_PEEK_MIN && g_ldr < s_ldrRef * 0.4f && faceFree(now) && !g_dark) {
      s_covered = true;
      s_coveredAt = now;
      react(EXPR_CURIOUS, 15000, now);
      say(now, 1200, "huh?");
      g_wanderX = random(-12, 13);
    } else {
      s_ldrRef += (g_ldr - s_ldrRef) * 0.02f;  // ~10 s: follows the room, not a hand
    }
    return;
  }
  if (g_ldr > s_ldrRef * 0.7f) {
    s_covered = false;
    if (sinceMs(now, s_coveredAt) < 15000 && g_state == ST_IDLE) {
      react(EXPR_HAPPY, 1500, now);
      hop(3.5f);
      say(now, 1000, "boo!");
      soundPlay(SND_BOO, now);
      ledFlash(now, 1, 1, 1, 900, -1);
      addMood(1, now);
    }
  } else if (sinceMs(now, s_coveredAt) > 15000) {
    s_covered = false;          // not a hand after all (lights off): the new level is the room
    s_ldrRef = g_ldr;
    g_reactUntil = 0;
  }
}

static void noticeYou(unsigned long now) {
  // The day's first sighting.
  if (g_timeValid && (g_state == ST_IDLE || g_state == ST_WAITING || g_state == ST_FOCUS) && present(now) &&
      (!g_camOk || (g_lastPresenceAt && sinceMs(now, g_lastPresenceAt) < 60000)) && !before(now, g_msgUntil) &&
      markSeenToday()) {
    greetDay(now);
    return;
  }

  // Leaning in close (or standing up right in front of it): a big movement.
  unsigned long m = g_lastMotionAt;
  if (g_camOk && m != s_leanSeen) {
    s_leanSeen = m;
    if (g_motionCells >= LEAN_CELLS && faceFree(now) && sinceMs(now, s_leanAt) > 120000) {
      s_leanAt = now;
      react(EXPR_SURPRISED, 800, now);
      hop(1.5f);
      ledFlash(now, 0.8f, 0.8f, 1, 500);
    }
  }

  peekaboo(now);

  // Ignored for hours while you're right there.
  if (present(now) && faceFree(now) && sinceMs(now, g_lastInputAt) > BORED_AFTER_MS &&
      (!g_lastPetAt || sinceMs(now, g_lastPetAt) > BORED_AFTER_MS) && !before(now, g_nextBoredAt)) {
    g_nextBoredAt = now + 30 * 60000UL;
    react(EXPR_SAD, 2500, now);
    say(now, 1800, "bored...");
    if (before(now, g_nextSceneAt)) g_nextSceneAt = now + 60000;
  }
}

// ---------------------------------------------------------------- day rhythm

static int s_lunchDay = 0, s_summaryDay = 0;
static unsigned long s_summaryAt = 0;
static unsigned long s_eyeSession = 0;
static int s_eyeBreaks = 0;

void showSummary(unsigned long now) {
  g_summaryUntil = now + 8000;
  g_msgUntil = g_glanceUntil = g_knobCardUntil = 0;
  perk(now, 9000);
  ledFlash(now, 1, 0.5f, 0.15f, 2500);
}

static void rhythm(unsigned long now) {
  struct tm t;
  bool clock = timeNow(t);
  int today = todayNum();
  bool here = present(now) && !asleep();

  // Lunch, once a day between 12:30 and 14:00.
  if (clock && g_set.lunch && here && faceFree(now) && s_lunchDay != today &&
      ((t.tm_hour == 12 && t.tm_min >= 30) || t.tm_hour == 13)) {
    s_lunchDay = today;
    say(now, 2000, "lunch?");
    startAnim(ANIM_NOM, 900, now);
    soundPlay(SND_REMIND, now);
    ledFlash(now, 1, 0.55f, 0.1f, 1500, 2);
    return;
  }

  // Water, after WATER_EVERY_MIN minutes at the desk (counted in history.h).
  if (g_set.water && here && faceFree(now) && g_waterMin >= WATER_EVERY_MIN) {
    g_waterMin = 0;
    say(now, 2000, "water?");
    g_wanderX = 0; g_wanderY = -4; g_nextLookAt = now + 3000;
    soundPlay(SND_REMIND, now);
    ledFlash(now, 0.1f, 0.5f, 1, 1500, 2);
    return;
  }

  // The evening summary, once.
  if (clock && g_set.evening && here && faceFree(now) && s_summaryDay != today &&
      t.tm_hour >= EVENING_HOUR) {
    s_summaryDay = today;
    react(EXPR_HAPPY, 1500, now);
    const char* l = takeLaptopLine(LK_EVENING, now);
    say(now, l ? 2200 : 1500, "%s", l ? l : "nice day!");
    soundPlay(SND_CHIME, now);
    s_summaryAt = now + 1600;       // the card follows the message
    return;
  }

  // Eye breaks: every 20 minutes into a focus session of 25+ minutes, look at
  // something far away for 20 seconds (the 20-20-20 rule).
  if (g_state == ST_FOCUS && g_set.eyeBreaks && g_phaseLenMs >= 25 * MINUTE_MS) {
    if (s_eyeSession != g_stateAt) { s_eyeSession = g_stateAt; s_eyeBreaks = 0; }
    int n = sinceMs(now, g_stateAt) / (20 * MINUTE_MS);
    if (n > s_eyeBreaks && remainingMs(now) > 2 * MINUTE_MS) {
      s_eyeBreaks = n;
      g_eyeBreakUntil = now + 20000;
      say(now, 2500, "look far 20s");
      soundPlay(SND_REMIND, now);
      perk(now, 3000);
    }
  }
  if (g_eyeBreakUntil && !before(now, g_eyeBreakUntil)) {
    g_eyeBreakUntil = 0;
    if (g_state == ST_FOCUS) { say(now, 900, "ok!"); react(EXPR_HAPPY, 900, now); }
  }
}

// What the pet on the laptop's screen asked for (laptop.h). A scene of its own only plays
// here when one of ours could; one you asked for also wakes it, but never ends a session.
static void lineAsks(unsigned long now, bool canScene) {
  if (g_askExpr >= 0) {
    if (g_state == ST_IDLE && g_scene == SC_NONE) {
      g_fromLine = true;
      react((Expr)g_askExpr, g_askExprMs, now);
      if (g_askExpr == EXPR_HAPPY) hop(2.5f);
      g_fromLine = false;
    }
    g_askExpr = -1;
  }
  if (!g_askScene[0]) return;
  for (int i = 1; i < SC_COUNT; i++) {
    if (strcmp(g_askScene, SCENE_NAME[i])) continue;
    if (g_askSceneHand && asleep()) wake(now, "the pet");
    if (g_askSceneHand ? g_state == ST_IDLE : canScene) {
      startScene((Scene)i, now, g_askSceneHand, g_askSceneBits);
      g_sceneInputAt = g_lastInputAt;
    }
  }
  g_askScene[0] = 0;
}

// Per loop, after tick().
void lifeTick(unsigned long now) {
  noticeYou(now);
  rhythm(now);
  if (s_summaryAt && !before(now, s_summaryAt)) { s_summaryAt = 0; showSummary(now); }

  bool canScene = g_set.scenes && g_scene == SC_NONE && g_state == ST_IDLE && present(now) && !g_dark &&
                  !g_music && g_panelOn && faceFree(now) && g_anim == ANIM_NONE && !before(now, g_glanceUntil) &&
                  sinceMs(now, g_lastInputAt) > 20000 && !g_sulking;
  lineAsks(now, canScene);
  if (canScene && g_scene == SC_NONE && !before(now, g_nextSceneAt)) startScene(pickScene(), now);

  // Now and then a remark of its own, if the laptop's brain sent some.
  static unsigned long s_nextRemarkAt = 10 * 60000UL;
  bool canTalk = g_scene == SC_NONE && g_state == ST_IDLE && present(now) && !g_dark && g_panelOn &&
                 faceFree(now) && g_anim == ANIM_NONE && sinceMs(now, g_lastInputAt) > 20000 && !g_sulking;
  if (canTalk && !before(now, s_nextRemarkAt)) {
    s_nextRemarkAt = now + random(8, 16) * 60000UL;
    const char* l = takeLaptopLine(LK_IDLE, now);
    if (l) {
      react(random(0, 2) ? EXPR_CURIOUS : EXPR_HAPPY, 2500, now);
      say(now, max(2000UL, 700UL + 90UL * strlen(l)), "%s", l);
    }
  }
}
