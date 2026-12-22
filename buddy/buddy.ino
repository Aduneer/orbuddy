// Desk buddy: a pair of eyes on the 128x32 OLED that keeps you company, runs
// a study timer, and knows a few things about the room. docs/BUDDY.md
// has the controls, behaviour and the dashboard; docs/ASSEMBLY.md the wiring.
//
// One translation unit: headers are included in
// dependency order and may only use what the headers above them define.
//   config.h -> secrets.h -> display.h -> eyes.h -> fx.h -> input.h -> clock.h
//   -> settings.h -> stats.h -> sound.h -> led.h -> sense_cam.h -> sense_mic.h -> weather.h
//   -> screens.h -> touch.h -> ldr.h -> health.h -> laptop.h -> brain.h -> life.h -> history.h -> face.h
//   -> commands.h -> web.h -> lights.h

#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Preferences.h>
#include <WiFi.h>
#include <ESPmDNS.h>
#include <WebServer.h>
#include <HTTPUpdateServer.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <ArduinoJson.h>
#include <ESP_I2S.h>
#include "esp_camera.h"
#include <time.h>

#include "config.h"
#include "secrets.h"   // gitignored; copy secrets.h.example
#include "display.h"
#include "eyes.h"
#include "fx.h"
#include "input.h"
#include "clock.h"
#include "settings.h"
#include "stats.h"
#include "sound.h"
#include "led.h"
#include "sense_cam.h"
#include "sense_mic.h"
#include "weather.h"
#include "screens.h"
#include "touch.h"
#include "ldr.h"
#include "health.h"
#include "laptop.h"
#include "brain.h"
#include "life.h"
#include "history.h"
#include "face.h"
#include "commands.h"
#include "web.h"
#include "lights.h"

unsigned long g_lastFrameAt = 0;
unsigned long g_statusAt = 0;
String g_serialLine;

// Commands typed on the serial console (115200 baud), one per line; "help"
// lists them. Same language as the dashboard's /api/cmd.
void serviceSerial(unsigned long now) {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (g_serialLine.length()) {
        Serial.println("> " + runCommand(g_serialLine, now));
        g_serialLine = "";
      }
    } else if (g_serialLine.length() < 120) {
      g_serialLine += c;
    }
  }
}

// One line every 30 s with the sensor readings, for tuning the thresholds.
void logStatus(unsigned long now) {
  if (now - g_statusAt < 30000) return;
  g_statusAt = now;
  Serial.printf("[status] %s | light %d%s | motion %lds ago (%d cells, max diff %d, %lu frames) | mic %.0f dB (base %.0f, quiet %.0f, peak %.0f, sound %.2f) | chip %.0f C | heap %u\n",
                STATE_NAME[g_state], (int)g_light, g_dark ? " dark" : "",
                g_lastMotionAt ? (long)(sinceMs(now, g_lastMotionAt) / 1000) : -1L, (int)g_motionCells, (int)g_camMaxDiff, (unsigned long)g_camFrames,
                (float)g_micDb, (float)g_micBase, (float)g_micQuiet, (float)g_micPeakDb, (float)g_soundFrac,
                g_chipC, ESP.getFreeHeap());
  g_micPeakDb = -90;
  g_camMaxDiff = 0;
}

void setup() {
  Serial.begin(115200);
  setCpuFrequencyMhz(CPU_MHZ);
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  analogReadResolution(12);
  randomSeed(esp_random());

  settingsLoad();
  displayInit();
  ledInit();
  soundInit();
  touchInit();
  display.clearDisplay();
  drawCentered("hello", 2);
  display.display();

  statsLoad();
  bool cam = camInit();
  bool mic = micInit();
  wifiStart();
  weatherInit();

  unsigned long now = millis();
  pollPot(now); // prime the smoother so the first real read is not a "move"
  g_focusMinutes = focusMinutesFromPot();
  g_lastInputAt = now;
  g_moodAt = now;
  g_nextLifeAt = now + 20000;
  scheduleBlink(now);
  react(EXPR_SURPRISED, 900, now); // wakes up wide-eyed, then settles
  enter(ST_IDLE, now);
  // Last in setup: notes only advance from loop(), so a sound started before
  // the slow camera and WiFi init would hold its first note for seconds.
  soundPlay(SND_HELLO, millis());
  Serial.printf("[boot] desk buddy: focus=%dmin, camera=%s, mic=%s, fast_timers=%d\n",
                g_focusMinutes, cam ? "on" : "off", mic ? "on" : "off", FAST_TIMERS);
}

void loop() {
  unsigned long now = millis();
  g_now = now;
  soundService(now);

  if (serviceWifi(now)) webStart();
  static bool clockWasValid = false;
  if (g_timeValid && !clockWasValid) { clockWasValid = true; statsClockReady(); }

  ButtonEvent btn = pollButton(now);
  bool knobMoved = pollPot(now);
  bool spun = g_knobSpun;
  g_knobSpun = false;

  handleInput(now, btn, knobMoved, spun);
  pollLdr(now);
  pollChipTemp(now);
  // A touch: it perks up at once; whether it was a pat or a hold to talk is
  // decided on letting go (brain.h listenUpdate).
  if (pollTouch(now)) perk(now);
  webService();
  serviceSerial(now);
  tick(now);
  lifeTick(now);
  historyService(now);
  lightsService(now);
  statsService(now);
  logStatus(now);

  // ~30 fps while the panel is on; nothing to draw while napping.
  if (g_panelOn && now - g_lastFrameAt >= 33) {
    g_lastFrameAt = now;
    drawFrame(now);
  }
  delay(2);
}
