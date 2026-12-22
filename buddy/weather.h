// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// Today's weather from Open-Meteo (free, no account or key), for the morning
// greeting and the clock card. It needs a location: WEATHER_LAT and
// WEATHER_LON in secrets.h (see secrets.h.example), city-level is plenty.
// Without them this whole file does nothing.
//
// Fetched in its own task on core 0, because a TLS handshake takes a second
// or two and the eyes must not stall for it. Polite to a free service: every
// 30 minutes (48 requests a day; Open-Meteo's free tier allows 10,000), one
// request per try and no retry loop, a failure backs off 5, 10, 20, 40 then
// 60 minutes, and "weather refresh" is honoured at most once in 10 minutes. The
// certificate is not checked (setInsecure): the worst a forged answer could
// do is show the wrong weather, and it saves pinning a CA that will change.

#if USE_WIFI && defined(WEATHER_LAT) && defined(WEATHER_LON)
#define HAVE_WEATHER 1
#else
#define HAVE_WEATHER 0
#endif

volatile bool  g_wxOk = false;
volatile float g_wxTemp = 0, g_wxMax = 0, g_wxMin = 0;
volatile int   g_wxCode = -1, g_wxRain = 0;   // WMO weather code; today's highest chance of rain, %
volatile unsigned long g_wxAt = 0;            // millis() of the last good fetch
volatile bool  g_wxRefresh = false;           // "weather refresh" asks for one now
volatile unsigned long g_wxTriedAt = 0;       // millis() of the last request, good or not
const unsigned long WX_EVERY_MS = 30 * 60000UL, WX_MIN_GAP_MS = 10 * 60000UL;

// "weather refresh": false when the last request was under 10 minutes ago.
bool weatherRefresh() {
  if (g_wxTriedAt && millis() - g_wxTriedAt < WX_MIN_GAP_MS) return false;
  g_wxRefresh = true;
  return true;
}

// WMO weather codes in a word that fits the clock card.
const char* wxWord(int code) {
  if (code < 0) return "?";
  if (code == 0) return "clear";
  if (code <= 2) return "fair";
  if (code == 3) return "cloudy";
  if (code <= 48) return "fog";
  if (code <= 57) return "drizzle";
  if (code <= 67) return "rain";
  if (code <= 77) return "snow";
  if (code <= 82) return "showers";
  if (code <= 86) return "snow";
  return "storm";
}

#if HAVE_WEATHER
static bool wxFetch() {
  WiFiClientSecure tls;
  tls.setInsecure();
  HTTPClient http;
  http.setTimeout(8000);
  String url = String("https://api.open-meteo.com/v1/forecast?latitude=") + WEATHER_LAT +
               "&longitude=" + WEATHER_LON +
               "&current=temperature_2m,weather_code"
               "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max"
               "&timezone=auto&forecast_days=1";
  if (!http.begin(tls, url)) return false;
  int code = http.GET();
  if (code != 200) {
    Serial.printf("[weather] HTTP %d\n", code);
    http.end();
    return false;
  }
  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, http.getString());
  http.end();
  if (err) { Serial.printf("[weather] bad JSON: %s\n", err.c_str()); return false; }
  g_wxTemp = doc["current"]["temperature_2m"] | 0.0f;
  g_wxCode = doc["current"]["weather_code"] | -1;
  g_wxMax  = doc["daily"]["temperature_2m_max"][0] | 0.0f;
  g_wxMin  = doc["daily"]["temperature_2m_min"][0] | 0.0f;
  g_wxRain = doc["daily"]["precipitation_probability_max"][0] | 0;
  g_wxOk = g_wxCode >= 0;
  g_wxAt = millis();
  Serial.printf("[weather] %.0f C %s (%.0f..%.0f, rain %d%%)\n", (float)g_wxTemp, wxWord(g_wxCode),
                (float)g_wxMin, (float)g_wxMax, (int)g_wxRain);
  return g_wxOk;
}

static void wxTask(void*) {
  unsigned long backoff = 5 * 60000UL;
  for (;;) {
    if (WiFi.status() != WL_CONNECTED) { vTaskDelay(pdMS_TO_TICKS(5000)); continue; }
    g_wxTriedAt = millis();
    bool ok = wxFetch();
    unsigned long wait = ok ? WX_EVERY_MS : backoff;
    backoff = ok ? 5 * 60000UL : min(backoff * 2, 60 * 60000UL);
    unsigned long start = millis();
    while (millis() - start < wait && !g_wxRefresh) vTaskDelay(pdMS_TO_TICKS(1000));
    g_wxRefresh = false;
  }
}
#endif

void weatherInit() {
#if HAVE_WEATHER
  xTaskCreatePinnedToCore(wxTask, "wx", 10240, nullptr, 1, nullptr, 0);
#endif
}
