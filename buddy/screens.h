// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// Full-screen cards that replace the eyes for a moment: messages, the clock,
// the knob, and the stats pages. All draw into the buffer only.

static const char* WEEKDAY3[] = {"Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"};
static const char* MONTH3[] = {"Jan", "Feb", "Mar", "Apr", "May", "Jun",
                               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"};
static const char WEEKDAY1[] = "SMTWTFS";

// Size 2 fits 10 characters across; anything longer drops to size 1.
void drawMessage(const char* msg) {
  uint8_t size = strlen(msg) <= 10 ? 2 : 1;
  drawCentered(msg, size);
}

void drawClockCard() {
  struct tm t;
  if (!timeNow(t)) { drawCentered("--:--", 2); return; }
  char hm[8], date[28];
  snprintf(hm, sizeof(hm), "%02d:%02d", t.tm_hour, t.tm_min);
  // With weather the month makes room for it: "Thu 18  4\xF8 rain" (0xF8 is CP437's degree sign).
  if (g_wxOk) snprintf(date, sizeof(date), "%s %d  %d\xF8 %s", WEEKDAY3[t.tm_wday], t.tm_mday, (int)lroundf(g_wxTemp), wxWord(g_wxCode));
  else snprintf(date, sizeof(date), "%s %d %s", WEEKDAY3[t.tm_wday], t.tm_mday, MONTH3[t.tm_mon]);
  drawCentered(hm, 2, 1);
  drawCentered(date, 1, 22);
}

// Knob card: the focus length and a slider showing where the knob is.
void drawKnobCard(int minutes, int pot) {
  char s[12];
  snprintf(s, sizeof(s), "%d min", minutes);
  drawCentered(s, 2, 2);
  display.drawRect(4, 24, 120, 6, SSD1306_WHITE);
  int w = map(constrain(minutes, FOCUS_MIN_MINUTES, FOCUS_MAX_MINUTES), FOCUS_MIN_MINUTES, FOCUS_MAX_MINUTES, 4, 116);
  display.fillRect(6, 26, w, 2, SSD1306_WHITE);
}

// Quick-timer card while the button is held and the knob turned.
void drawTimerCard(int minutes) {
  char s[12];
  drawTextAt(0, 0, 1, "TIMER");
  if (minutes <= 0) snprintf(s, sizeof(s), "off");
  else snprintf(s, sizeof(s), "%d min", minutes);
  drawCentered(s, 2, 8);
  drawCentered("let go to set", 1, 25);
}

// "1h40" or "25m".
static void fmtDur(char* out, size_t n, int minutes) {
  if (minutes >= 60) snprintf(out, n, "%dh%02d", minutes / 60, minutes % 60);
  else snprintf(out, n, "%dm", minutes);
}

// The day in three lines, shown in the evening (and by "summary").
void drawSummaryCard() {
  int s, m, p;
  todayCounts(s, m, p);
  char a[12], b[12], line[28];
  drawTextAt(0, 0, 1, "TODAY");
  if (g_firstSeenDay == todayNum() && g_firstSeenMin >= 0) {
    snprintf(line, sizeof(line), "since %02d:%02d", g_firstSeenMin / 60, g_firstSeenMin % 60);
    drawTextAt(128 - 6 * strlen(line), 0, 1, line);
  }
  fmtDur(a, sizeof(a), m);
  snprintf(line, sizeof(line), "focus %s  %d/%d", a, s, g_goal);
  drawTextAt(0, 12, 1, line);
  fmtDur(b, sizeof(b), todayDesk());
  snprintf(line, sizeof(line), "desk %s  %d pets", b, p);
  drawTextAt(0, 23, 1, line);
}

const int STATS_PAGES = 5;

static void pageDots(int page) {
  for (int i = 0; i < STATS_PAGES; i++) {
    int x = 128 - (STATS_PAGES - i) * 4;
    if (i == page) display.fillRect(x, 0, 2, 2, SSD1306_WHITE);
    else display.drawPixel(x, 1, SSD1306_WHITE);
  }
}

void drawStatsPage(int page) {
  char a[24], b[24];
  int ts, tm, tp;
  todayCounts(ts, tm, tp);
  switch (page) {
    case 0: { // today
      drawTextAt(0, 0, 1, "TODAY");
      snprintf(a, sizeof(a), "%d/%d", ts, g_goal);
      drawTextAt(0, 12, 2, a);
      snprintf(b, sizeof(b), "%d min", tm);
      drawTextAt(66, 4, 1, b);
      // One box per session of the goal, filled as they are done.
      int boxes = max((int)g_goal, ts);
      for (int i = 0; i < boxes && i < 10; i++) {
        int x = 66 + i * 6;
        if (i < ts) display.fillRect(x, 17, 4, 4, SSD1306_WHITE);
        else display.drawRect(x, 17, 4, 4, SSD1306_WHITE);
      }
      break;
    }
    case 1: { // last 7 days, bars of focused minutes
      drawTextAt(0, 0, 1, "WEEK");
      int today = todayNum();
      int mins[7], most = 30, sum = 0;
      for (int i = 0; i < 7; i++) {
        DayRec* r = today > 0 ? dayRec(today - 6 + i, false) : nullptr;
        mins[i] = r ? r->minutes : 0;
        if (i == 6) mins[i] = tm;
        most = max(most, mins[i]);
        sum += mins[i];
      }
      snprintf(a, sizeof(a), "%d.%dh", sum / 60, (sum % 60) / 6);
      drawTextAt(0, 14, 1, a);
      for (int i = 0; i < 7; i++) {
        int x = 44 + i * 12;
        int h = mins[i] ? max(1, mins[i] * 20 / most) : 0;
        display.fillRect(x, 22 - h, 8, h, SSD1306_WHITE);
        display.drawFastHLine(x, 23, 8, SSD1306_WHITE);
        if (today > 0) {
          display.setTextSize(1);
          display.setCursor(x + 1, 25);
          display.write(WEEKDAY1[weekdayOf(today - 6 + i)]);
        }
      }
      break;
    }
    case 2: { // streak
      drawTextAt(0, 0, 1, "STREAK");
      int st = streakNow();
      snprintf(a, sizeof(a), "%d %s", st, st == 1 ? "day" : "days");
      display.drawBitmap(0, 14, FLAME7, 7, 8, SSD1306_WHITE);
      drawTextAt(12, 12, 2, a);
      snprintf(b, sizeof(b), "best %u", g_bestStreak);
      drawTextAt(56, 0, 1, b);
      break;
    }
    case 3: { // pets and mood
      drawTextAt(0, 0, 1, "PETS");
      snprintf(a, sizeof(a), "%lu", (unsigned long)g_totalPets);
      display.drawBitmap(0, 17, HEART5, 5, 5, SSD1306_WHITE);
      drawTextAt(10, 12, 2, a);
      drawTextAt(76, 4, 1, "mood");
      display.drawRect(76, 15, 44, 6, SSD1306_WHITE);
      display.fillRect(78, 17, (int)(40 * g_mood / 100.0f), 2, SSD1306_WHITE);
      break;
    }
    default: { // where the dashboard is
      drawTextAt(0, 0, 1, "DASHBOARD");
      if (g_wifiUp) {
        drawTextAt(0, 11, 1, HOSTNAME ".local");
        drawTextAt(0, 21, 1, WiFi.localIP().toString().c_str());
      } else {
        drawTextAt(0, 14, 1, USE_WIFI ? "wifi not connected" : "wifi off");
      }
      break;
    }
  }
  pageDots(page);
}
