// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// Photoresistor between 3V3 and D8 (GPIO7, ADC1), 100k from D8 to GND: the
// voltage at D8 rises with the light. 10k was tried first and squeezed a lit
// room into 8%; 100k spreads it out (see LDR_* in config.h). updateDark() in
// brain.h uses this instead of the camera when USE_LDR is on.

#define LDR_PIN 7              // D8; must stay ADC1, like the pot
#define LDR_POLL_MS 200

float g_ldr = -1;              // smoothed 0-4095, -1 until the first read
static unsigned long s_ldrPollAt = 0;

void pollLdr(unsigned long now) {
  if (before(now, s_ldrPollAt)) return;
  s_ldrPollAt = now + LDR_POLL_MS;
  int v = analogRead(LDR_PIN);
  // The room light switching on or off changes much of the camera's view at
  // once, and the camera's exposure takes a few seconds to settle: seen
  // 2026-12-18 as a 36-cell "movement" that said you were back in an empty
  // room. A jump here makes the camera ignore movement until it has settled.
  if (g_ldr >= 0 && fabsf(v - g_ldr) > LDR_JUMP) selfLight(now, 4000);
  g_ldr = g_ldr < 0 ? v : g_ldr + (v - g_ldr) * 0.3f;
}
