#pragma once

#include <driver/rmt.h>
#include <vector>

namespace align_ir {
struct Rc5Frame {
    uint8_t address;
    uint8_t command;
    uint8_t toggle;
    uint16_t gapMs;  // Last mark to next mark.
};

// https://www.majority.nl/tv_remote_control_codes.htm
// SERVICE TOOL -> ALIGN; toggles decoded from GFL "Alignment alternative".
// This sequence still needs validation on the Philips A8.0A-AA chassis.
constexpr Rc5Frame kSequence[] = {
    {10, 26, 0, 15},
    {16, 7, 0, 20},
    {21, 92, 0, 225},
    {31, 4, 0, 5},
    {31, 4, 1, 0},
};

constexpr rmt_channel_t kChannel = RMT_CHANNEL_0;

inline void begin(gpio_num_t pin, bool activeLow) {
    rmt_config_t config = RMT_DEFAULT_CONFIG_TX(pin, kChannel);
    config.clk_div = 80;  // 1 us ticks
    config.mem_block_num = 2;  // Fit the entire sequence on ESP32 and ESP32-S3.
    config.tx_config.carrier_en = true;
    config.tx_config.carrier_freq_hz = 36000;
    config.tx_config.carrier_duty_percent = 30;
    // Invert the physical output, including idle and all carrier-free gaps.
    if (activeLow) config.flags |= RMT_CHANNEL_FLAGS_INVERT_SIG;
    ESP_ERROR_CHECK(rmt_config(&config));
    ESP_ERROR_CHECK(rmt_driver_install(kChannel, 0, 0));
}

inline std::vector<rmt_item32_t> encode() {
    constexpr unsigned halfBit = 889;  // 32 carrier cycles
    std::vector<rmt_item32_t> items;
    items.reserve(80);
    for (const auto &frame : kSequence) {
        // Start, inverted command bit 6 (RC5X), toggle, 5 address and 6 command bits.
        const uint16_t word = 0x2000 | ((frame.command & 0x40) ? 0 : 0x1000)
                            | (frame.toggle << 11) | (frame.address << 6) | (frame.command & 0x3f);
        for (uint16_t mask = 0x2000; mask; mask >>= 1) {
            rmt_item32_t bit = {};
            bit.duration0 = bit.duration1 = halfBit;
            bit.level0 = !(word & mask);  // A one is space then mark.
            bit.level1 = !bit.level0;
            items.push_back(bit);
        }
        if (!frame.gapMs) continue;
        // The next start bit begins with a space. An even command ends with one too.
        unsigned remaining = frame.gapMs * 1000U - halfBit * ((word & 1) ? 1 : 2);
        while (remaining) {
            // Each RMT half has a 15-bit duration. Zero terminates transmission.
            const unsigned chunk = remaining > 60000 ? 60000 : remaining;
            rmt_item32_t space = {};
            space.duration0 = chunk / 2;
            space.duration1 = chunk - space.duration0;
            items.push_back(space);
            remaining -= chunk;
        }
    }
    return items;
}

inline void send() {
    static const auto items = encode();
    ESP_ERROR_CHECK(rmt_write_items(kChannel, items.data(), items.size(), true));
}
}  // namespace align_ir
