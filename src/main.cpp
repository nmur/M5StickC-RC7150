#include <Arduino.h>
#include <M5Unified.h>

// StickC Plus SE: the onboard IR driver is active-low on GPIO9.
// These options must precede IRremote.hpp.
#define IR_SEND_PIN 9
#define USE_ACTIVE_LOW_OUTPUT_FOR_SEND_PIN
#define DISABLE_CODE_FOR_RECEIVER
#define NO_LED_SEND_FEEDBACK_CODE
#include <IRremote.hpp>

#ifndef FIRMWARE_VERSION
#define FIRMWARE_VERSION "dev"
#endif

namespace {
constexpr uint8_t kTxLedPin = 10;  // Active-low red status LED.

struct Rc5Frame {
    uint8_t address;
    uint8_t command;
    uint8_t toggle;
    uint16_t gapMs;  // Carrier-free gap before the next frame.
};

// https://www.majority.nl/tv_remote_control_codes.htm
// SERVICE TOOL -> ALIGN; toggles decoded from GFL "Alignment alternative".
// This sequence still needs validation on the Philips A8.0A-AA chassis.
constexpr Rc5Frame kAlignSequence[] = {
    {10, 26, 0, 15},
    {16, 7, 0, 20},
    {21, 92, 0, 225},  // Extended RC5; sendRC5 handles the command field bit.
    {31, 4, 0, 5},
    {31, 4, 1, 0},
};

void drawHeader() {
    constexpr char title[] = "RC7150";
    constexpr char version[] = FIRMWARE_VERSION;
    const int width = M5.Display.width();
    const int centerX = width / 2;
    M5.Display.setTextSize(1);
    const int titleWidth = M5.Display.textWidth(title);
    const int versionWidth = M5.Display.textWidth(version);
    const int gap = M5.Display.textWidth(" ");
    const bool stacked = titleWidth + gap + versionWidth > width;

    M5.Display.setTextColor(TFT_LIGHTGREY);
    M5.Display.drawString(title, stacked ? centerX : centerX - (versionWidth + gap) / 2, 20);
    M5.Display.setTextColor(TFT_DARKGREY);
    if (versionWidth > width) {
        // Font0 fits 22 characters per row on the 135 px display.
        constexpr size_t split = (sizeof(version) - 1) / 2;
        char firstLine[split + 1] = {};
        memcpy(firstLine, version, split);
        M5.Display.drawString(firstLine, centerX, 31);
        M5.Display.drawString(version + split, centerX, 41);
    } else if (stacked) {
        M5.Display.drawString(version, centerX, 33);
    } else {
        M5.Display.drawString(version, centerX + (titleWidth + gap) / 2, 20);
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
    // Finish display transfers before starting the timing-sensitive sequence.
    drawUi(true);
    digitalWrite(kTxLedPin, LOW);
    for (const auto& frame : kAlignSequence) {
        // The setter prepares an inverted value; sendRC5 must toggle it once.
        IrSender.setNextToggleBitValueForRC5AndRC6(frame.toggle);
        IrSender.sendRC5(frame.address, frame.command, 0, true);

        if (frame.gapMs != 0) {
            // Match the reference's last-mark-to-next-mark gaps. RC5 already
            // adds a leading space, plus a trailing space for an even command.
            const uint32_t trailingSpaceUs = (frame.command & 1) ? 0 : RC5_UNIT;
            const uint32_t gapUs = frame.gapMs * 1000UL;
            IrSender.customDelayMicroseconds(gapUs - RC5_UNIT - trailingSpaceUs);
        }
    }
    digitalWrite(kTxLedPin, HIGH);
    drawUi(false);
    Serial.println("Sent ALIGN (5 RC5 frames; toggles=0,0,0,0,1).");
}
}  // namespace

void setup() {
    // Set inactive levels before enabling outputs, including during M5 startup.
    digitalWrite(IR_SEND_PIN, HIGH);
    pinMode(IR_SEND_PIN, OUTPUT);
    digitalWrite(kTxLedPin, HIGH);
    pinMode(kTxLedPin, OUTPUT);

    auto config = M5.config();
    config.serial_baudrate = 115200;
    config.internal_imu = false;  // The Plus SE has no IMU.
    config.internal_rtc = false;
    config.internal_mic = false;
    config.internal_spk = false;
    config.output_power = false;
    M5.begin(config);
    M5.Display.setBrightness(0);
    M5.Display.setRotation(0);  // 135x240 portrait, Button A below the screen.
    M5.Display.setFont(&lgfx::fonts::Font0);
    M5.Display.setTextDatum(lgfx::textdatum_t::middle_center);
    M5.Display.setTextWrap(false);
    M5.BtnA.setDebounceThresh(25);

    IrSender.begin();
    drawUi(false);
    M5.Display.setBrightness(128);
    Serial.println("M5StickC-RC7150 " FIRMWARE_VERSION ": press Button A to send ALIGN.");
}

void loop() {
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
