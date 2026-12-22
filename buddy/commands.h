// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// The status JSON and the command language shared by the serial console and
// the dashboard. Last of the behaviour files, so it can reach all of them.

// ---------------------------------------------------------------- status & commands

// A JSON string, escaped: text from the dashboard and the laptop can hold anything.
static void jsonStr(String& j, const char* s) {
  j += '"';
  for (; *s; s++) {
    char c = *s;
    if (c == '"' || c == '\\') { j += '\\'; j += c; }
    else if ((uint8_t)c < 32) { char b[8]; snprintf(b, sizeof b, "\\u%04x", c); j += b; }
    else j += c;
  }
  j += '"';
}

// The chat page's conversation, oldest first.
String chatJson() {
  String j;
  j.reserve(200 + g_chatCount * 120);
  j += "{\"seq\":"; j += g_chatSeq; j += ",\"msgs\":[";
  int start = (g_chatHead - g_chatCount + CHAT_N) % CHAT_N;
  for (int k = 0; k < g_chatCount; k++) {
    const ChatMsg& m = g_chat[(start + k) % CHAT_N];
    if (k) j += ',';
    j += "{\"you\":"; j += m.fromYou ? "true" : "false";
    j += ",\"photo\":"; j += m.photo;
    j += ",\"text\":"; jsonStr(j, m.text); j += '}';
  }
  j += "]}";
  return j;
}

String stateJson(unsigned long now) {
  int s, m, p;
  todayCounts(s, m, p);
  long rem = (g_state == ST_FOCUS || g_state == ST_BREAK) ? (long)(remainingMs(now) / 1000) : 0;
  char tbuf[8] = "";
  struct tm t;
  if (timeNow(t)) snprintf(tbuf, sizeof(tbuf), "%02d:%02d", t.tm_hour, t.tm_min);

  String j;
  j.reserve(3900);   // the answer alone can be 400 characters
  j += "{\"state\":\"";            j += STATE_NAME[g_state];
  j += "\",\"remaining\":";        j += rem;
  j += ",\"phase_min\":";          j += g_phaseMinutes;
  j += ",\"phase_s\":";            j += (long)(g_phaseLenMs / 1000);
  j += ",\"focus_min\":";          j += g_focusMinutes;
  j += ",\"goal\":";               j += g_goal;
  j += ",\"today\":{\"sessions\":"; j += s;
  j += ",\"minutes\":";            j += m;
  j += ",\"pets\":";               j += p;
  j += ",\"desk\":";               j += todayDesk();
  j += ",\"longest_sit\":";        j += g_longestSitDay == todayNum() ? g_longestSit : 0;
  j += ",\"first_seen\":\"";
  if (seenToday() && g_firstSeenMin >= 0) {
    char fs[8];
    snprintf(fs, sizeof fs, "%02d:%02d", g_firstSeenMin / 60, g_firstSeenMin % 60);
    j += fs;
  }
  j += "\"},\"streak\":";            j += streakNow();
  j += ",\"best\":";               j += g_bestStreak;
  j += ",\"sessions_total\":";     j += g_totalSessions;
  j += ",\"minutes_total\":";      j += g_totalMinutes;
  j += ",\"pets_total\":";         j += g_totalPets;
  j += ",\"mood\":";               j += (int)g_mood;
  j += ",\"sulk\":";               j += g_sulking ? "true" : "false";
  j += ",\"sulk_pats\":";          j += g_sulkPats;
  j += ",\"ignored_min\":";        j += g_ignoredMin;
  j += ",\"gaming\":";             j += g_gaming ? "true" : "false";
  j += ",\"attention\":";          j += g_attention ? "true" : "false";
  j += ",\"panel\":";              j += g_panelOn ? "true" : "false";
  j += ",\"expr\":\"";             j += EXPR_NAME[talking(now) ? talkExpr(now) : before(now, g_reactUntil) ? g_reactExpr : baseExpr()];   // as face.h draws it
  j += "\",\"cam\":";              j += g_camOk ? "true" : "false";
  j += ",\"present\":";            j += present(now) ? "true" : "false";
  j += ",\"dark\":";               j += g_dark ? "true" : "false";
  j += ",\"light\":";              j += (int)g_light;
  j += ",\"motion_age_s\":";       j += g_lastMotionAt ? (long)(sinceMs(now, g_lastMotionAt) / 1000) : -1;
  j += ",\"present_age_s\":";      j += g_lastPresenceAt ? (long)(sinceMs(now, g_lastPresenceAt) / 1000) : -1;
  j += ",\"motion_x\":";           j += String((float)g_motionX, 2);
  j += ",\"sitting_min\":";        j += g_seenMotionAt ? (long)((sinceMs(now, g_sitSince)) / 60000) : -1;
  j += ",\"mic\":";                j += g_micOk ? "true" : "false";
  j += ",\"mic_db\":";             j += String((float)g_micDb, 1);
  j += ",\"mic_base\":";           j += String((float)g_micBase, 1);
  j += ",\"mic_quiet\":";          j += String((float)g_micQuiet, 1);
  j += ",\"sound\":";              j += String((float)g_soundFrac, 2);
  j += ",\"ldr\":";                j += (int)g_ldr;
  j += ",\"volume\":";             j += g_volume;
  j += ",\"chip_c\":";             j += isnan(g_chipC) ? String("null") : String(g_chipC, 1);
  j += ",\"chip_max_c\":";         j += isnan(g_chipMaxC) ? String("null") : String(g_chipMaxC, 1);
  j += ",\"hot\":";                j += g_hot ? "true" : "false";
  j += ",\"hot_c\":";              j += CHIP_HOT_C;
  j += ",\"led_on\":";             j += g_ledOn ? "true" : "false";
  char hex[8];
  snprintf(hex, sizeof hex, "#%02x%02x%02x", g_ledColor[0], g_ledColor[1], g_ledColor[2]);
  j += ",\"led\":\"";              j += hex;
  j += "\",\"bright\":";           j += g_brightSet;
  j += ",\"bright_now\":";         j += (int)(g_brightNow * 100 + 0.5f);
  j += ",\"scene\":\"";            j += SCENE_NAME[g_scene];
  j += "\",\"timer\":{\"left\":";  j += g_qtLen ? (long)(sinceMs(g_qtUntil, now) / 1000) : 0;
  j += ",\"len\":";                j += (long)(g_qtLen / 1000);
  j += ",\"ringing\":";            j += g_qtRinging ? "true" : "false";
  j += ",\"label\":";              jsonStr(j, g_qtLabel);
  j += "},\"mute_s\":";            j += mutedNow(now) ? (long)(sinceMs(g_muteUntil, now) / 1000) : 0;
  j += ",\"eye_break\":";         j += g_eyeBreakUntil ? "true" : "false";
  j += ",\"weather\":{\"set\":";   j += HAVE_WEATHER ? "true" : "false";
  j += ",\"ok\":";                 j += g_wxOk ? "true" : "false";
  if (g_wxOk) {
    j += ",\"temp\":";  j += String((float)g_wxTemp, 1);
    j += ",\"max\":";   j += String((float)g_wxMax, 1);
    j += ",\"min\":";   j += String((float)g_wxMin, 1);
    j += ",\"rain\":";  j += (int)g_wxRain;
    j += ",\"word\":\""; j += wxWord(g_wxCode); j += "\"";
  }
  j += "},\"settings\":{\"glow\":"; j += g_set.glow ? "true" : "false";
  j += ",\"scenes\":";             j += g_set.scenes ? "true" : "false";
  j += ",\"water\":";              j += g_set.water ? "true" : "false";
  j += ",\"lunch\":";              j += g_set.lunch ? "true" : "false";
  j += ",\"eyes\":";               j += g_set.eyeBreaks ? "true" : "false";
  j += ",\"evening\":";            j += g_set.evening ? "true" : "false";
  j += ",\"brain\":";              j += g_set.brain ? "true" : "false";
  j += ",\"scenesound\":";         j += g_set.sceneSounds ? "true" : "false";
  j += ",\"voice\":";              j += g_set.voice ? "true" : "false";
  j += ",\"quiet_from\":";         j += g_set.quietFrom;
  j += ",\"quiet_to\":";           j += g_set.quietTo;
  j += "},\"brain\":{\"connected\":"; j += brainConnected(now) ? "true" : "false";
  j += ",\"seen_s\":";             j += g_brainSeenAt ? (long)(sinceMs(now, g_brainSeenAt) / 1000) : -1;
  j += ",\"warm_s\":";             j += g_warmAt ? (long)(sinceMs(now, g_warmAt) / 1000) : -1;
  j += ",\"loaded\":";             j += g_brainLoaded ? "true" : "false";
  j += ",\"busy\":";               j += g_brainBusy ? "true" : "false";
  j += ",\"model\":";              jsonStr(j, g_brainModel);
  j += ",\"note\":";               jsonStr(j, g_brainNote);
  j += ",\"lines\":{";
  for (int k = 0; k < LK_COUNT; k++) {
    if (k) j += ',';
    j += '"'; j += LINE_KIND_NAME[k]; j += "\":"; j += g_lineN[k];
  }
  j += "}},\"ask\":{\"id\":";      j += g_askId;
  j += ",\"open\":";               j += g_askOpen ? "true" : "false";
  j += ",\"look\":";               j += g_askLook ? "true" : "false";
  j += ",\"web\":";                j += g_askWeb ? "true" : "false";
  j += ",\"voice\":";              j += g_askVoice ? "true" : "false";
  j += ",\"text\":";               jsonStr(j, g_askText);
  j += "},\"reply\":{\"id\":";     j += g_replyId;
  j += ",\"text\":";               jsonStr(j, g_replyText);
  j += "},\"chat_seq\":";          j += g_chatSeq;
  j += ",\"listening\":";          j += g_listening ? "true" : "false";
  j += ",\"mic\":";                j += g_micLaptop ? "\"laptop\"" : "\"buddy\"";
  j += ",\"mode\":";               jsonStr(j, g_modeName);
  j += ",\"talking\":";            j += talking(g_now) ? "true" : "false";
  j += ",\"rec_seq\":";            j += g_recSeq;
  j += ",\"listen_seq\":";         j += g_listenSeq;
  j += ",\"waves\":";              j += g_waveCount;
  j += ",\"peeks\":";              j += g_peekCount;
  j += ",\"hearing\":";            jsonStr(j, g_hearing);
  j += ",\"snap\":{\"seq\":";     j += g_snapSeq;
  j += ",\"state\":";              j += g_snapState;
  j += '}';
  j += ",\"build\":\"" __DATE__ " " __TIME__ "\"";
  j += ",\"music\":";              j += g_music ? "true" : "false";
  j += ",\"claps\":";              j += g_clapCount;
  j += ",\"time\":\"";             j += tbuf;
  j += "\",\"uptime\":";           j += now / 1000;
  j += ",\"rssi\":";               j += g_wifiUp ? WiFi.RSSI() : 0;
  j += ",\"heap\":";               j += ESP.getFreeHeap();
  j += ",\"week\":[";
  int today = todayNum();
  for (int i = 0; i < 7; i++) {
    int day = today - 6 + i;
    DayRec* r = today > 0 ? dayRec(day, false) : nullptr;
    int dm = r ? r->minutes : 0, ds = r ? r->sessions : 0, dk = r ? r->desk : 0;
    if (i == 6) { dm = m; ds = s; }
    if (i) j += ",";
    j += "{\"d\":\"";
    j += today > 0 ? WEEKDAY1[weekdayOf(day)] : '?';
    j += "\",\"m\":"; j += dm;
    j += ",\"s\":";   j += ds;
    j += ",\"k\":";   j += dk;
    j += "}";
  }
  j += "]}";
  return j;
}

// The command came from the page without the login (web.h): nothing that listens or looks.
bool g_cmdOpen = false;

// One command language for the serial console and the dashboard's API, so
// everything the buttons can do can also be scripted and tested. Returns a
// short reply; replies that start with "error" mean nothing happened.
String runCommand(String line, unsigned long now) {
  line.trim();
  String cmd = line, arg;
  int sp = line.indexOf(' ');
  if (sp > 0) { cmd = line.substring(0, sp); arg = line.substring(sp + 1); arg.trim(); }
  cmd.toLowerCase();

  if (cmd == "state") return stateJson(now);
  if (cmd == "game") {
    if (arg != "on" && arg != "off") return "error: game on|off";
    gameMode(now, arg == "on");
    return "ok";
  }
  if (cmd == "focus") {
    if (asleep()) wake(now, "command");
    if (arg.startsWith("s")) { // "s20": a 20-second practice session, for testing
      long sec = arg.substring(1).toInt();
      if (sec < 1 || sec > 3600) return "error: seconds 1-3600";
      startFocus(now, sec * 1000UL, (int)(sec / 60));
      return "ok";
    }
    int mins = arg.length() ? arg.toInt() : g_focusMinutes;
    if (mins < 1 || mins > 180) return "error: minutes 1-180";
    startFocus(now, (unsigned long)mins * MINUTE_MS, mins);
    return "ok";
  }
  if (cmd == "stop") {
    if (g_state == ST_FOCUS) cancelFocus(now);
    else if (asleep()) wake(now, "command");
    else goIdle(now);
    return "ok";
  }
  if (cmd == "skip") {
    if (g_state == ST_FOCUS) {
      // Ending early counts what was actually done, nothing more (and under
      // 5 minutes, nothing at all).
      g_phaseMinutes = min(g_phaseMinutes, (int)(sinceMs(now, g_stateAt) / MINUTE_MS));
      finishFocus(now);
    }
    else if (g_state == ST_CELEBRATE) startBreak(now);
    else if (g_state == ST_BREAK) endBreak(now);
    else if (g_state == ST_WAITING) goIdle(now);
    else return "error: nothing to skip";
    return "ok";
  }
  if (cmd == "pet") { pet(now); return "ok"; }
  if (cmd == "goal") {
    int n = arg.toInt();
    if (n < 1 || n > 12) return "error: goal 1-12";
    g_goal = n;
    statsSave();
    return "ok";
  }
  if (cmd == "event") {
    String type = arg, text;
    int s2 = arg.indexOf(' ');
    if (s2 > 0) { type = arg.substring(0, s2); text = arg.substring(s2 + 1); }
    type.toLowerCase();
    return claudeEvent(now, type, text) ? "ok" : "error: unknown event";
  }
  if (cmd == "say") return claudeEvent(now, "say", arg) ? "ok" : "error";
  if (cmd == "stats") {
    if (asleep()) wake(now, "command");
    g_page = constrain(arg.toInt(), 0, STATS_PAGES - 1);
    g_pageAt = now;
    enter(ST_STATS, now);
    return "ok";
  }
  if (cmd == "glance") { g_glanceUntil = now + 4000; return "ok"; }
  if (cmd == "expr") {
    String name = arg;
    long ms = 3000;
    int s2 = arg.indexOf(' ');
    if (s2 > 0) { name = arg.substring(0, s2); ms = arg.substring(s2 + 1).toInt(); }
    for (int i = 0; i < EXPR_COUNT; i++) {
      if (name == EXPR_NAME[i]) { react((Expr)i, ms > 0 ? ms : 3000, now); return "ok"; }
    }
    return "error: unknown expression";
  }
  if (cmd == "anim") {
    if (arg == "yawn")    { startAnim(ANIM_YAWN, 1600, now); return "ok"; }
    if (arg == "stretch") { startAnim(ANIM_STRETCH, 6000, now); return "ok"; }
    if (arg == "nom")     { startAnim(ANIM_NOM, 900, now); return "ok"; }
    if (arg == "hop")     { hop(3); return "ok"; }
    if (arg == "breathe" && g_state == ST_BREAK) { // same as pressing during a break
      g_breathing = true;
      startAnim(ANIM_BREATHE, BREATH_PHASE_MS * 4 * BREATH_CYCLES, now);
      return "ok";
    }
    return "error: yawn, stretch, nom, hop, or breathe (during a break)";
  }
  if (cmd == "fx") {
    if (arg == "hearts")   { spawnHearts(5); return "ok"; }
    if (arg == "confetti") { spawnConfetti(20); return "ok"; }
    if (arg == "firework") { spawnFirework(64, 12, 24); return "ok"; }
    if (arg == "z")        { spawnZ(); return "ok"; }
    if (arg == "note")     { spawnNote(); return "ok"; }
    return "error: hearts, confetti, firework, z or note";
  }
  if (cmd == "sim") {
    g_simUntil = now + 120000;
    if (arg == "away")       { g_simPresent = 0; g_lastInputAt = now - AWAY_AFTER_MS - 1; }
    else if (arg == "here")  { g_simPresent = 1; }
    else if (arg == "dark")  { g_simDark = 1; }
    else if (arg == "light") { g_simDark = 0; }
    else if (arg == "move")  { g_simPresent = -1; g_lastMotionAt = now; g_lastBigMotionAt = now; g_motionX = frand(-1, 1); }
    else if (arg == "spike") { onSpike(now); }
    else if (arg == "clap2") { onDoubleClap(now); }
    else if (arg == "wave")  { onWave(now); }
    else if (arg == "peek")  { onPeekaboo(now); }
    else if (arg == "shh")   { onShh(now); }
    else if (arg == "sulk")  { startSulk(now); }
    else if (arg == "talk" || arg.startsWith("talk ")) {   // the talking face for 6 s; "sim talk zen"
      strlcpy(g_talkSimMode, arg.length() > 5 ? arg.c_str() + 5 : "", sizeof g_talkSimMode);
      g_talkSimUntil = now + 6000;
      g_feelExpr = -1;
    }
    else if (arg == "sit")   { g_sitSince = now - SIT_NUDGE_MS - 1; g_seenMotionAt = now; g_snoozeUntil = 0; g_lastMotionAt = now; }
    else if (arg == "off")   { g_simPresent = g_simDark = -1; g_simUntil = 0; }
    else return "error: away, here, dark, light, move, spike, clap2, wave, peek, shh, talk [mode], sulk, sit or off";
    return "ok";
  }
  if (cmd == "touch") {
    char b[80];
    snprintf(b, sizeof b, "raw %u, idle %.0f, touch above %.0f, %s", (unsigned)g_touchRaw,
             g_touchBase, g_touchBase * (1.0f + TOUCH_RISE), g_touched ? "touched" : "not touched");
    return b;
  }
  if (cmd == "light") {
    char b[64];
    snprintf(b, sizeof b, "photoresistor %.0f of 4095 (%.0f%%), camera %d", g_ldr, g_ldr / 40.95f, (int)g_light);
    return b;
  }
  if (cmd == "volume") {
    if (!arg.length()) return String(g_volume);
    int v = arg.toInt();
    if (v < 0 || v > 3 || !isDigit(arg[0])) return "error: volume 0-3 (0 is off)";
    soundSetVolume(v);
    soundPlay(SND_PET, now, true); // so you hear the new level
    return "ok";
  }
  if (cmd == "play") {
    const Note* n = soundByName(arg);
    if (!n) {
      String names;
      for (const NamedSound& s : SOUNDS) { names += ' '; names += s.name; }
      return "error: sounds:" + names;
    }
    soundPlay(n, now, true);
    return "ok";
  }
  if (cmd == "led") {
    if (arg == "on" || arg == "off") { ledSetOn(arg == "on"); return "ok"; }
    if (arg == "test") { g_ledTestUntil = now + 21000; return "ok"; }
    if (!arg.length()) {
      char b[48];
      snprintf(b, sizeof b, "%s, showing %u %u %u", g_ledOn ? "on" : "off", g_ledColor[0], g_ledColor[1], g_ledColor[2]);
      return b;
    }
    int r, g, b;
    if (sscanf(arg.c_str(), "%d %d %d", &r, &g, &b) == 3) {  // hold a colour, to tune the mix
      g_ledManual[0] = constrain(r, 0, 255);
      g_ledManual[1] = constrain(g, 0, 255);
      g_ledManual[2] = constrain(b, 0, 255);
      g_ledManualUntil = now + 10000;
      return "ok";
    }
    return "error: led on | off | test | R G B (0-255, held 10 s)";
  }
  if (cmd == "bright") {
    if (!arg.length()) {
      char b[48];
      snprintf(b, sizeof b, "%s, now %d%%", g_brightSet < 0 ? "follows the room" : "fixed", (int)(g_brightNow * 100 + 0.5f));
      return b;
    }
    if (arg == "auto") { brightSet(-1); return "ok"; }
    int v = arg.toInt();
    if (!isDigit(arg[0]) || v > 100) return "error: bright auto | 0-100";
    brightSet(v);
    return "ok";
  }
  if (cmd == "temp") {
    if (isnan(g_chipC)) return "error: no reading yet";
    char b[64];
    snprintf(b, sizeof b, "chip %.1f C, hottest %.1f, warns above %d", g_chipC, g_chipMaxC, CHIP_HOT_C);
    return b;
  }
  if (cmd == "scene") {
    for (int i = 1; i < SC_COUNT; i++) {
      if (arg == SCENE_NAME[i]) {
        if (asleep()) wake(now, "command");
        if (g_state != ST_IDLE) goIdle(now);
        startScene((Scene)i, now, true);
        g_sceneInputAt = g_lastInputAt;
        return "ok";
      }
    }
    String names;
    for (int i = 1; i < SC_COUNT; i++) { names += ' '; names += SCENE_NAME[i]; }
    return "error: scenes:" + names;
  }
  if (cmd == "timer") {
    if (!arg.length()) {
      if (g_qtRinging) return "ringing";
      if (!g_qtLen) return "no timer";
      return String(sinceMs(g_qtUntil, now) / 1000) + " s left";
    }
    // "timer 20 laundry": the words after the minutes are what it says when it rings.
    int mins = arg == "off" ? 0 : arg.toInt();
    if (arg != "off" && (mins < 1 || mins > 180)) return "error: timer 1-180 [label] | off";
    int sp = arg.indexOf(' ');
    String label = sp > 0 ? arg.substring(sp + 1) : "";
    label.trim();
    char clean[SCREEN_CHARS + 1] = "";
    if (label.length() && !cleanLine(label.substring(0, SCREEN_CHARS), clean, sizeof clean)) clean[0] = 0;
    setQuickTimer(now, mins, clean);
    return "ok";
  }
  if (cmd == "mute") {
    if (!arg.length()) return mutedNow(now) ? String(sinceMs(g_muteUntil, now) / 60000 + 1) + " min left" : "not muted";
    int mins = arg == "off" ? 0 : arg.toInt();
    if (arg != "off" && (mins < 1 || mins > 600)) return "error: mute 1-600 (minutes) | off";
    g_muteUntil = mins ? now + (unsigned long)mins * 60000UL : 0;
    return "ok";
  }
  if (cmd == "summary") { showSummary(now); return "ok"; }
  if (cmd == "listen") {
    if (arg == "stop") { listenEnd(now, true); return "ok"; }
    if (g_cmdOpen) return "error: login required";
    return listenStart(now, true) ? "listening: talk now, it stops after a pause" : "can't listen now";
  }
  if (cmd == "ask" || cmd == "look") {
    if (cmd == "ask" && !arg.length()) return "error: ask TEXT";
    if (cmd == "look" && g_cmdOpen) return "error: login required";
    laptopAsk(arg.length() ? arg : String("what's this?"), now, cmd == "look", g_cmdOpen);
    return brainConnected(now) && g_set.brain ? "asked" : "asked, but the laptop's brain isn't running";
  }
  if (cmd == "lines") {
    String r = brainConnected(now) ? "brain connected" : "brain not connected";
    for (int k = 0; k < LK_COUNT; k++) {
      r += "\n"; r += LINE_KIND_NAME[k]; r += ":";
      for (int i = 0; i < g_lineN[k]; i++) { r += "\n  "; r += g_lines[k][i]; }
    }
    return r;
  }
  if (cmd == "motion") {
    // Newest first: when, how big, where (from the buddy's view), and whether it counted.
    static const char* KIND[] = {"counted", "too small", "own light"};
    String r = "last movements (presence needs " + String(PRESENCE_MIN_CELLS) + "+ cells or two within 20 s):";
    int n = g_mlogCount, head = g_mlogHead;
    for (int k = 0; k < n && k < 20; k++) {
      const MotionLog& e = g_mlog[(head - 1 - k + MLOG_N) % MLOG_N];
      char line[80];
      snprintf(line, sizeof line, "\n%6lus ago  %3d cells  %-5s %-6s  %s", sinceMs(now, e.at) / 1000, e.cells,
               e.x < -30 ? "left" : e.x > 30 ? "right" : "mid", e.y < -30 ? "top" : e.y > 30 ? "bottom" : "middle",
               KIND[e.kind]);
      r += line;
    }
    if (!n) r += " none yet";
    r += "\nwaves: " + String(g_waveCount) + " seen, most swings in " + String(WAVE_WINDOW_MS / 1000.0f, 1) +
         " s: " + String(g_waveBest) + " (a wave needs " + String(WAVE_SWINGS) + ")";
    g_waveBest = 0;
    return r;
  }
  if (cmd == "weather") {
    if (!HAVE_WEATHER) return "error: no location (WEATHER_LAT / WEATHER_LON in secrets.h)";
    if (arg == "refresh") return weatherRefresh() ? "ok" : "error: asked less than 10 minutes ago, try later";
    if (!g_wxOk) return "no reading yet";
    char b[64];
    snprintf(b, sizeof b, "%.0f C %s, %.0f-%.0f, rain %d%%", (float)g_wxTemp, wxWord(g_wxCode),
             (float)g_wxMin, (float)g_wxMax, (int)g_wxRain);
    return b;
  }
  if (cmd == "set") {
    String name = arg, val;
    int s2 = arg.indexOf(' ');
    if (s2 > 0) { name = arg.substring(0, s2); val = arg.substring(s2 + 1); val.trim(); }
    bool on = val == "on";
    if (val != "on" && val != "off" && name != "quiet")
      return "error: set glow|scenes|scenesound|water|lunch|eyes|evening|brain|voice on|off, or set quiet FROM TO (hours)";
    if (name == "glow") g_set.glow = on;
    else if (name == "scenes") g_set.scenes = on;
    else if (name == "water") g_set.water = on;
    else if (name == "lunch") g_set.lunch = on;
    else if (name == "eyes") g_set.eyeBreaks = on;
    else if (name == "evening") g_set.evening = on;
    else if (name == "brain") g_set.brain = on;
    else if (name == "scenesound") g_set.sceneSounds = on;
    else if (name == "voice") g_set.voice = on;
    else if (name == "quiet") {
      int a, b;
      if (sscanf(val.c_str(), "%d %d", &a, &b) != 2 || a < 0 || a > 23 || b < 0 || b > 23)
        return "error: set quiet FROM TO, hours 0-23 (equal = never quiet)";
      g_set.quietFrom = a;
      g_set.quietTo = b;
    } else return "error: unknown setting";
    settingsSave();
    return "ok";
  }
  if (cmd == "resetstats") {
    if (arg != "yes") return "error: this erases every session, streak and pet; send \"resetstats yes\"";
    statsReset();
    return "ok";
  }
  if (cmd == "help") {
    return "state | focus [min|sNN] | stop | skip | pet | goal N | event TYPE [text] | say TEXT | "
           "stats [page] | glance | expr NAME [ms] | anim NAME | fx NAME | sim WHAT | volume [0-3] | play NAME | "
           "led [on|off|test|R G B] | bright [auto|0-100] | temp | touch | light | scene NAME | "
           "timer N [label]|off | mute N|off | summary | motion | ask TEXT | look [TEXT] | listen [stop] | lines | weather [refresh] | "
           "set NAME on|off | set quiet FROM TO | game on|off | resetstats yes";
  }
  return "error: unknown command (try help)";
}
