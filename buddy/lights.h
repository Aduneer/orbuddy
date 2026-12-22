// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// What the RGB LED says, and how bright the LED and the screen are.
//
// What it shows, by state:
//   idle          a faint slow glow while you're there ("set glow off" to drop it):
//                 purple, pinker when happy, bluer when lonely, amber in the evening
//   focus         dim, from red at the start to green near the end; pulses in the last minute
//   celebrate     a quick rainbow
//   break         soft green breathing; follows your breath during "press: breathe"
//   break over    blue pulse: your turn
//   stretch nudge slow cyan pulse
//   music         a new colour on every beat
//   knob          the focus length as a colour while you turn it (short green .. long red)
//   timer setting amber pulse; whistling: the colour follows the pitch
//   eye break     cyan pulse for the 20 seconds
// and on top of any of those, while they last:
//   flashes       greetings, startles, claps, teleports, the hourly chime, reminders, "boo!"
//   pet           a pink flash
//   Claude done   two green blinks, then fades
//   Claude waits  amber pulse until you answer
//   timer ringing fast orange blink
//   too hot       a short red blink every 2 s
// Asleep (dozing, napping, lights off) it stays dark, and "led off" keeps it off.
//
// Brightness follows the room through the photoresistor, so neither the LED
// nor the screen glares in a dark room. "bright N" fixes it instead.

#define LIGHTS_MS 20

static unsigned long s_lightsAt = 0;
static float s_level = -1;           // smoothed brightness, 0-1
static uint32_t s_lightsBeat = 0;
static unsigned long s_beatAt = 0;
static float s_beatHue = 0;
static unsigned long s_seenCheck = 0, s_doneAt = 0;

// 0 -> 1 -> 0 over one period, smooth.
static float wave(unsigned long now, unsigned long period) {
  return 0.5f - 0.5f * cosf(2 * PI * (now % period) / (float)period);
}

static void setC(float* c, float r, float g, float b, float k = 1) { c[0] = r * k; c[1] = g * k; c[2] = b * k; }

// Full-saturation colour wheel, h 0-1 (0 red, 0.33 green, 0.67 blue).
static void hueC(float* c, float h, float k = 1) {
  h = (h - floorf(h)) * 6;
  float x = h - floorf(h);
  switch ((int)h) {
    case 0:  setC(c, 1, x, 0, k); break;
    case 1:  setC(c, 1 - x, 1, 0, k); break;
    case 2:  setC(c, 0, 1, x, k); break;
    case 3:  setC(c, 0, 1 - x, 1, k); break;
    case 4:  setC(c, x, 0, 1, k); break;
    default: setC(c, 1, 0, 1 - x, k); break;
  }
}

// Mix an overlay over the colour so far; k 0 (none) to 1 (only the overlay).
static void over(float* c, float r, float g, float b, float k) {
  k = constrain(k, 0.0f, 1.0f);
  c[0] += (r - c[0]) * k; c[1] += (g - c[1]) * k; c[2] += (b - c[2]) * k;
}

// Room brightness, 0-1. Monitor-only (~25%) lands low, the ceiling light (~90%) at the top.
static float roomLevel() {
  if (g_brightSet >= 0) return g_brightSet / 100.0f;
  if (!USE_LDR || g_ldr < 0) return 0.6f;
  float pct = g_ldr / 40.95f;
  return constrain((pct - BRIGHT_DARK_PCT) / (float)(BRIGHT_FULL_PCT - BRIGHT_DARK_PCT), 0.0f, 1.0f);
}

// The idle glow while you're there: faint, breathing slowly, coloured by mood.
// It fades in and out over a few seconds (s_glowK) instead of switching: a
// sudden step lights the desk differently, which the camera would see.
static float s_glowK = 0;
static void ambient(unsigned long now, float* c) {
  float k = 0.14f + 0.1f * wave(now, 7000);
  if (eveningNow())       setC(c, 1, 0.35f, 0.05f, k);
  else if (g_mood < 35)   setC(c, 0.15f, 0.3f, 1, k);
  else if (g_mood > 70)   setC(c, 0.9f, 0.2f, 1, k);
  else                    setC(c, 0.55f, 0.1f, 1, k);
  float f = s_glowK;
  if (g_scene == SC_NODOFF) f *= 1 - min(sinceMs(now, g_sceneAt), 4300UL) / 4300.0f;  // fades as it nods off
  for (int i = 0; i < 3; i++) c[i] *= f;
}

// The state's own colour, before any overlay.
static void baseColor(unsigned long now, float* c) {
  unsigned long inState = sinceMs(now, g_stateAt);
  switch (g_state) {
    case ST_FOCUS: {
      float p = g_phaseLenMs ? 1.0f - remainingMs(now) / (float)g_phaseLenMs : 0;
      float k = remainingMs(now) < 60000 ? 0.2f + 0.4f * wave(now, 2000) : 0.35f;
      hueC(c, 0.33f * p, k);
      return;
    }
    case ST_CELEBRATE:
      hueC(c, (now % 1500) / 1500.0f);
      return;
    case ST_BREAK:
      if (g_breathing) {
        // breathScale() runs 0.55 (out) to 1.05 (in).
        float b = (breathScale(sinceMs(now, g_animAt)) - 0.55f) / 0.5f;
        setC(c, 0, 0.6f, 1, 0.05f + 0.75f * b);
      } else {
        setC(c, 0.1f, 1, 0.3f, 0.08f + 0.3f * wave(now, 6000));
      }
      break;
    case ST_WAITING:
      setC(c, 0.3f, 0.5f, 1, 0.1f + 0.5f * wave(now, 1500));
      return;
    case ST_NUDGE:
      setC(c, 0, 0.8f, 0.8f, 0.1f + 0.4f * wave(now, 3000));
      return;
    case ST_CANCELLED:
      setC(c, 1, 0, 0, 0.4f * (1 - min(inState, 2500UL) / 2500.0f));
      return;
    default:
      setC(c, 0, 0, 0);
      if (s_glowK > 0.002f) ambient(now, c);
      break;
  }
  // Music, while idle or on a break: a new colour on each beat, fading until the next.
  if (g_music && (g_state == ST_IDLE || g_state == ST_BREAK) && !g_breathing) {
    float k = 1 - min(sinceMs(now, s_beatAt), 500UL) / 500.0f;
    float m[3];
    hueC(m, s_beatHue, 0.12f + 0.6f * k);
    over(c, m[0], m[1], m[2], 1);
  }
}

// The test pattern: 1.5 s each of pure red, green, blue (to check the legs),
// then a 6 s rainbow.
static void testColor(unsigned long now, float* c) {
  unsigned long t = now % 10500;
  if (t < 1500) setC(c, 1, 0, 0);
  else if (t < 3000) setC(c, 0, 1, 0);
  else if (t < 4500) setC(c, 0, 0, 1);
  else hueC(c, (t - 4500) / 6000.0f);
}

void lightsService(unsigned long now) {
  if (before(now, s_lightsAt)) return;
  s_lightsAt = now + LIGHTS_MS;

  // Brightness: eases over a second or two, so a hand over the sensor doesn't flicker it.
  float target = roomLevel();
  s_level = s_level < 0 ? target : s_level + (target - s_level) * 0.02f;
  g_brightNow = s_level;
  setPanelLevel(s_level);

  uint32_t beat = g_beatCount;
  if (beat != s_lightsBeat) {
    s_lightsBeat = beat;
    s_beatAt = now;
    s_beatHue = fmodf(s_beatHue + 0.38f, 1.0f); // about the golden angle: neighbouring beats never look alike
  }
  // brain.h sets g_checkUntil when Claude finishes (6 s, or 10 s on waking up):
  // the blinks start from when it changes, whichever it was.
  if (g_checkUntil != s_seenCheck) { s_seenCheck = g_checkUntil; s_doneAt = now; }

  // The glow follows "idle and you're there", ~3 s to fade fully in or out.
  float glowTarget = (g_ledOn && g_set.glow && g_state == ST_IDLE && present(now)) ? 1.0f : 0.0f;
  s_glowK += constrain(glowTarget - s_glowK, -0.007f, 0.007f);

  float c[3] = {0, 0, 0};
  bool forced = false;
  if (before(now, g_ledManualUntil)) {
    setC(c, g_ledManual[0] / 255.0f, g_ledManual[1] / 255.0f, g_ledManual[2] / 255.0f);
    forced = true;
  } else if (before(now, g_ledTestUntil)) {
    testColor(now, c);
    forced = true;
  } else if (g_ledOn && asleep()) {
    if (s_glowK > 0.002f) ambient(now, c);                // falling asleep: the glow fades out
  } else if (g_ledOn) {
    baseColor(now, c);
    if (before(now, g_knobCardUntil) && (g_state == ST_IDLE || g_state == ST_WAITING)) {   // focus length
      float f = (g_focusMinutes - FOCUS_MIN_MINUTES) / (float)(FOCUS_MAX_MINUTES - FOCUS_MIN_MINUTES);
      hueC(c, 0.33f * (1 - constrain(f, 0.0f, 1.0f)), 0.6f);
    }
    if (g_timerSetting) setC(c, 1, 0.5f, 0.05f, 0.25f + 0.35f * wave(now, 1200));
    if (g_scene == SC_WHISTLE && g_noteHz) hueC(c, log2f(g_noteHz / 1000.0f) * 0.6f, 0.6f);
    if (g_eyeBreakUntil) setC(c, 0, 0.8f, 1, 0.15f + 0.45f * wave(now, 2000));
    if (talking(now)) {                                     // speaking: the mode's colour, with the voice
      const ModeLook& m = modeLook(now);
      over(c, m.r, m.g, m.b, 0.12f + 0.88f * g_talkLevel);
    }
    if (g_flashMs && sinceMs(now, g_flashAt) < g_flashMs) {   // one-shot flashes (led.h)
      unsigned long a = sinceMs(now, g_flashAt);
      float f[3] = {g_flashC[0], g_flashC[1], g_flashC[2]}, k;
      if (g_flashBlinks > 0) {
        unsigned long per = g_flashMs / g_flashBlinks;
        k = (a % per) < per / 2 ? 1.0f : 0.0f;
      } else if (g_flashBlinks < 0) {
        hueC(f, a / (float)g_flashMs * 1.5f);
        k = 1 - 0.5f * a / g_flashMs;
      } else {
        k = 1 - a / (float)g_flashMs;
      }
      over(c, f[0], f[1], f[2], k);
    }
    if (g_checkUntil && before(now, g_checkUntil)) {       // Claude done
      unsigned long age = sinceMs(now, s_doneAt);
      float k = age < 450 ? ((age / 150) % 2 == 0 ? 1.0f : 0.0f) : 1.0f - (age - 450) / 2500.0f;
      over(c, 0.1f, 1, 0.2f, k);
    }
    if (g_attention) over(c, 1, 0.45f, 0, 0.15f + 0.65f * wave(now, 2000));   // Claude waits
    if (g_lastPetAt && sinceMs(now, g_lastPetAt) < 900)                          // pet
      over(c, 1, 0.15f, 0.45f, 1 - sinceMs(now, g_lastPetAt) / 900.0f);
    if (g_qtRinging && now % 500 < 250) over(c, 1, 0.45f, 0, 1);               // timer ringing
    if (g_hot && now % 2000 < 300) over(c, 1, 0, 0, 1);                         // too hot
  }

  for (int i = 0; i < 3; i++) g_ledColor[i] = (uint8_t)(constrain(c[i], 0.0f, 1.0f) * 255 + 0.5f);
  // A test or a held colour is meant to be looked at closely: full brightness.
  float scale = forced ? 1.0f : LED_MIN_LEVEL + (1 - LED_MIN_LEVEL) * s_level;
  ledOut(c[0] * scale, c[1] * scale, c[2] * scale);

  // Any quick change in its light (flashes, blinks, the knob colour) makes the
  // camera ignore movement for a moment: see selfLight() in display.h. Every
  // 100 ms against the last check; the slow glow and focus colours stay under
  // this. Music's beat colours are left out on purpose, or a dancing buddy
  // would be deaf to you for as long as the song lasts.
  static float s_lastLum = 0;
  static unsigned long s_lumAt = 0;
  if (!before(now, s_lumAt)) {
    s_lumAt = now + 100;
    float lum = (c[0] + c[1] + c[2]) * scale;
    if (fabsf(lum - s_lastLum) > 0.03f && !g_music) selfLight(now, 600);
    s_lastLum = lum;
  }
}
