// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// The link to the optional brain on the laptop (../brain/buddy_brain.py): a
// small LLM that writes fresh lines for it and answers when you talk to it on
// the dashboard. The buddy never calls the laptop. The laptop polls
// /api/state and posts back:
//   POST /api/brain?on=1&loaded=1&model=...   a heartbeat every few seconds
//   POST /api/lines?kind=idle                  a batch of lines, one per body line
//   POST /api/reply?id=N&text=...              the answer to what you asked
// No laptop, or "set brain off": no lines, and it falls back to its own words.
// This file is only the data; brain.h and life.h decide when to use it.

enum LineKind : uint8_t { LK_IDLE, LK_GREET, LK_PET, LK_EVENING, LK_COUNT };
static const char* LINE_KIND_NAME[] = {"idle", "greet", "pet", "evening"};
const int LINES_PER_KIND = 8;
const int SCREEN_CHARS = 21;                 // one line of the small font: 128 / 6 pixels

char g_lines[LK_COUNT][LINES_PER_KIND][SCREEN_CHARS + 1];
uint8_t g_lineN[LK_COUNT] = {0};

unsigned long g_brainSeenAt = 0;         // last heartbeat
bool g_brainOn = false, g_brainLoaded = false, g_brainBusy = false;
char g_brainModel[40] = "";

// One question at a time: you ask on the dashboard (or "ask" in the console),
// the laptop picks it up from /api/state and answers by id.
uint16_t g_askId = 0;
char g_askText[200] = "";
unsigned long g_askAt = 0;
bool g_askOpen = false;                  // waiting for the answer
bool g_askLook = false;                  // "What's this?": the laptop should take a photo and look
bool g_askVoice = false;                 // spoken: the laptop fetches /api/rec and sends back what it heard
bool g_askWeb = false;                   // typed on the page without the login: anyone on the WiFi, so the laptop only chats
bool g_askNew = false;                   // brain.h has not reacted to it yet
uint16_t g_replyId = 0;
char g_replyText[400] = "";              // the whole answer, for the chat page
char g_replyScreen[88] = "";             // the short version for the screen; empty = the start of the answer
bool g_replyNew = false;                 // brain.h has not shown it yet
bool g_replyPrivate = false;             // from the laptop's own chat: for the screen only, not for the open page
char g_brainNote[48] = "";
unsigned long g_warmAt = 0;
char g_hearing[124] = "";                // what the laptop has heard so far, while you're still talking              // the chat page saw you start typing: the laptop loads ahead               // what the laptop says it's doing, e.g. "Bionic is closed"

// The conversation for the dashboard's chat page: the last CHAT_N messages, in
// RAM only. g_chatSeq counts every message, so the page fetches /api/chat only
// when it changed.
const int CHAT_N = 12;
struct ChatMsg { bool fromYou; uint32_t photo; char text[400]; };   // photo: g_snapSeq it looked at, 0 = none
ChatMsg g_chat[CHAT_N];
int g_chatHead = 0, g_chatCount = 0;
uint32_t g_chatSeq = 0;

void chatAdd(bool fromYou, const char* text, uint32_t photo = 0) {
  ChatMsg& m = g_chat[g_chatHead];
  m.fromYou = fromYou;
  m.photo = photo;
  strlcpy(m.text, text, sizeof(m.text));
  g_chatHead = (g_chatHead + 1) % CHAT_N;
  if (g_chatCount < CHAT_N) g_chatCount++;
  g_chatSeq++;
}

bool brainConnected(unsigned long now) { return g_brainSeenAt && now - g_brainSeenAt < 45000; }

// Keeps what the small font can draw: printable ASCII. A line that loses
// letters to this, or is too long, is dropped rather than shown mangled.
static bool cleanLine(const String& in, char* out, size_t outSize) {
  String s = in;
  s.trim();
  if (!s.length() || s.length() > outSize - 1) return false;
  for (size_t i = 0; i < s.length(); i++) {
    char c = s[i];
    if (c < 32 || c > 126) return false;
    out[i] = c;
  }
  out[s.length()] = 0;
  return true;
}

// Replaces the lines of one kind. Returns how many were kept.
int laptopSetLines(LineKind k, const String& body) {
  int n = 0, start = 0;
  while (start <= (int)body.length() && n < LINES_PER_KIND) {
    int nl = body.indexOf('\n', start);
    if (nl < 0) nl = body.length();
    if (cleanLine(body.substring(start, nl), g_lines[k][n], SCREEN_CHARS + 1)) n++;
    start = nl + 1;
  }
  g_lineN[k] = n;
  return n;
}

// A random line of that kind, used up so it doesn't come twice; null if none.
const char* takeLaptopLine(LineKind k, unsigned long now) {
  if (!g_set.brain || !brainConnected(now) || !g_lineN[k]) return nullptr;
  static char picked[SCREEN_CHARS + 1];
  int i = random(0, g_lineN[k]);
  strcpy(picked, g_lines[k][i]);
  g_lineN[k]--;
  if (i != g_lineN[k]) strcpy(g_lines[k][i], g_lines[k][g_lineN[k]]);
  return picked;
}

int laptopLineCount() {
  int n = 0;
  for (int k = 0; k < LK_COUNT; k++) n += g_lineN[k];
  return n;
}

void laptopAsk(const String& text, unsigned long now, bool look = false, bool web = false) {
  String t = text;
  t.trim();
  if (!t.length()) return;
  strlcpy(g_askText, t.c_str(), sizeof(g_askText));
  chatAdd(true, g_askText);
  g_askId++;
  if (!g_askId) g_askId = 1;
  g_askAt = now;
  g_askLook = look;
  g_askWeb = web;
  g_askVoice = false;
  g_askOpen = g_askNew = true;
}

// A spoken question (brain.h listenEnd): no text yet. The chat gets it once the
// laptop has turned the recording into words (laptopHeard).
void laptopAskVoice(unsigned long now) {
  g_askText[0] = 0;
  g_askId++;
  if (!g_askId) g_askId = 1;
  g_askAt = now;
  g_askLook = false;
  g_askWeb = false;            // by the pad, or with the login
  g_askVoice = true;
  g_askOpen = g_askNew = true;
}

bool laptopHeard(uint16_t id, const String& text) {
  if (!g_askOpen || id != g_askId || !g_askVoice) return false;
  String t = text;
  t.trim();
  strlcpy(g_askText, t.c_str(), sizeof(g_askText));
  if (t.length()) chatAdd(true, g_askText);
  return true;
}

bool laptopReply(uint16_t id, const String& text, const String& screen, bool photo) {
  if (!g_askOpen || id != g_askId) return false;
  String t = text;
  t.trim();
  strlcpy(g_replyText, t.c_str(), sizeof(g_replyText));
  strlcpy(g_replyScreen, screen.c_str(), sizeof(g_replyScreen));
  g_replyPrivate = false;
  chatAdd(false, g_replyText, photo ? g_snapSeq : 0);
  g_replyId = id;
  g_askOpen = false;
  g_replyNew = true;
  return true;
}

// Something the laptop says unasked (last night's dream, what it "did" while you
// were away): shown and kept in the chat like an answer. Not over an open question.
// hidden: only on the screen. The chat and the state are open to the whole WiFi, and what
// you say to the laptop isn't theirs to read.
bool laptopTell(const String& text, const String& screen, bool hidden = false) {
  if (g_askOpen) return false;
  if (hidden) {
    if (!screen.length()) return false;
    strlcpy(g_replyScreen, screen.c_str(), sizeof(g_replyScreen));
    g_replyPrivate = g_replyNew = true;
    return true;
  }
  String t = text;
  t.trim();
  if (!t.length()) return false;
  strlcpy(g_replyText, t.c_str(), sizeof(g_replyText));
  strlcpy(g_replyScreen, screen.c_str(), sizeof(g_replyScreen));
  g_replyPrivate = false;
  chatAdd(false, g_replyText);
  g_replyNew = true;
  return true;
}

// The brain's live line, port 8081 (web.h runs it). The buddy says "listen N" the
// moment it starts listening and "stop N" when it stops, so the laptop's own mic
// can record just that stretch: the brain's HTTP polling (once a second) would cut
// off your first words. The brain says "mic laptop" or "mic buddy", and "voice"
// while its mic hears you, so the pause rules below work on the laptop's hearing.
// One brain at a time; "ping" every 3 s lets it notice a dead line.
//
// The pet on the laptop's screen (brain/pet.py) and this face act as one: the buddy
// says "scene NAME HAND BITS", "react EXPR MS", "hop", "say MS TEXT" and "base EXPR"
// (its state) as they happen, and takes "scene" and "react" the same way.
WiFiServer g_lineServer(8081);
WiFiClient g_line;
bool g_micLaptop = false;
static unsigned long s_linePingAt = 0;
static char s_lineIn[48];

// The talking face. While the laptop speaks, the brain sends "talk N" (the voice's
// loudness, 0-99) about 20 times a second, then "talk end"; "mode NAME" says who
// it is (its MODES). face.h moves the eyes and a little mouth with the loudness
// and takes the mode's eye shape; lights.h pulses the LED in the mode's colour.
float g_talkLevel = 0;                 // 0-1
unsigned long g_talkAt = 0;            // the last "talk N"; 0 = done talking
unsigned long g_talkSimUntil = 0;      // "sim talk [mode]": a fake voice, to see it
char g_modeName[16] = "normal";
char g_talkSimMode[16] = "";
// "feel NAME" before it speaks: the answer's feeling. The strong ones show in the
// eyes while it talks; the rest leave the mode's own look (Zen's closed eyes).
int8_t g_feelExpr = -1;                // an Expr, or -1

bool talking(unsigned long now) { return g_talkAt && before(now, g_talkAt + 500); }

struct ModeLook { const char* name; Expr expr; float r, g, b; };
static const ModeLook MODE_LOOK[] = {
  {"normal",      EXPR_NORMAL,    0.6f,  0.35f, 1.0f},   // the buddy's own lilac
  {"sprocket",    EXPR_HAPPY,     1.0f,  0.45f, 0.05f},  // rusty orange
  {"winston",     EXPR_NORMAL,    0.05f, 0.5f,  1.0f},   // a cool, proper blue
  {"coach",       EXPR_FOCUS,     1.0f,  0.05f, 0.0f},   // red, determined
  {"commentator", EXPR_SURPRISED, 1.0f,  0.75f, 0.0f},   // gold, wide-eyed
  {"zen",         EXPR_SLEEPY,    0.15f, 1.0f,  0.35f},  // green, eyes closed
  {"noir",        EXPR_DROWSY,    1.0f,  0.55f, 0.2f},   // lamplight, heavy lids
  {"genius",      EXPR_CURIOUS,   1.0f,  0.05f, 0.6f},   // mad-lab magenta, one brow up
  {"unhinged",    EXPR_WINK,      0.6f,  1.0f,  0.0f},   // toxic lime, winking
};

// A personality you made in the app isn't in the list: the brain sends its look after
// the mode, "look EXPR R G B" (0-100 each).
static ModeLook s_ownLook = MODE_LOOK[0];

const ModeLook& modeLook(unsigned long now) {
  const char* m = g_talkSimMode[0] && before(now, g_talkSimUntil) ? g_talkSimMode : g_modeName;
  for (const ModeLook& l : MODE_LOOK) if (!strcmp(l.name, m)) return l;
  return m == g_modeName ? s_ownLook : MODE_LOOK[0];
}

int exprNamed(const char* s) {            // -1 for none
  for (int i = 0; i < EXPR_COUNT; i++) if (!strcmp(s, EXPR_NAME[i])) return i;
  return -1;
}

// What the pet asked for, until life.h (lineAsks) does it.
char g_askScene[10] = "";
bool g_askSceneHand = false;
int g_askSceneBits = 0;
int g_askExpr = -1;
unsigned long g_askExprMs = 0;
bool g_fromLine = false;               // doing it now: not sent straight back
int g_lineCount = 0;                   // connections so far: a new one gets the state again

// The eyes while it talks: the answer's feeling if it's a strong one, else the mode's.
Expr talkExpr(unsigned long now) {
  return g_feelExpr >= 0 ? (Expr)g_feelExpr : modeLook(now).expr;
}

// The fake voice for "sim talk": syllables at ~5 a second, a pause now and then.
static void talkSimTick(unsigned long now) {
  if (!g_talkSimUntil) return;
  if (!before(now, g_talkSimUntil)) { g_talkSimUntil = 0; g_talkAt = 0; g_talkSimMode[0] = 0; return; }
  float v = fmaxf(0, sinf(now * 0.031f)) * (0.55f + 0.45f * sinf(now * 0.0041f));
  if ((now / 1300) % 3 == 2) v *= 0.1f;
  g_talkLevel = v;
  g_talkAt = now ? now : 1;
}
static uint8_t s_lineInN = 0;

void lineSend(const char* fmt, ...) {
  if (!g_line || !g_line.connected()) return;
  char buf[48];
  va_list ap;
  va_start(ap, fmt);
  int n = vsnprintf(buf, sizeof buf - 1, fmt, ap);
  va_end(ap);
  if (n < 0) return;
  n = min(n, (int)sizeof buf - 2);
  buf[n++] = '\n';
  g_line.write((const uint8_t*)buf, n);
}

void lineService(unsigned long now) {
  talkSimTick(now);
  if (g_lineServer.hasClient()) {
    if (g_line) g_line.stop();
    g_line = g_lineServer.accept();
    g_line.setNoDelay(true);
    g_micLaptop = false;
    s_lineInN = 0;
    g_lineCount++;
    Serial.println("[line] brain connected");
  }
  if (!g_line) return;
  if (!g_line.connected()) { g_line.stop(); g_micLaptop = false; g_talkAt = 0; return; }
  for (int budget = 64; budget-- && g_line.available();) {
    char ch = g_line.read();
    if (ch == '\n' || s_lineInN >= sizeof s_lineIn - 1) {
      s_lineIn[s_lineInN] = 0;
      s_lineInN = 0;
      if (!strcmp(s_lineIn, "mic laptop")) g_micLaptop = true;
      else if (!strcmp(s_lineIn, "mic buddy")) g_micLaptop = false;
      else if (!strcmp(s_lineIn, "voice") && g_listening) g_recVoiceAt = millis();
      else if (!strcmp(s_lineIn, "talk end")) { g_talkAt = 0; g_feelExpr = -1; }
      else if (!strncmp(s_lineIn, "feel ", 5)) {
        const char* f = s_lineIn + 5;
        g_feelExpr = !strcmp(f, "happy") ? EXPR_HAPPY : !strcmp(f, "excited") ? EXPR_SURPRISED
                   : !strcmp(f, "shout") ? EXPR_FOCUS : -1;
      }
      else if (!strncmp(s_lineIn, "talk ", 5)) {
        g_talkLevel = constrain(atoi(s_lineIn + 5), 0, 99) / 99.0f;
        g_talkAt = now ? now : 1;
      }
      else if (!strncmp(s_lineIn, "mode ", 5)) {
        strlcpy(g_modeName, s_lineIn + 5, sizeof g_modeName);
        s_ownLook = MODE_LOOK[0];
      }
      else if (!strncmp(s_lineIn, "look ", 5)) {
        char e[12]; int r, gr, b;
        if (sscanf(s_lineIn + 5, "%11s %d %d %d", e, &r, &gr, &b) == 4 && exprNamed(e) >= 0)
          s_ownLook = {"", (Expr)exprNamed(e), constrain(r, 0, 100) / 100.0f, constrain(gr, 0, 100) / 100.0f,
                       constrain(b, 0, 100) / 100.0f};
      }
      else if (!strncmp(s_lineIn, "scene ", 6)) {
        int hand = 0;
        if (sscanf(s_lineIn + 6, "%9s %d %d", g_askScene, &hand, &g_askSceneBits) == 3) g_askSceneHand = hand;
        else g_askScene[0] = 0;
      }
      else if (!strncmp(s_lineIn, "react ", 6)) {
        char e[12]; int ms;
        if (sscanf(s_lineIn + 6, "%11s %d", e, &ms) == 2) { g_askExpr = exprNamed(e); g_askExprMs = constrain(ms, 0, 10000); }
      }
    } else if (ch != '\r') {
      s_lineIn[s_lineInN++] = ch;
    }
  }
  if (!before(now, s_linePingAt + 3000)) { s_linePingAt = now; lineSend("ping"); }
}
