// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// ---- Button ----
// PRESS fires DOUBLE_PRESS_MS after a short release, once it is clear no second
// press is coming; DOUBLE fires on the second press-down (snappy for petting);
// HOLD fires as soon as a press reaches HOLD_MS, without waiting for release.
enum ButtonEvent { BTN_NONE, BTN_PRESS, BTN_DOUBLE, BTN_HOLD };

bool          g_btnDown        = false;
bool          g_holdFired      = false;
bool          g_secondPress    = false; // the current press is the second half of a double
bool          g_pressPending   = false; // a short press waiting to see if it becomes a double
unsigned long g_btnChangedAt   = 0;
unsigned long g_btnDownAt      = 0;
unsigned long g_firstReleaseAt = 0;
const unsigned long DEBOUNCE_MS = 25;

ButtonEvent pollButton(unsigned long now) {
  bool down = digitalRead(BUTTON_PIN) == LOW;
  if (down != g_btnDown && now - g_btnChangedAt > DEBOUNCE_MS) {
    g_btnChangedAt = now;
    g_btnDown = down;
    if (down) {
      g_btnDownAt = now;
      g_holdFired = false;
      if (g_pressPending && now - g_firstReleaseAt <= DOUBLE_PRESS_MS) {
        g_pressPending = false;
        g_secondPress = true;
        return BTN_DOUBLE;
      }
    } else if (g_secondPress) {
      g_secondPress = false;              // release after a double: nothing more
    } else if (!g_holdFired) {
      g_pressPending = true;
      g_firstReleaseAt = now;
    }
  }
  if (g_btnDown && !g_holdFired && !g_secondPress && now - g_btnDownAt >= HOLD_MS) {
    g_holdFired = true;
    g_pressPending = false;
    return BTN_HOLD;
  }
  if (g_pressPending && !g_btnDown && now - g_firstReleaseAt > DOUBLE_PRESS_MS) {
    g_pressPending = false;
    return BTN_PRESS;
  }
  return BTN_NONE;
}

// ---- Knob ----
// Smoothed 12-bit reading, plus a "moved" flag with deadband so ADC noise does
// not count as you touching it.
float g_potSmooth = -1;
int   g_potAnchor = -1;
int   g_potDir    = 0;     // +1 / -1: direction of the last counted move
const int POT_DEADBAND = 90; // ~2% of travel

// Wiggling the knob back and forth fast makes the buddy dizzy: count direction
// reversals and fire once there are enough of them close together.
unsigned long g_revAt[4] = {0, 0, 0, 0};
int  g_revIdx = 0;
bool g_knobSpun = false;  // set by pollPot, consumed by the caller

const int FOCUS_CHOICES =
    (FOCUS_MAX_MINUTES - FOCUS_MIN_MINUTES) / FOCUS_STEP_MINUTES + 1;

// Returns true when the knob moved meaningfully since the last time it did.
bool pollPot(unsigned long now) {
  int raw = analogRead(POT_PIN);
  if (g_potSmooth < 0) g_potSmooth = raw;
  g_potSmooth += (raw - g_potSmooth) * 0.25f;
  int v = (int)g_potSmooth;
  if (g_potAnchor < 0) { g_potAnchor = v; return false; }
  if (abs(v - g_potAnchor) <= POT_DEADBAND) return false;

  int dir = v > g_potAnchor ? 1 : -1;
  g_potAnchor = v;
  if (g_potDir != 0 && dir != g_potDir) {
    g_revAt[g_revIdx] = now;
    g_revIdx = (g_revIdx + 1) % 4;
    // The oldest of the last four reversals is now at g_revIdx.
    unsigned long oldest = g_revAt[g_revIdx];
    if (oldest && now - oldest < 1600) {
      g_knobSpun = true;
      for (auto& t : g_revAt) t = 0;
    }
  }
  g_potDir = dir;
  return true;
}

int potValue() { return (int)g_potSmooth; }

// Equal-width buckets: map to [0, N) over hi+1, then clamp. The naive
// map(..., 0, N-1) gives the top choice only the very end of the travel
// (see ../CLAUDE.md, potToMode()).
int focusMinutesFromPot() {
  int i = map(potValue(), 0, 4096, 0, FOCUS_CHOICES);
  if (i > FOCUS_CHOICES - 1) i = FOCUS_CHOICES - 1;
  if (i < 0) i = 0;
  return FOCUS_MIN_MINUTES + i * FOCUS_STEP_MINUTES;
}

// Quick timer (hold the button and turn the knob): 0 means "off", which is
// how a running one is cancelled from the device.
static const int TIMER_CHOICES[] = {0, 1, 2, 3, 4, 5, 7, 10, 12, 15, 20, 25, 30, 45, 60};
const int TIMER_COUNT = sizeof(TIMER_CHOICES) / sizeof(TIMER_CHOICES[0]);

int timerMinutesFromPot() {
  int i = map(potValue(), 0, 4096, 0, TIMER_COUNT);
  return TIMER_CHOICES[constrain(i, 0, TIMER_COUNT - 1)];
}
