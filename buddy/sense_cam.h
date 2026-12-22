// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// The camera as a motion and light sensor. Each frame (160x120 grayscale) is
// averaged down to a 16x12 grid of cells and compared with the previous grid;
// where cells changed is where something moved. The frame itself is dropped
// straight away: nothing is stored, shown or sent. Two exceptions, both behind
// the login in secrets.h: the dashboard's live camera view while it's open, and
// "What's this?", one colour photo when you ask the laptop's brain to look.
//
// Runs as its own task on core 0 (next to WiFi), a few frames a second, and
// publishes results through the volatile globals below; the UI loop on core 1
// only reads them. Word-sized reads and writes are atomic on the ESP32, and a
// value that is one frame stale does not matter here.

volatile bool          g_camOk = false;
volatile float         g_motionX = 0, g_motionY = 0;  // -1..1 from the buddy's point of view
volatile int           g_motionCells = 0;             // size of the last movement
volatile unsigned long g_lastMotionAt = 0;            // any movement
volatile unsigned long g_lastBigMotionAt = 0;         // movement big enough to wake it
volatile unsigned long g_lastPresenceAt = 0;          // movement that says someone is there (see camProcess)
volatile uint32_t      g_camMoves = 0;                // movements that counted, for history.h's graph

// The last movements, newest at g_mlogHead - 1, for the "motion" console
// command: what it saw, and whether it counted. When it won't notice you've
// gone, this says what kept it awake.
enum : uint8_t { MV_COUNTED, MV_SMALL, MV_OWN_LIGHT };
struct MotionLog { unsigned long at; uint8_t cells; int8_t x, y; uint8_t kind; };
const int MLOG_N = 32;
MotionLog g_mlog[MLOG_N];
volatile int g_mlogHead = 0, g_mlogCount = 0;
static unsigned long s_smallAt = 0;

// Waving at it (brain.h onWave). The swing's direction is the change of the
// movement's centre between frames; a wave turns back several times in a
// couple of seconds. Walking past goes one way, shifting in the chair rarely
// turns back three times that fast.
volatile uint32_t g_waveCount = 0;
volatile uint8_t  g_waveBest = 0;      // most swings in one window lately, for tuning (console "motion")
static float s_waveLastX = 0;
static unsigned long s_waveLastAt = 0, s_waveDoneAt = 0;
static int8_t s_waveDir = 0;
static unsigned long s_swingAt[6];
static int s_swingN = 0;

static void waveTrack(unsigned long t, float mx, int cells) {
  if (cells < WAVE_MIN_CELLS) return;
  if (!s_waveLastAt || t - s_waveLastAt > 500) {   // a fresh start after a still moment
    s_waveDir = 0;
  } else {
    float dx = mx - s_waveLastX;
    if (fabsf(dx) >= WAVE_MIN_STEP) {
      int8_t dir = dx > 0 ? 1 : -1;
      if (s_waveDir && dir != s_waveDir) {         // it turned back: one swing
        if (s_swingN == 6) { memmove(s_swingAt, s_swingAt + 1, 5 * sizeof s_swingAt[0]); s_swingN = 5; }
        s_swingAt[s_swingN++] = t;
        int recent = 0;
        for (int i = 0; i < s_swingN; i++) if (t - s_swingAt[i] <= WAVE_WINDOW_MS) recent++;
        if (recent > g_waveBest) g_waveBest = recent;
        if (recent >= WAVE_SWINGS && t - s_waveDoneAt > 2500) {
          g_waveCount++;
          s_waveDoneAt = t;
          s_swingN = 0;
        }
      }
      s_waveDir = dir;
    }
  }
  s_waveLastX = mx;
  s_waveLastAt = t;
}

// Covering the camera (brain.h onPeekaboo, onShh). Judged when the light comes
// back, so the room light going off (dark, and staying dark) never counts. The
// drop is measured against the brightest of the last few frames: a hand coming
// closer shades the picture over two or three frames.
volatile uint32_t g_peekCount = 0, g_shhCount = 0;
static unsigned long s_coverAt = 0;
static int s_coverFrom = 0;
static int s_recentMean[4] = {-1, -1, -1, -1};
static int s_recentI = 0;

static void coverTrack(unsigned long t, int mean) {
  int ref = -1;
  for (int m : s_recentMean) ref = max(ref, m);
  s_recentMean[s_recentI] = mean;
  s_recentI = (s_recentI + 1) % 4;
  if (!s_coverAt) {
    if (ref >= COVER_MIN_LIGHT && mean * 100 <= ref * COVER_DROP_PCT) { s_coverAt = t; s_coverFrom = ref; }
    return;
  }
  unsigned long held = t - s_coverAt;
  if (mean * 10 >= s_coverFrom * 7) {                 // the light's back
    if (held >= 250 && held < PEEK_MAX_MS) g_peekCount++;
    else if (held >= SHH_MIN_MS && held < SHH_MAX_MS) g_shhCount++;
    s_coverAt = 0;
  } else if (held >= SHH_MAX_MS) {
    s_coverAt = 0;                                   // still dark: the room, not a hand
  }
}

static void logMotion(unsigned long t, int cells, float mx, float my, uint8_t kind) {
  MotionLog& e = g_mlog[g_mlogHead];
  e.at = t; e.cells = min(cells, 255); e.x = (int8_t)(mx * 100); e.y = (int8_t)(my * 100); e.kind = kind;
  g_mlogHead = (g_mlogHead + 1) % MLOG_N;
  if (g_mlogCount < MLOG_N) g_mlogCount++;
}
volatile int           g_light = -1;                  // mean brightness 0-255, -1 = unknown
volatile uint32_t      g_camFrames = 0;
volatile int           g_camMaxDiff = 0;              // largest cell change since the last status line, for tuning

static const int CAM_GW = 16, CAM_GH = 12;

// Live view for the dashboard. Only filled while someone has the camera open
// there (the page renews g_camViewUntil with every fetch), and only on your
// LAN behind the firmware-upload login; otherwise frames are still dropped
// straight away. g_camMask marks the grid cells that changed in the last
// frame, so the dashboard can show what counts as movement.
static const int CAM_VIEW_W = 160, CAM_VIEW_H = 120;
uint8_t* g_camView = nullptr;                          // CAM_VIEW_W x CAM_VIEW_H grayscale, PSRAM

// "What's this?" photo (camSnap below). States go WAIT -> TAKING -> READY or FAILED.
enum SnapState : int { SNAP_NONE, SNAP_WAIT, SNAP_TAKING, SNAP_READY, SNAP_FAILED };
const size_t SNAP_MAX = 160 * 1024;                    // a 640x480 JPEG at quality 12 is 20-60 KB
uint8_t* g_snapBuf = nullptr;                          // PSRAM
volatile size_t g_snapLen = 0;
volatile int g_snapState = SNAP_NONE;
volatile unsigned long g_snapAt = 0;                   // when to take it: after "show me!"
volatile uint32_t g_snapSeq = 0;                       // counts photos taken (or tried)

// Asks for a photo in `delayMs` (time to hold the thing up). False if one is already coming.
bool snapRequest(unsigned long now, unsigned long delayMs) {
  if (!g_camOk || !g_snapBuf || g_snapState == SNAP_WAIT || g_snapState == SNAP_TAKING) return false;
  g_snapAt = now + delayMs;
  g_snapState = SNAP_WAIT;
  return true;
}
volatile unsigned long g_camViewUntil = 0;
uint8_t g_camMask[16 * 12];
static uint8_t s_prevGrid[CAM_GW * CAM_GH];
static bool    s_havePrev = false;

#if USE_CAMERA
static bool camTryInit(pixformat_t fmt, framesize_t size = FRAMESIZE_QQVGA) {
  camera_config_t config = {}; // zero-init: esp_camera reads fields we don't set explicitly
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer   = LEDC_TIMER_0;
  config.pin_d0 = Y2_GPIO_NUM; config.pin_d1 = Y3_GPIO_NUM;
  config.pin_d2 = Y4_GPIO_NUM; config.pin_d3 = Y5_GPIO_NUM;
  config.pin_d4 = Y6_GPIO_NUM; config.pin_d5 = Y7_GPIO_NUM;
  config.pin_d6 = Y8_GPIO_NUM; config.pin_d7 = Y9_GPIO_NUM;
  config.pin_xclk = XCLK_GPIO_NUM; config.pin_pclk = PCLK_GPIO_NUM;
  config.pin_vsync = VSYNC_GPIO_NUM; config.pin_href = HREF_GPIO_NUM;
  config.pin_sccb_sda = SIOD_GPIO_NUM; config.pin_sccb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn = PWDN_GPIO_NUM; config.pin_reset = RESET_GPIO_NUM;
  // Half the vision sketch's 20 MHz: tiny frames need no speed, and the
  // sensor is the board's main heat source.
  config.xclk_freq_hz = 10000000;
  config.pixel_format = fmt;
  config.frame_size = size;                 // 160x120 is plenty for "where did it move"
  config.jpeg_quality = 12;                 // only used for the "What's this?" photo
  config.fb_count = 2;
  config.grab_mode = CAMERA_GRAB_LATEST;    // always the newest frame, never a backlog
  config.fb_location = CAMERA_FB_IN_PSRAM;
  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("[cam] init (format %d) failed: 0x%x\n", (int)fmt, err);
    return false;
  }
  sensor_t* s = esp_camera_sensor_get();
  // The vision sketch found the OV3660 upside down on this board.
  if (s && s->id.PID == OV3660_PID) s->set_vflip(s, 1);
  Serial.printf("[cam] ok, sensor 0x%x, format %d\n", s ? s->id.PID : 0, (int)fmt);
  return true;
}

static void camProcess(camera_fb_t* fb) {
  // Grayscale is one byte per pixel; the YUV422 fallback is Y U Y V, so the
  // brightness is every other byte.
  const int bpp = fb->format == PIXFORMAT_GRAYSCALE ? 1 : 2;
  const int w = fb->width, h = fb->height;
  const int cw = w / CAM_GW, ch = h / CAM_GH;
  if (cw < 1 || ch < 1 || fb->len < (size_t)(w * h * bpp)) return;

  uint8_t grid[CAM_GW * CAM_GH];
  uint32_t total = 0;
  for (int gy = 0; gy < CAM_GH; gy++) {
    for (int gx = 0; gx < CAM_GW; gx++) {
      uint32_t sum = 0;
      for (int y = gy * ch; y < (gy + 1) * ch; y++) {
        const uint8_t* row = fb->buf + (y * w + gx * cw) * bpp;
        for (int x = 0; x < cw; x++) sum += row[x * bpp];
      }
      uint8_t v = sum / (cw * ch);
      grid[gy * CAM_GW + gx] = v;
      total += v;
    }
  }
  const int n = CAM_GW * CAM_GH;
  int mean = total / n;
  g_light = mean;
  coverTrack(millis(), mean);
  // A half turn of a row-major image is just its pixels in reverse order.
  if (CAM_ROTATE_180) {
    for (int i = 0; i < n / 2; i++) { uint8_t t = grid[i]; grid[i] = grid[n - 1 - i]; grid[n - 1 - i] = t; }
  }

  if (g_camView && w == CAM_VIEW_W && h == CAM_VIEW_H && before(millis(), g_camViewUntil)) {
    const int last = w * h - 1;
    for (int i = 0; i <= last; i++) g_camView[i] = fb->buf[(CAM_ROTATE_180 ? last - i : i) * bpp];
  }

  if (s_havePrev) {
    // Subtract the overall brightness shift first, so auto-exposure stepping
    // or a lamp going on does not read as the whole scene moving.
    int prevTotal = 0;
    for (int i = 0; i < n; i++) prevTotal += s_prevGrid[i];
    int shift = mean - prevTotal / n;
    // Without the photoresistor, the camera notices a light switch itself:
    // the whole picture jumps. Quiet until its exposure has caught up.
    if (abs(shift) >= LIGHT_JUMP_LEVEL) selfLight(millis(), 4000);

    int count = 0;
    float wsum = 0, xs = 0, ys = 0;
    for (int gy = 0; gy < CAM_GH; gy++) {
      for (int gx = 0; gx < CAM_GW; gx++) {
        int i = gy * CAM_GW + gx;
        int d = abs((int)grid[i] - (int)s_prevGrid[i] - shift);
        if (d > g_camMaxDiff) g_camMaxDiff = d;
        g_camMask[i] = d > MOTION_CELL_DIFF;
        if (d > MOTION_CELL_DIFF) {
          count++;
          wsum += d;
          xs += (gx + 0.5f) * d;
          ys += (gy + 0.5f) * d;
        }
      }
    }
    // Most of the frame changing at once is a lighting change, not a person.
    if (count >= MOTION_MIN_CELLS && count < n * 6 / 10 && mean >= DARK_LEVEL) {
      float mx = (xs / wsum) / CAM_GW * 2.0f - 1.0f;
      float my = (ys / wsum) / CAM_GH * 2.0f - 1.0f;
      if (CAM_MIRROR_X) mx = -mx;
      if (CAM_FLIP_Y)   my = -my;
      unsigned long t = millis();
      if (before(t, g_selfLightUntil)) {
        // Its own LED or screen just changed, or the room light did: not you.
        logMotion(t, count, mx, my, MV_OWN_LIGHT);
      } else {
        g_motionX = mx;
        g_motionY = my;
        g_motionCells = count;
        g_lastMotionAt = t;
        waveTrack(t, mx, count);
        if (count >= WAKE_MOTION_CELLS) g_lastBigMotionAt = t;
        // Presence needs a little more than the eyes do: one 2-cell flicker
        // (sensor noise, a reflection) is not a person, two close together are.
        bool counts = count >= PRESENCE_MIN_CELLS || (s_smallAt && t - s_smallAt < 20000);
        if (count < PRESENCE_MIN_CELLS) s_smallAt = t;
        if (counts) { g_lastPresenceAt = t; g_camMoves++; }
        logMotion(t, count, mx, my, counts ? MV_COUNTED : MV_SMALL);
      }
    }
  }
  memcpy(s_prevGrid, grid, n);
  s_havePrev = true;
  g_camFrames++;
}

// "What's this?": one 640x480 colour JPEG, asked for over /api/snap (login
// required). The driver can't change format on the fly, so the camera is set up
// again as JPEG for the one shot and back as grayscale after; meanwhile motion
// is ignored, and the motion grid starts afresh so the switch doesn't count as
// you moving. Takes ~2 s; kept in PSRAM until the next photo.
static void camSnap() {
  g_snapState = SNAP_TAKING;
  selfLight(millis(), 8000);
  esp_camera_deinit();
  bool ok = false;
  if (g_snapBuf && camTryInit(PIXFORMAT_JPEG, FRAMESIZE_VGA)) {
    sensor_t* s = esp_camera_sensor_get();
    // The motion frames are turned the right way up in software; a JPEG can't
    // be, so the sensor flips it: both axes flipped is the same half turn.
    if (CAM_ROTATE_180 && s) { s->set_vflip(s, !s->status.vflip); s->set_hmirror(s, !s->status.hmirror); }
    // The first frames after a start are dark or green, and auto exposure starts
    // from scratch: 8 frames gave a dim photo in a lamp-lit evening room.
    for (int i = 0; i < 24; i++) {
      camera_fb_t* f = esp_camera_fb_get();
      if (f) esp_camera_fb_return(f);
      vTaskDelay(pdMS_TO_TICKS(40));
    }
    camera_fb_t* fb = esp_camera_fb_get();
    if (fb && fb->format == PIXFORMAT_JPEG && fb->len <= SNAP_MAX) {
      memcpy(g_snapBuf, fb->buf, fb->len);
      g_snapLen = fb->len;
      ok = true;
    }
    if (fb) esp_camera_fb_return(fb);
    esp_camera_deinit();
  }
  if (!camTryInit(PIXFORMAT_GRAYSCALE) && !camTryInit(PIXFORMAT_YUV422)) g_camOk = false;
  s_havePrev = false;
  g_snapSeq++;
  g_snapState = ok ? SNAP_READY : SNAP_FAILED;
  selfLight(millis(), 3000);
  Serial.printf("[cam] photo %s, %u bytes\n", ok ? "taken" : "failed", (unsigned)g_snapLen);
}

static void camTask(void*) {
  for (;;) {
    if (g_snapState == SNAP_WAIT && !before(millis(), g_snapAt)) camSnap();
    camera_fb_t* fb = esp_camera_fb_get();
    if (!fb) { vTaskDelay(pdMS_TO_TICKS(500)); continue; }
    camProcess(fb);
    esp_camera_fb_return(fb);
    // ~6 frames a second is smooth enough for the eyes. While something moves,
    // ~12: a wave swings back every quarter second, and at 6 a swing can fall
    // between two frames.
    vTaskDelay(pdMS_TO_TICKS(millis() - g_lastMotionAt < 1500 ? 40 : 140));
  }
}
#endif

bool camInit() {
#if USE_CAMERA
  if (!camTryInit(PIXFORMAT_GRAYSCALE) && !camTryInit(PIXFORMAT_YUV422)) return false;
  g_camOk = true;
  g_camView = (uint8_t*)ps_malloc(CAM_VIEW_W * CAM_VIEW_H);
  if (g_camView) memset(g_camView, 0, CAM_VIEW_W * CAM_VIEW_H);
  g_snapBuf = (uint8_t*)ps_malloc(SNAP_MAX);
  xTaskCreatePinnedToCore(camTask, "cam", 4096, nullptr, 1, nullptr, 0);
  return true;
#else
  return false;
#endif
}
