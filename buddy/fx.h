// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// Particles (hearts, confetti, sparks, z's, notes) and small icons. Particles
// move one step per drawn frame (~30 fps), so speeds are in pixels per frame.

enum PKind : uint8_t { P_DOT, P_SPARK, P_HEART, P_Z, P_NOTE };

struct Particle {
  float x, y, vx, vy, g;
  int16_t life;   // frames left; 0 = free slot
  PKind kind;
};

const int MAX_PARTICLES = 32;
Particle g_parts[MAX_PARTICLES];

static const uint8_t HEART5[] PROGMEM = {0x50, 0xF8, 0xF8, 0x70, 0x20};
// 7x8 flame for the streak page
static const uint8_t FLAME7[] PROGMEM = {0x10, 0x18, 0x38, 0x7C, 0x7E, 0xEE, 0xC6, 0x7C};

static float frand(float a, float b) { return a + (b - a) * (random(0, 10001) / 10000.0f); }

void spawnParticle(PKind k, float x, float y, float vx, float vy, float g, int life) {
  for (auto& p : g_parts) {
    if (p.life <= 0) {
      p = {x, y, vx, vy, g, (int16_t)life, k};
      return;
    }
  }
}

void clearParticles() {
  for (auto& p : g_parts) p.life = 0;
}

// Small hearts float up from beside the eyes.
void spawnHearts(int n) {
  for (int i = 0; i < n; i++) {
    bool left = random(0, 2);
    spawnParticle(P_HEART, left ? frand(3, 16) : frand(110, 123), frand(22, 30),
                  frand(-0.25f, 0.25f), frand(-0.75f, -0.35f), 0, random(35, 60));
  }
}

void spawnConfetti(int n) {
  for (int i = 0; i < n; i++)
    spawnParticle(P_DOT, frand(0, 126), frand(-14, 0), frand(-0.5f, 0.5f), frand(0.2f, 0.8f), 0.015f, random(60, 100));
}

void spawnFirework(float x, float y, int n) {
  for (int i = 0; i < n; i++) {
    float a = frand(0, TWO_PI), sp = frand(0.5f, 1.6f);
    spawnParticle(P_SPARK, x, y, cosf(a) * sp, sinf(a) * sp * 0.7f, 0.035f, random(16, 30));
  }
}

void spawnZ() { spawnParticle(P_Z, frand(98, 104), 12, frand(0.15f, 0.35f), frand(-0.3f, -0.18f), 0, 75); }

void spawnNote() {
  bool left = random(0, 2);
  spawnParticle(P_NOTE, left ? frand(1, 12) : frand(112, 120), 22, frand(-0.2f, 0.2f), frand(-0.45f, -0.25f), 0, 55);
}

void drawParticles() {
  for (auto& p : g_parts) {
    if (p.life <= 0) continue;
    p.x += p.vx;
    p.y += p.vy;
    p.vy += p.g;
    p.life--;
    int x = (int)p.x, y = (int)p.y;
    if (x < -8 || x > 136 || y > 40 || y < -14) { p.life = 0; continue; }
    switch (p.kind) {
      case P_DOT:   display.fillRect(x, y, 2, 2, SSD1306_WHITE); break;
      case P_SPARK: if (p.life & 1 || p.life > 10) display.drawPixel(x, y, SSD1306_WHITE); break;
      case P_HEART: display.drawBitmap(x - 2, y - 2, HEART5, 5, 5, SSD1306_WHITE); break;
      case P_Z:     display.setTextSize(1); display.setCursor(x, y); display.write('z'); break;
      case P_NOTE:  display.setTextSize(1); display.setCursor(x, y); display.write(0x0E); break; // CP437 double note
    }
  }
}

// Speech bubble with "!" in it: something (Claude) is waiting for you.
void drawBangBubble(int x, int y) {
  display.fillRoundRect(x, y, 11, 13, 3, SSD1306_WHITE);
  display.fillTriangle(x + 1, y + 10, x + 5, y + 12, x - 2, y + 16, SSD1306_WHITE);
  display.fillRect(x + 4, y + 2, 3, 6, SSD1306_BLACK);
  display.fillRect(x + 4, y + 9, 3, 2, SSD1306_BLACK);
}

// A tick mark, about 10x8.
void drawCheck(int x, int y) {
  for (int i = 0; i < 2; i++) {
    display.drawLine(x, y + 4 + i, x + 3, y + 7 + i, SSD1306_WHITE);
    display.drawLine(x + 3, y + 7 + i, x + 9, y + i, SSD1306_WHITE);
  }
}
