// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// The Sense board's PDM microphone as a loudness meter. Each 16 ms block of
// samples becomes one number (its level in dBFS); nothing else is kept. From
// that stream:
//   - spike:  a sudden jump well over the room's background (a bang, a clap)
//   - clap:   a spike that is over again within ~150 ms
//   - double clap: two claps 120-800 ms apart
//   - music:  sound most of the time for several seconds, with beats (onsets)
// Runs as a task on core 0 and publishes counters; the UI loop compares them
// with the last values it saw, so no event is lost and none fires twice.

volatile bool     g_micOk = false;
volatile float    g_micDb = -90;        // level of the latest block
volatile float    g_micBase = -60;      // background: follows quiet quickly, noise slowly
volatile float    g_micQuiet = -60;     // the quiet-room level, much slower still
volatile float    g_soundFrac = 0;      // share of recent time with sound over the quiet level
volatile uint32_t g_spikeCount = 0, g_clapCount = 0, g_clap2Count = 0, g_beatCount = 0;
volatile float    g_micPeakDb = -90;    // loudest block since the last status line

// Talking to it: while g_listening (sound.h; brain.h starts and stops it), the
// samples also go into a PSRAM buffer behind a WAV header, which the laptop
// fetches from /api/rec (login required) and turns into text. Only the latest
// recording exists, and only in RAM.
const uint32_t REC_RATE = 16000, REC_MAX_S = 15;
const size_t   REC_HDR = 44, REC_MAX = REC_RATE * REC_MAX_S;   // samples
uint8_t* g_recBuf = nullptr;               // header + 16-bit samples
volatile size_t g_recN = 0;                // samples recorded
volatile unsigned long g_recVoiceAt = 0;   // last block loud enough to be speech
volatile bool g_recReady = false;          // a finished recording, waiting for the laptop
volatile uint32_t g_recSeq = 0;
volatile uint32_t g_listenSeq = 0;         // counts recordings started, so a live reader knows a new one began

void recFinish() {
  auto put32 = [](uint8_t* p, uint32_t v) { p[0] = v; p[1] = v >> 8; p[2] = v >> 16; p[3] = v >> 24; };
  uint8_t* h = g_recBuf;
  uint32_t bytes = g_recN * 2;
  memcpy(h, "RIFF", 4); put32(h + 4, 36 + bytes); memcpy(h + 8, "WAVEfmt ", 8);
  put32(h + 16, 16); h[20] = 1; h[21] = 0; h[22] = 1; h[23] = 0;   // PCM, mono
  put32(h + 24, REC_RATE); put32(h + 28, REC_RATE * 2); h[32] = 2; h[33] = 0; h[34] = 16; h[35] = 0;
  memcpy(h + 36, "data", 4); put32(h + 40, bytes);
}

#if USE_MIC
// Not "g_i2s": ESP-IDF's I2S driver already defines a global by that name.
I2SClass g_mic;

static void micTask(void*) {
  static int16_t buf[256];  // 16 ms at 16 kHz
  float dc = 0;
  bool loud = false;
  unsigned long loudAt = 0, lastClapAt = 0, lastBeatAt = 0;
  float hist[4] = {-90, -90, -90, -90};
  int hi = 0;
  bool primed = false;

  for (;;) {
    size_t got = g_mic.readBytes((char*)buf, sizeof(buf));
    int n = got / 2;
    if (n < 16) { vTaskDelay(pdMS_TO_TICKS(10)); continue; }

    const bool rec = g_listening && g_recBuf;
    int16_t* recOut = rec ? (int16_t*)(g_recBuf + REC_HDR) : nullptr;
    double acc = 0;
    for (int i = 0; i < n; i++) {
      dc += (buf[i] - dc) * 0.002f;      // the PDM filter leaves a DC offset
      float v = buf[i] - dc;
      acc += v * v;
      if (rec && g_recN < REC_MAX) recOut[g_recN++] = (int16_t)constrain(v, -32768.0f, 32767.0f);
    }
    float rms = sqrtf(acc / n);
    float db = 20.0f * log10f(rms / 32768.0f + 1e-7f);
    g_micDb = db;
    if (db > g_micPeakDb) g_micPeakDb = db;
    if (rec && db > g_micQuiet + 12) g_recVoiceAt = millis();

    if (!primed) { g_micBase = g_micQuiet = db; primed = true; }
    // Floors drop fast and rise slowly, so they settle on the background noise
    // rather than on the loud bits.
    float base = g_micBase, quiet = g_micQuiet;
    base  += (db - base)  * (db < base  ? 0.05f : 0.003f);
    quiet += (db - quiet) * (db < quiet ? 0.02f : 0.0003f);
    g_micBase = base;
    g_micQuiet = quiet;

    unsigned long now = millis();

    bool over = db > base + CLAP_DB_OVER && db > CLAP_FLOOR_DB;
    if (over && !loud) {
      loud = true;
      loudAt = now;
      g_spikeCount++;
    } else if (loud && db < base + CLAP_DB_OVER * 0.5f) {
      loud = false;
      if (now - loudAt < 160) {           // short and sharp: a clap
        g_clapCount++;
        unsigned long gap = now - lastClapAt;
        if (lastClapAt && gap > 120 && gap < 800) {
          g_clap2Count++;
          lastClapAt = 0;
        } else {
          lastClapAt = now;
        }
      }
    }

    bool sound = db > quiet + MUSIC_DB_OVER;
    g_soundFrac = g_soundFrac + ((sound ? 1.0f : 0.0f) - g_soundFrac) * 0.006f; // ~3 s window

    // Onset: clearly louder than the last ~60 ms, while there is sound at all.
    float avg = (hist[0] + hist[1] + hist[2] + hist[3]) / 4;
    if (sound && db > avg + 5.0f && now - lastBeatAt > 250) {
      lastBeatAt = now;
      g_beatCount++;
    }
    hist[hi] = db;
    hi = (hi + 1) % 4;
  }
}
#endif

bool micInit() {
#if USE_MIC
  g_mic.setPinsPdmRx(MIC_CLK_PIN, MIC_DATA_PIN);
  if (!g_mic.begin(I2S_MODE_PDM_RX, 16000, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO)) {
    Serial.println("[mic] init failed");
    return false;
  }
  g_micOk = true;
  g_recBuf = (uint8_t*)ps_malloc(REC_HDR + REC_MAX * 2);   // 480 KB
  xTaskCreatePinnedToCore(micTask, "mic", 4096, nullptr, 2, nullptr, 0);
  Serial.println("[mic] ok");
  return true;
#else
  return false;
#endif
}
