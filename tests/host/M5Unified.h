#pragma once

namespace m5 {
enum board_t { board_unknown, board_M5StickC, board_M5StickCPlus, board_M5StickCPlus2, board_M5StickS3 };
}
namespace lgfx {
namespace fonts { int Font0; }
enum textdatum_t { middle_center };
}
enum { TFT_LIGHTGREY, TFT_DARKGREY, TFT_WHITE, TFT_ORANGE, TFT_DARKGREEN, TFT_BLACK };

struct {
    struct Config { bool internal_imu, internal_rtc, internal_mic, internal_spk, output_power; };
    Config power;
    Config config() { return {}; }
    void begin(Config cfg) { power = cfg; }
    void update() {}
    struct {
        bool down;
        bool isReleased() { return !down; }
        bool wasPressed() { return down; }
        void setDebounceThresh(int) {}
    } BtnA;
    struct {
        m5::board_t board;
        int scale, bottom, right;
        std::vector<std::string> screens;
        bool init() { return true; }
        m5::board_t getBoard() { return board; }
        int width() { return board == m5::board_M5StickC ? 80 : 135; }
        int height() { return width() == 80 ? 160 : 240; }
        void setTextSize(int size) { scale = size; }
        int textWidth(const std::string &s) { return s.size() * 6 * scale; }
        void startWrite() { screens.emplace_back(); bottom = right = 0; }
        void drawString(const std::string &s, int x, int y) {
            int half = textWidth(s) / 2;
            assert(x - half >= 0 && x + half <= width() && y + 4 * scale <= height());
            assert(y - 4 * scale >= bottom || x - half > right);
            bottom = y + 4 * scale;
            right = x + half;
            screens.back() += s;
        }
        void fillRoundRect(int x, int y, int w, int h, int, int) {
            assert(x >= 0 && x + w <= width() && y > bottom && y + h <= height());
        }
        void fillTriangle(int, int top, int, int, int, int tip, int) {
            assert(top > bottom && tip < height());
        }
        void setBrightness(int) {}
        void setRotation(int) {}
        void setFont(int *) {}
        void setTextDatum(int) {}
        void setTextWrap(bool) {}
        void setTextColor(int) {}
        void fillScreen(int) {}
        void endWrite() {}
        void waitDisplay() {}
    } Display;
} M5;
