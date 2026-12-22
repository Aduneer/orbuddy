// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// Head-pat pad: a square of kitchen foil taped inside the top of the head,
// one wire to D3 (GPIO4, touch channel 4), nothing else. A hand near the foil
// adds capacitance, and on the ESP32-S3 the reading goes UP when touched
// (the opposite of the original ESP32).
//
// Through a plastic wall the change is small and depends on the foil, the
// wire and the wall, so nothing is hard-coded: the idle level is learned at
// boot and keeps drifting slowly while untouched, and a touch is a rise of
// TOUCH_RISE (a fraction of that level). The "touch" command shows the live
// numbers for tuning.
//
// This talks to the ESP-IDF touch driver directly instead of touchRead():
// in esp32 core 4.0.0, digitalPinToTouchChannel() checks SOC_TOUCH_SENSOR_NUM,
// which the newer IDF no longer defines, so it reports "Touch sensor not
// available on this chip" and touchRead() returns 0 for every pin. On the S3
// the touch channel number is the GPIO number, so no lookup is needed. The
// sample settings are the ones the core itself uses.

#include "driver/touch_sens.h"

#define TOUCH_PIN 4            // D3
#define TOUCH_RISE 0.04f       // fraction above the idle level that counts as a touch
#define TOUCH_HOLD_MS 60       // must stay touched this long (filters sparks)
#define TOUCH_POLL_MS 20

float g_touchBase = 0;
uint32_t g_touchRaw = 0;
bool g_touched = false;
static bool s_touchRising = false;
static unsigned long s_touchSince = 0, s_touchPollAt = 0;

static touch_sensor_handle_t s_touchSens = nullptr;
static touch_channel_handle_t s_touchChan = nullptr;
static bool s_touchOk = false;

static uint32_t touchValue() {
  if (!s_touchOk) return 0;
  uint32_t v = 0;
  touch_channel_read_data(s_touchChan, TOUCH_CHAN_DATA_TYPE_SMOOTH, &v);
  return v;
}

void touchInit() {
  touch_sensor_sample_config_t sample[1] = {
    TOUCH_SENSOR_V2_DEFAULT_SAMPLE_CONFIG(500, TOUCH_VOLT_LIM_L_0V5, TOUCH_VOLT_LIM_H_2V2)};
  touch_sensor_config_t sens = TOUCH_SENSOR_DEFAULT_BASIC_CONFIG(1, sample);
  touch_channel_config_t chan = {};
  chan.active_thresh[0] = 2000;                 // unused: we threshold ourselves
  chan.charge_speed = TOUCH_CHARGE_SPEED_7;
  chan.init_charge_volt = TOUCH_INIT_CHARGE_VOLT_DEFAULT;
  touch_sensor_filter_config_t filt = TOUCH_SENSOR_DEFAULT_FILTER_CONFIG();
  s_touchOk = touch_sensor_new_controller(&sens, &s_touchSens) == ESP_OK &&
              touch_sensor_new_channel(s_touchSens, TOUCH_PIN, &chan, &s_touchChan) == ESP_OK &&
              touch_sensor_config_filter(s_touchSens, &filt) == ESP_OK &&
              touch_sensor_enable(s_touchSens) == ESP_OK &&
              touch_sensor_start_continuous_scanning(s_touchSens) == ESP_OK;
  if (!s_touchOk) { Serial.println("[touch] init failed"); return; }
  delay(50); // let the smoothing filter fill
  uint64_t sum = 0;
  for (int i = 0; i < 16; i++) { sum += touchValue(); delay(5); }
  g_touchBase = sum / 16.0f;
  Serial.printf("[touch] idle level %.0f\n", g_touchBase);
}

// True once per touch, when it starts.
bool pollTouch(unsigned long now) {
  if (before(now, s_touchPollAt)) return false;
  s_touchPollAt = now + TOUCH_POLL_MS;
  if (!s_touchOk) return false;
  g_touchRaw = touchValue();
  bool over = g_touchRaw > g_touchBase * (1.0f + TOUCH_RISE);
  if (!over) {
    g_touched = s_touchRising = false;
    g_touchBase += (g_touchRaw - g_touchBase) * 0.01f; // follow slow drift (temperature, humidity)
    return false;
  }
  if (g_touched) return false;
  if (!s_touchRising) { s_touchRising = true; s_touchSince = now; return false; }
  if (now - s_touchSince < TOUCH_HOLD_MS) return false;
  g_touched = true;
  return true;
}
