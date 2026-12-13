#include <Arduino.h>
#include <M5Unified.h>
#include "align.h"

#ifndef FIRMWARE_VERSION
#define FIRMWARE_VERSION "dev"
#endif

namespace {
constexpr uint8_t kTxLedPin = 10;
bool hasSeparateLed = false;
bool ready = false;

bool initStick() {
    // Probe the panel first. M5GFX asserts Plus2's GPIO4 power hold, and knowing
    // the board stops M5Unified from driving StickS3's IR pin high as a power hold.
    M5.Display.setBrightness(0);
    if (!M5.Display.init()) return false;

    gpio_num_t irPin;
    switch (M5.Display.getBoard()) {
#if defined(CONFIG_IDF_TARGET_ESP32)
        case m5::board_t::board_M5StickCPlus:  // Includes Plus SE.
            irPin = GPIO_NUM_9;
            hasSeparateLed = true;
            digitalWrite(kTxLedPin, HIGH);
            pinMode(kTxLedPin, OUTPUT);
            break;
        case m5::board_t::board_M5StickCPlus2:
            irPin = GPIO_NUM_19;  // Active-high, shared with the red LED.
            break;
#elif defined(CONFIG_IDF_TARGET_ESP32S3)
        case m5::board_t::board_M5StickS3:
            irPin = GPIO_NUM_46;
            break;
#endif
        default:
            return false;
    }
    const bool activeLow = irPin == GPIO_NUM_9;
    digitalWrite(irPin, activeLow ? HIGH : LOW);
    pinMode(irPin, OUTPUT);

    auto config = M5.config();
    config.internal_imu = false;
    config.internal_rtc = false;
    config.internal_mic = false;
    config.internal_spk = false;
    // StickS3 powers its transmitter from the same 5 V rail as Grove and HAT.
    config.output_power = M5.Display.getBoard() == m5::board_t::board_M5StickS3;
    M5.begin(config);
    align_ir::begin(irPin, activeLow);
    Serial.printf("IR TX GPIO%d, active %s\n", int(irPin), activeLow ? "low" : "high");
    return true;
}

void drawHeader() {
    constexpr char title[] = "RC7150";
    constexpr char version[] = FIRMWARE_VERSION;
    const int width = M5.Display.width();
    const int centerX = width / 2;
    constexpr int y = 20;
    M5.Display.setTextSize(1);
    const int titleWidth = M5.Display.textWidth(title);
    const int versionWidth = M5.Display.textWidth(version);
    const int gap = M5.Display.textWidth(" ");
    const bool stacked = titleWidth + gap + versionWidth > width;

    M5.Display.setTextColor(TFT_LIGHTGREY);
    M5.Display.drawString(title, stacked ? centerX : centerX - (versionWidth + gap) / 2, y);
    M5.Display.setTextColor(TFT_DARKGREY);
    if (versionWidth > width) {
        // Font0 fits 22 characters per row. Limit long prereleases to two rows.
        const size_t columns = width / gap;
        const size_t split = std::min(columns, (sizeof(version) - 1) / 2);
        M5.Display.drawString(String(version).substring(0, split), centerX, y + 11);
        String rest = version + split;
        if (rest.length() > columns) rest = rest.substring(0, columns - 3) + "...";
        M5.Display.drawString(rest, centerX, y + 21);
    } else if (stacked) {
        M5.Display.drawString(version, centerX, y + 13);
    } else {
        M5.Display.drawString(version, centerX + (titleWidth + gap) / 2, y);
    }
}

void drawUi(bool sending) {
    const int centerX = M5.Display.width() / 2;
    const uint16_t statusColor = sending ? TFT_ORANGE : TFT_DARKGREEN;

    M5.Display.startWrite();
    M5.Display.fillScreen(TFT_BLACK);
    drawHeader();
    M5.Display.setTextColor(TFT_WHITE);
    M5.Display.setTextSize(3);
    M5.Display.drawString("ALIGN", centerX, 62);
    M5.Display.setTextSize(1);
    M5.Display.drawString("Service mode", centerX, 88);

    M5.Display.fillRoundRect(8, 110, M5.Display.width() - 16, 38, 6, statusColor);
    M5.Display.setTextColor(sending ? TFT_BLACK : TFT_WHITE);
    M5.Display.setTextSize(2);
    M5.Display.drawString(sending ? "SENDING" : "READY", centerX, 129);

    M5.Display.setTextColor(TFT_WHITE);
    M5.Display.setTextSize(1);
    M5.Display.drawString(sending ? "Keep aimed" : "Press", centerX, 177);
    M5.Display.setTextSize(2);
    M5.Display.drawString(sending ? "AT TV" : "BUTTON A", centerX, 198);
    if (!sending) {
        M5.Display.fillTriangle(centerX - 8, 219, centerX + 8, 219,
                               centerX, 230, TFT_WHITE);
    }
    M5.Display.endWrite();
    M5.Display.waitDisplay();
}

void sendAlign() {
    drawUi(true);
    if (hasSeparateLed) digitalWrite(kTxLedPin, LOW);
    align_ir::send();
    if (hasSeparateLed) digitalWrite(kTxLedPin, HIGH);
    drawUi(false);
    Serial.println("Sent ALIGN (5 RC5 frames; toggles=0,0,0,0,1).");
}
}  // namespace

void setup() {
    Serial.begin(115200);
    if (!initStick()) {
        Serial.println("Unsupported board or display detection failed. IR disabled.");
        return;
    }
    M5.Display.setRotation(0);  // Portrait, Button A below the screen.
    M5.Display.setFont(&lgfx::fonts::Font0);
    M5.Display.setTextDatum(lgfx::textdatum_t::middle_center);
    M5.Display.setTextWrap(false);
    M5.BtnA.setDebounceThresh(25);

    drawUi(false);
    M5.Display.setBrightness(128);
    ready = true;
    Serial.println("M5StickC-RC7150 " FIRMWARE_VERSION ": press Button A to send ALIGN.");
}

void loop() {
    if (!ready) {
        delay(1000);
        return;
    }
    static bool buttonAArmed = true;
    M5.update();
    if (M5.BtnA.isReleased()) {
        buttonAArmed = true;
    }
    if (buttonAArmed && M5.BtnA.wasPressed()) {
        buttonAArmed = false;
        // Blocking transmission ignores input until the whole sequence ends.
        sendAlign();
    }
    delay(5);
}
