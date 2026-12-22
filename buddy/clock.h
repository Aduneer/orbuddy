// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// WiFi and wall-clock time. Connecting never blocks: the eyes are up and
// working from the first frame, and the clock and dashboard join in when the
// network does. Without WiFi everything except those two still works.

bool g_wifiUp      = false;
bool g_wifiEverUp  = false;
bool g_timeValid   = false;
bool g_sntpStarted = false;
unsigned long g_wifiCheckAt = 0;

void wifiStart() {
  // The time zone goes in first, before any network. A reset (a flash, the
  // button) keeps the chip's clock running, so the time counts as set from
  // the first loop: without the zone, those first seconds were UTC and the
  // day's first sighting was saved an hour early.
  setenv("TZ", TZ_INFO, 1);
  tzset();
#if USE_WIFI
  // The hostname has to be set before the interface comes up, or the DHCP
  // request goes out under the default "esp32s3-XXXXXX".
  WiFi.setHostname(HOSTNAME);
  WiFi.mode(WIFI_STA);
  // Mains powered, and modem sleep adds 100+ ms to every dashboard request.
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.printf("[wifi] connecting to \"%s\"\n", WIFI_SSID);
#endif
}

// Call every loop. Returns true once, on the loop where the first connection
// comes up, so the caller can start the things that need a network.
bool serviceWifi(unsigned long now) {
#if USE_WIFI
  if (now - g_wifiCheckAt < 500) return false;
  g_wifiCheckAt = now;
  bool up = WiFi.status() == WL_CONNECTED;
  bool first = false;
  if (up && !g_wifiUp) {
    Serial.printf("[wifi] up: %s (%s.local), rssi %d dBm\n",
                  WiFi.localIP().toString().c_str(), HOSTNAME, HOSTNAME, WiFi.RSSI());
    if (!g_sntpStarted) {
      // SNTP needs the network stack up, so it starts here rather than in setup().
      configTzTime(TZ_INFO, NTP_1, NTP_2);
      g_sntpStarted = true;
    }
    first = !g_wifiEverUp;
    g_wifiEverUp = true;
  } else if (!up && g_wifiUp) {
    Serial.println("[wifi] lost, reconnecting");
  }
  g_wifiUp = up;
  if (!g_timeValid && time(nullptr) > 1700000000) {
    g_timeValid = true;
    Serial.println("[time] clock set");
  }
  return first;
#else
  return false;
#endif
}

bool timeNow(struct tm& t) {
  if (!g_timeValid) return false;
  time_t now = time(nullptr);
  localtime_r(&now, &t);
  return true;
}

// Days since 1970-01-01 for a civil date (Howard Hinnant's algorithm), so
// "yesterday" is just day - 1 with no month or leap-year arithmetic.
int32_t daysFromCivil(int y, unsigned m, unsigned d) {
  y -= m <= 2;
  const int era = (y >= 0 ? y : y - 399) / 400;
  const unsigned yoe = (unsigned)(y - era * 400);
  const unsigned doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
  const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  return era * 146097 + (int)doe - 719468;
}

// Today's local day number, or -1 while the clock is unknown.
int todayNum() {
  struct tm t;
  if (!timeNow(t)) return -1;
  return daysFromCivil(t.tm_year + 1900, t.tm_mon + 1, t.tm_mday);
}

// 0 = Sunday. 1970-01-01 was a Thursday.
int weekdayOf(int day) { return (day + 4) % 7; }

bool lateNight() {
  struct tm t;
  if (!timeNow(t)) return false;
  return t.tm_hour >= LATE_FROM_HOUR && t.tm_hour < LATE_UNTIL_HOUR;
}
