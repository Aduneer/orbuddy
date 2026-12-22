// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// Two rounded-rectangle eyes, no pupils: the whole eye moves to "look". Every
// expression is a target shape plus an optional carve-out drawn in black on top,
// and the current shape eases toward the target each frame, so switching
// expression always animates instead of snapping. A few expressions replace
// the eye outright (hearts, spirals) or treat the two eyes differently (wink).

enum Expr {
  EXPR_NORMAL, EXPR_FOCUS, EXPR_HAPPY, EXPR_SLEEPY, EXPR_SAD, EXPR_SURPRISED,
  EXPR_DROWSY, EXPR_LOVE, EXPR_DIZZY, EXPR_SQUINT, EXPR_WINK, EXPR_CURIOUS,
  EXPR_COUNT
};
static const char* EXPR_NAME[] = {
  "normal", "focus", "happy", "sleepy", "sad", "surprised",
  "drowsy", "love", "dizzy", "squint", "wink", "curious",
};

struct EyeShape {
  float w, h;    // size of each eye
  float dx, dy;  // offset of both eyes from centre
};

static const EyeShape SHAPE_FOR[] = {
  /* NORMAL    */ {24, 22, 0, 0},
  /* FOCUS     */ {26, 11, 0, 2},
  /* HAPPY     */ {26, 20, 0, -1},
  /* SLEEPY    */ {24,  4, 0, 6},
  /* SAD       */ {22, 18, 0, 2},
  /* SURPRISED */ {28, 26, 0, 0},
  /* DROWSY    */ {24, 10, 0, 4},
  /* LOVE      */ {24, 22, 0, 0},
  /* DIZZY     */ {24, 22, 0, 0},
  /* SQUINT    */ {26,  8, 0, 1},
  /* WINK      */ {25, 21, 0, 0},
  /* CURIOUS   */ {24, 22, 0, -1},
};

const int EYE_SPACING = 22; // centre of each eye is this far left/right of x=64

Expr     g_expr = EXPR_NORMAL;
EyeShape g_cur  = SHAPE_FOR[EXPR_NORMAL];
float    g_lookX = 0, g_lookY = 0; // gaze target, added to the expression's own offset
float    g_bounce = 0;             // extra vertical offset: hops, dancing
float    g_sx = 1, g_sy = 1;       // current stretch of both eyes, eased
float    g_sxT = 1, g_syT = 1;     // stretch targets, set by animations (breathing, yawns)

// ---- Blinking ----
unsigned long g_nextBlinkAt = 0;
unsigned long g_blinkStart  = 0;
bool          g_blinking    = false;
bool          g_doubleBlink = false;
const unsigned long BLINK_MS = 160;

void setExpr(Expr e) { g_expr = e; }

void lookAt(float x, float y) { g_lookX = x; g_lookY = y; }

static bool exprBlinks(Expr e) { return e != EXPR_SLEEPY && e != EXPR_LOVE && e != EXPR_DIZZY; }

void scheduleBlink(unsigned long now) {
  // Slower, rarer blinks while focusing read as "concentrating".
  unsigned long lo = (g_expr == EXPR_FOCUS) ? 4000 : 2000;
  unsigned long hi = (g_expr == EXPR_FOCUS) ? 9000 : 6000;
  g_nextBlinkAt = now + random(lo, hi);
}

void blinkNow(unsigned long now) {
  g_blinking = true;
  g_blinkStart = now;
}

// 0 = open, 1 = closed; a quick close then a slightly slower open.
float blinkAmount(unsigned long now) {
  if (!g_blinking) {
    if (!before(now, g_nextBlinkAt) && exprBlinks(g_expr)) {
      blinkNow(now);
      g_doubleBlink = random(0, 6) == 0;
    } else {
      return 0;
    }
  }
  unsigned long t = now - g_blinkStart;
  if (t >= BLINK_MS) {
    g_blinking = false;
    if (g_doubleBlink) {
      g_doubleBlink = false;
      g_nextBlinkAt = now + 90;
    } else {
      scheduleBlink(now);
    }
    return 0;
  }
  float p = (float)t / BLINK_MS;
  return p < 0.4f ? p / 0.4f : 1.0f - (p - 0.4f) / 0.6f;
}

static float approach(float cur, float target, float k) { return cur + (target - cur) * k; }

// Two circles on a triangle. `s` is the overall width.
void drawHeart(int cx, int cy, int s) {
  int r = s / 4;
  int top = cy - r / 2 - 1;
  display.fillCircle(cx - r, top, r, SSD1306_WHITE);
  display.fillCircle(cx + r, top, r, SSD1306_WHITE);
  display.fillTriangle(cx - 2 * r, top + 1, cx + 2 * r, top + 1, cx, top + 2 * r + r / 2 + 2, SSD1306_WHITE);
}

// A three-turn spiral; `phase` spins it.
void drawSpiral(int cx, int cy, float phase, int dir, int radius) {
  const float turns = 2.6f * TWO_PI;
  float px = cx, py = cy;
  for (float t = 0.35f; t <= turns; t += 0.35f) {
    float r = radius * t / turns;
    float a = dir * t + phase;
    float x = cx + r * cosf(a);
    float y = cy + r * sinf(a) * 0.85f;
    display.drawLine((int)px, (int)py, (int)x, (int)y, SSD1306_WHITE);
    px = x; py = y;
  }
}

// A closed, smiling eye: a thick upturned chevron, ^
void drawClosedHappy(int cx, int cy, int w) {
  int hw = w / 2 - 1;
  for (int i = 0; i < 3; i++) {
    display.drawLine(cx - hw, cy + 4 + i, cx, cy - 2 + i, SSD1306_WHITE);
    display.drawLine(cx, cy - 2 + i, cx + hw, cy + 4 + i, SSD1306_WHITE);
  }
}

void drawOneEye(int cx, int cy, int w, int h, bool left, unsigned long now) {
  switch (g_expr) {
    case EXPR_LOVE: {
      float pulse = 1.0f + 0.08f * sinf(now * 0.012f);
      drawHeart(cx, cy, (int)(w * pulse));
      return;
    }
    case EXPR_DIZZY:
      drawSpiral(cx, cy, now * (left ? 0.010f : -0.010f), left ? 1 : -1, w / 2 - 1);
      return;
    case EXPR_WINK:
      if (!left) { drawClosedHappy(cx, cy, w); return; }
      break;
    default:
      break;
  }

  if (h < 2) h = 2;
  int r = min(w, h) / 3;
  int x0 = cx - w / 2, y0 = cy - h / 2;
  display.fillRoundRect(x0, y0, w, h, r, SSD1306_WHITE);

  switch (g_expr) {
    case EXPR_HAPPY:
      // A black ellipse-ish blob under the eye turns it into an upturned crescent: ^ ^
      display.fillCircle(cx, y0 + h + h / 4, (w * 2) / 3, SSD1306_BLACK);
      break;
    case EXPR_SAD: {
      // Outer top corner sliced off: droopy.
      int ox = left ? x0 : x0 + w;
      int ix = left ? x0 + (w * 2) / 3 : x0 + w / 3;
      display.fillTriangle(ox, y0 - 1, ix, y0 - 1, ox, y0 + h / 2, SSD1306_BLACK);
      break;
    }
    case EXPR_FOCUS: {
      // Inner top corner sliced off: determined, not angry (it's a small cut).
      int inx = left ? x0 + w : x0;
      display.fillTriangle(inx, y0 - 1, x0 + w / 2, y0 - 1, inx, y0 + h / 2, SSD1306_BLACK);
      break;
    }
    case EXPR_DROWSY:
      // Heavy lids: the top third is flat.
      display.fillRect(x0, y0 - 1, w, h / 3 + 1, SSD1306_BLACK);
      break;
    default:
      break;
  }
}

// Advances the animation one frame and draws both eyes into the buffer.
// Does not clear or push the display; the caller owns the frame.
void drawEyes(unsigned long now) {
  const EyeShape& t = SHAPE_FOR[g_expr];
  const float k = 0.3f;
  g_cur.w  = approach(g_cur.w,  t.w, k);
  g_cur.h  = approach(g_cur.h,  t.h, k);
  g_cur.dx = approach(g_cur.dx, t.dx + g_lookX, k);
  g_cur.dy = approach(g_cur.dy, t.dy + g_lookY + g_bounce, k);
  g_sx = approach(g_sx, g_sxT, 0.25f);
  g_sy = approach(g_sy, g_syT, 0.25f);

  float b = blinkAmount(now);
  if (!exprBlinks(g_expr)) b = 0;
  int w = (int)(g_cur.w * g_sx + 0.5f);
  int h = (int)(g_cur.h * g_sy * (1.0f - b) + 0.5f);
  int cy = 15 + (int)lroundf(g_cur.dy);
  int cx = 64 + (int)lroundf(g_cur.dx);

  int hL = h, hR = h, cyR = cy;
  if (g_expr == EXPR_CURIOUS) {
    // One eye wide, one narrowed and a touch lower: a head tilt without a head.
    hL = (int)(h * 1.08f);
    hR = (int)(h * 0.62f);
    cyR = cy + 2;
  }
  drawOneEye(cx - EYE_SPACING, cy,  w, hL, true,  now);
  drawOneEye(cx + EYE_SPACING, cyR, w, hR, false, now);
}
