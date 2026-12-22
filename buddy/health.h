// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// The chip's own temperature sensor. Closed up in the head, the camera and
// WiFi have nowhere to put their heat, so the dashboard shows it, and above
// CHIP_HOT_C the buddy says so (brain.h) and the LED blinks red (lights.h).
// It reads the die, not the room: expect 20-30 degrees over room temperature.
//
// The core's temperatureRead() sets the sensor up for 10-50 C, which picks the
// chip's -10..80 C range (about 1 C error), so readings up to 80 are trusted.

#define CHIP_POLL_MS 5000

float g_chipC = NAN;           // smoothed die temperature, NAN until the first read
float g_chipMaxC = NAN;        // hottest since boot
bool  g_hot = false;           // over CHIP_HOT_C, until it drops CHIP_COOL_MARGIN below
static unsigned long s_chipPollAt = 0;

// Returns true once each time it crosses into "hot".
bool pollChipTemp(unsigned long now) {
  if (before(now, s_chipPollAt)) return false;
  s_chipPollAt = now + CHIP_POLL_MS;
  float c = temperatureRead();
  if (isnan(c)) return false;
  g_chipC = isnan(g_chipC) ? c : g_chipC + (c - g_chipC) * 0.3f;
  if (isnan(g_chipMaxC) || g_chipC > g_chipMaxC) g_chipMaxC = g_chipC;
  bool was = g_hot;
  if (!g_hot && g_chipC > CHIP_HOT_C) g_hot = true;
  else if (g_hot && g_chipC < CHIP_HOT_C - CHIP_COOL_MARGIN) g_hot = false;
  if (g_hot != was) Serial.printf("[chip] %s, %.1f C\n", g_hot ? "too hot" : "cooled down", g_chipC);
  return g_hot && !was;
}
