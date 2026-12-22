// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// Drawing a frame: the face (eyes, animations, gaze, overlays) or whichever
// card is up. After life.h, so scenes and the quick timer can take part.

// ---------------------------------------------------------------- drawing

float breathScale(unsigned long t) {
  int phase = (t / BREATH_PHASE_MS) % 4;
  float f = (t % BREATH_PHASE_MS) / (float)BREATH_PHASE_MS;
  float e = 0.5f - 0.5f * cosf(PI * f);
  switch (phase) {
    case 0:  return 0.55f + 0.5f * e;   // in
    case 1:  return 1.05f;              // hold
    case 2:  return 1.05f - 0.5f * e;   // out
    default: return 0.55f;              // hold
  }
}

// Stretch targets and hop physics, once per drawn frame.
void updateAnim(unsigned long now) {
  if (g_anim != ANIM_NONE && !before(now, g_animUntil)) g_anim = ANIM_NONE;
  unsigned long t = sinceMs(now, g_animAt);
  float sx = 1, sy = 1;
  switch (g_anim) {
    case ANIM_YAWN:
      if (t < 500)       { sx = 1.15f; sy = 0.3f; }   // squeeze shut...
      else if (t < 1400) { sx = 0.9f;  sy = 1.2f; }   // ...then wide open
      break;
    case ANIM_STRETCH: {
      float s = sinf(t * TWO_PI / 2000.0f);
      sx = 1.0f - 0.15f * s;
      sy = 1.0f + 0.3f * s;
      break;
    }
    case ANIM_NOM:
      sy = ((t / 180) % 2) ? 1.0f : 0.35f;
      break;
    case ANIM_BREATHE:
      sx = sy = breathScale(t);
      break;
    default:
      break;
  }
  if (talking(now)) {   // the voice: eyes open up and narrow a touch on each loud syllable
    sy *= 1.0f + 0.22f * g_talkLevel;
    sx *= 1.0f - 0.05f * g_talkLevel;
  }
  g_sxT = sx;
  g_syT = sy;

  g_hopY += g_hopV;
  g_hopV += 0.55f;
  if (g_hopY > 0) { g_hopY = 0; g_hopV = 0; }

  float stateBounce = 0;
  if (g_state == ST_CELEBRATE) stateBounce = -3.0f * fabsf(sinf((sinceMs(now, g_stateAt)) * 0.012f));
  else if (g_state == ST_WAITING) stateBounce = ((sinceMs(now, g_stateAt)) / 400) % 2 ? -2 : 0;
  g_bounce = stateBounce + g_hopY + (talking(now) ? -2.0f * g_talkLevel : 0);
}

Expr baseExpr() {
  switch (g_state) {
    case ST_FOCUS:     return EXPR_FOCUS;
    case ST_CELEBRATE: return EXPR_HAPPY;
    case ST_CANCELLED: return EXPR_SAD;
    case ST_DOZE:
    case ST_NAP:       return EXPR_SLEEPY;
    default:           break;
  }
  if (g_sulking) return EXPR_SQUINT;
  if (g_music) return EXPR_HAPPY;
  if (lateNight()) return EXPR_DROWSY;
  return EXPR_NORMAL;
}

// The pet's resting face is ours: focus, asleep, sulking, dancing.
static void shareBase() {
  static int sent = -1, line = -1;
  int e = baseExpr();
  if (e == sent && line == g_lineCount) return;
  sent = e;
  line = g_lineCount;
  lineSend("base %s", EXPR_NAME[e]);
}

void updateGaze(unsigned long now) {
  if (asleep() || g_state == ST_CELEBRATE || g_anim == ANIM_BREATHE) { lookAt(0, 0); return; }
  if (g_attention && g_state != ST_FOCUS) { lookAt(9, -2); return; } // eyeing the "!" bubble
  // Sulking: pointedly away from where it last saw you, and it won't follow you.
  if (g_sulking && g_state != ST_FOCUS && !before(now, g_reactUntil)) { lookAt(g_followX > 0 ? -15 : 15, 2); return; }

  // Follow movement the camera sees; while focusing only a little, so it
  // keeps you company without being a distraction.
  if (g_camOk && sinceMs(now, g_lastMotionAt) < 1500 && !before(now, g_reactUntil)) {
    float amp = g_state == ST_FOCUS ? 0.35f : 1.0f;
    g_followX += (g_motionX * 15.0f - g_followX) * 0.2f;
    g_followY += (g_motionY * 5.0f - g_followY) * 0.2f;
    g_wanderX = g_followX * amp;
    g_wanderY = g_followY * amp;
    g_nextLookAt = now + random(800, 2000); // hold the gaze a moment after it stops
    lookAt(g_wanderX, g_wanderY);
    return;
  }

  if (!before(now, g_nextLookAt)) {
    int rx = 10, ry = 3;
    unsigned long lo = 1500, hi = 4500;
    if (g_state == ST_FOCUS)      { rx = 4;  ry = 1; lo = 3000; hi = 6000; }
    else if (g_state == ST_BREAK) { rx = 14; ry = 3; lo = 1200; hi = 3500; } // relaxed: looks around more
    else if (sinceMs(now, g_lastInputAt) > 120000) { rx = 16; ry = 4; lo = 900; hi = 2500; } // bored
    if (random(0, 4) == 0) { g_wanderX = 0; g_wanderY = 0; } // keep coming back to centre
    else { g_wanderX = random(-rx, rx + 1); g_wanderY = random(-ry, ry + 1); }
    g_nextLookAt = now + random(lo, hi);
  }
  lookAt(g_wanderX, g_wanderY);
}

void drawOverlays(unsigned long now) {
  if (g_state == ST_FOCUS && g_phaseLenMs) {
    // Progress along the bottom edge: solid while focusing (fills up),
    // dotted during a break (drains), so the two read differently at a glance.
    int w = (int)(128.0f * (sinceMs(now, g_stateAt)) / g_phaseLenMs);
    display.drawFastHLine(0, 31, constrain(w, 0, 128), SSD1306_WHITE);
  } else if (g_state == ST_BREAK && g_phaseLenMs) {
    int w = (int)(128.0f * remainingMs(now) / g_phaseLenMs);
    for (int x = 0; x < w; x += 2) display.drawPixel(x, 31, SSD1306_WHITE);
  }
  // (Today's sessions used to sit bottom-left as little boxes; they took too
  // much of a 32-pixel screen. The stats pages and the dashboard show them.)

  // A quick timer running: its countdown, small, bottom-right.
  if (g_qtLen && !g_qtRinging) {
    unsigned long s = (sinceMs(g_qtUntil, now) + 999) / 1000;  // sinceMs(until, now) = time left
    if (FAST_TIMERS) s *= 60;
    char b[8];
    snprintf(b, sizeof(b), "%lu:%02lu", s / 60, s % 60);
    drawTextAt(128 - 6 * strlen(b), 24, 1, b);
  }

  bool small = g_state == ST_FOCUS; // don't break concentration with big signs
  if (g_attention) {
    if (!small) drawBangBubble(113, 1);
    else if ((now / 600) % 2) display.fillRect(125, 0, 2, 5, SSD1306_WHITE), display.fillRect(125, 6, 2, 2, SSD1306_WHITE);
  } else if (before(now, g_checkUntil)) {
    if (!small) drawCheck(115, 3);
    else { display.drawLine(120, 3, 122, 5, SSD1306_WHITE); display.drawLine(122, 5, 126, 1, SSD1306_WHITE); }
  }

  if (g_breathing && g_anim == ANIM_BREATHE) {
    unsigned long t = sinceMs(now, g_animAt);
    static const char* LABEL[] = {"in", "hold", "out", "hold"};
    int phase = (t / BREATH_PHASE_MS) % 4;
    drawTextAt(0, 4, 1, LABEL[phase]);
    char n[2] = {(char)('4' - (int)((t % BREATH_PHASE_MS) / 1000)), 0};
    drawTextAt(2, 15, 2, n);
  }
}

// A small mouth between the eyes while it speaks, opening with the voice. Only then:
// the rest of the time it's all eyes.
void drawMouth() {
  int h = 1 + (int)(g_talkLevel * 5 + 0.5f);
  int w = 8 + (int)(g_talkLevel * 4 + 0.5f);
  int cx = 64 + (int)lroundf(g_cur.dx);
  int cy = 21 + (int)lroundf(g_cur.dy);
  display.fillRoundRect(cx - w / 2, cy - h / 2, w, h, min(w, h) / 2, SSD1306_WHITE);
}

void drawFrame(unsigned long now) {
  shareBase();
  display.clearDisplay();
  updateAnim(now);
  bool secret = false;
  if (g_state == ST_STATS) {
    drawStatsPage(g_page);
  } else if (before(now, g_summaryUntil)) {
    drawSummaryCard();
  } else if (before(now, g_msgUntil) && !talking(now)) {   // speaking, the face wins over the text
    drawMessage(g_msg);
    secret = g_msgPrivate;
  } else if (g_timerSetting && before(now, g_timerCardUntil)) {
    drawTimerCard(g_timerSetMin);
  } else if (before(now, g_knobCardUntil)) {
    drawKnobCard(g_focusMinutes, potValue());
  } else if (before(now, g_glanceUntil)) {
    drawClockCard();
  } else {
    // A scene (life.h) sets the expression and gaze itself, and may hide the eyes.
    bool scene = sceneFrame(now);
    if (!scene) {
      setExpr(talking(now) ? talkExpr(now) : before(now, g_reactUntil) ? g_reactExpr : baseExpr());
      updateGaze(now);
    }
    if (!(scene && g_sceneHide)) drawEyes(now);
    if (!scene && talking(now)) drawMouth();
    if (scene) sceneDraw(now);
    drawOverlays(now);
  }
  drawParticles();
  g_framePrivate = secret;
  display.display();
}
