// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// RGB LED (kit part, common cathode: long leg to GND), red D9 through 220R,
// green D10 and blue D7 through 100R. This file is the hardware and the saved
// settings; what the LED shows, and how bright it and the screen are, is in
// lights.h, which comes after brain.h so it can read the buddy's state.
//
// Explicit LEDC channels 2-4, never auto-attach (analogWrite): the camera's
// clock is on channel 0 / timer 0, and the core's auto-allocation starts at
// channel 0 without knowing that, so analogWrite here would land on the
// camera's timer. See sound.h for the buzzer's channel.
#define LED_R_PIN 8    // D9
#define LED_G_PIN 9    // D10
#define LED_B_PIN 44   // D7
#define LED_COMMON_ANODE 0   // set to 1 if the long leg goes to 3V3
// 12 bits, not 8: at night the LED runs at a few percent, where 8 bits fade
// in visible steps. 1 kHz still allows up to 16.
#define LED_BITS 12
#define LED_MAX ((1 << LED_BITS) - 1)

bool  g_ledOn = true;              // the dashboard's switch, saved
int   g_brightSet = -1;            // -1 = follow the room, else a fixed 0-100; saved
float g_brightNow = 0.6f;          // the level in use right now, 0-1 (lights.h)
uint8_t g_ledColor[3] = {0, 0, 0}; // what the LED shows, before room brightness, for the dashboard
unsigned long g_ledTestUntil = 0;  // "led test": colour check, overrides everything
unsigned long g_ledManualUntil = 0;
uint8_t g_ledManual[3] = {0, 0, 0}; // "led R G B": hold a colour, for tuning the mix

// One-shot flashes asked for by events (greetings, startles, scenes, reminders);
// lights.h draws them over the state's colour. blinks 0 = fade out over ms,
// n > 0 = n quick blinks within ms, -1 = a rainbow sweep.
float g_flashC[3] = {0, 0, 0};
unsigned long g_flashAt = 0;
uint16_t g_flashMs = 0;
int8_t g_flashBlinks = 0;

void ledFlash(unsigned long now, float r, float g, float b, uint16_t ms, int8_t blinks = 0) {
  g_flashC[0] = r; g_flashC[1] = g; g_flashC[2] = b;
  g_flashAt = now;
  g_flashMs = ms;
  g_flashBlinks = blinks;
}

static Preferences s_ledPrefs;

// r, g, b 0-1, brightness already applied. Gamma 2.2, so a fade that is
// linear in these numbers also looks linear.
void ledOut(float r, float g, float b) {
  const float v[3] = {r, g, b};
  const uint8_t pins[3] = {LED_R_PIN, LED_G_PIN, LED_B_PIN};
  for (int i = 0; i < 3; i++) {
    float x = constrain(v[i], 0.0f, 1.0f);
    uint32_t d = (uint32_t)(powf(x, 2.2f) * LED_MAX + 0.5f);
    if (LED_COMMON_ANODE) d = LED_MAX - d;
    ledcWrite(pins[i], d);
  }
}

void ledInit() {
  ledcAttachChannel(LED_R_PIN, 1000, LED_BITS, 2);
  ledcAttachChannel(LED_G_PIN, 1000, LED_BITS, 3);
  ledcAttachChannel(LED_B_PIN, 1000, LED_BITS, 4);
  ledOut(0, 0, 0);
  s_ledPrefs.begin("buddyled", false);
  g_ledOn = s_ledPrefs.getBool("on", true);
  g_brightSet = constrain((int)s_ledPrefs.getChar("bright", -1), -1, 100);
}

void ledSetOn(bool on) {
  g_ledOn = on;
  s_ledPrefs.putBool("on", on);
}

void brightSet(int v) {
  g_brightSet = constrain(v, -1, 100);
  s_ledPrefs.putChar("bright", (int8_t)g_brightSet);
}
