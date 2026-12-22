// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

Adafruit_SSD1306 display(128, 32, &Wire, -1);

bool g_dimmed = false;
bool g_panelOn = true;
float g_level = 0.6f;   // screen brightness 0-1 when not dimmed; lights.h sets it from the room
static int s_regContrast = -1, s_regPre = -1, s_regVcom = -1;  // last values written, -1 = unknown

// millis() wraps after ~49 days, and this thing stays plugged in, so every
// deadline is compared by signed difference rather than with `now < until`.
static inline bool before(unsigned long now, unsigned long until) { return (long)(until - now) > 0; }

// The buddy's own light reaches the desk in front of it: an LED flash or the
// panel switching on can change a few camera cells, and those once counted as
// "you're still here" for another 5 minutes, so it could keep itself awake.
// Whatever changes its light calls selfLight(), and so does a room light
// switching (ldr.h, sense_cam.h); sense_cam.h ignores movement until then.
volatile unsigned long g_selfLightUntil = 0;
void selfLight(unsigned long now, unsigned long ms) {
  if (before(g_selfLightUntil, now + ms)) g_selfLightUntil = now + ms;
}

static void writeReg(uint8_t cmd, uint8_t v, int& last) {
  if (last == v) return;
  last = v;
  display.ssd1306_command(cmd);
  display.ssd1306_command(v);
}

// Brightness = the room's level, times OLED_DIM_FACTOR while dimmed, so dimming
// is relative: it used to drop to one fixed floor, which hid the room setting
// entirely after a minute without input. The contrast register alone spans
// only a small visible range on this panel (nothing below 0x08 shows, see
// ../CLAUDE.md), so below OLED_NIGHT_BELOW the pre-charge period and the VCOMH
// level drop too, which is what gets an SSD1306 properly dark at night.
static void applyBrightness() {
  float b = constrain(g_level * (g_dimmed ? OLED_DIM_FACTOR : 1.0f), 0.0f, 1.0f);
  if (b >= OLED_NIGHT_BELOW) {
    writeReg(SSD1306_SETPRECHARGE, 0xF1, s_regPre);     // Adafruit's defaults for this module
    writeReg(SSD1306_SETVCOMDETECT, 0x40, s_regVcom);
    writeReg(SSD1306_SETCONTRAST, 0x08 + (uint8_t)((b - OLED_NIGHT_BELOW) / (1 - OLED_NIGHT_BELOW) * 0xF7), s_regContrast);
  } else {
    writeReg(SSD1306_SETPRECHARGE, 0x11, s_regPre);
    writeReg(SSD1306_SETVCOMDETECT, 0x00, s_regVcom);
    writeReg(SSD1306_SETCONTRAST, (uint8_t)(b / OLED_NIGHT_BELOW * 0x7F), s_regContrast);
  }
}

// display.begin() resets contrast and pre-charge to its own values, so ours
// are forgotten and written again from scratch.
void displayInit() {
  Wire.begin(OLED_SDA, OLED_SCL);
  // 400 kHz cuts a full-frame push from ~25 ms (measured at the 100 kHz default
  // in the vision sketch) to well under 10 ms, which is what makes ~30 fps eye
  // animation possible. SSD1306 modules are specified for fast-mode I2C.
  Wire.setClock(400000);
  display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR);
  display.cp437(true);
  display.setTextWrap(false);
  display.setTextColor(SSD1306_WHITE);
  g_dimmed = false;
  s_regContrast = s_regPre = s_regVcom = -1;
  applyBrightness();
}

void setDim(bool dim) {
  if (dim == g_dimmed) return;
  g_dimmed = dim;
  applyBrightness();
}

// lights.h calls this 50 times a second; only registers that change are sent.
void setPanelLevel(float level) {
  g_level = level;
  applyBrightness();
}

// Fully off, not just dark pixels: no burn-in and the lowest panel current.
void setPanel(bool on) {
  if (on == g_panelOn) return;
  g_panelOn = on;
  selfLight(millis(), 1200);
  display.ssd1306_command(on ? SSD1306_DISPLAYON : SSD1306_DISPLAYOFF);
}

int textWidth(const char* text, uint8_t size) {
  int16_t x1, y1;
  uint16_t w, h;
  display.setTextSize(size);
  display.getTextBounds(text, 0, 0, &x1, &y1, &w, &h);
  return (int)w;
}

// Centred text. y < 0 centres vertically too.
void drawCentered(const char* text, uint8_t size, int y = -1) {
  int w = textWidth(text, size);
  if (y < 0) y = (32 - 8 * size) / 2;
  display.setTextSize(size);
  display.setCursor((128 - w) / 2, y);
  display.print(text);
}

void drawTextAt(int x, int y, uint8_t size, const char* text) {
  display.setTextSize(size);
  display.setCursor(x, y);
  display.print(text);
}
