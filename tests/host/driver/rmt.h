#pragma once

#include <cassert>
#include <cstdint>
#include <vector>

using gpio_num_t = int;
using rmt_channel_t = int;
enum { GPIO_NUM_9 = 9, GPIO_NUM_19 = 19, GPIO_NUM_46 = 46 };
enum { RMT_CHANNEL_0 = 0, RMT_CHANNEL_FLAGS_INVERT_SIG = 2 };
struct rmt_item32_t {
    unsigned duration0 : 15, level0 : 1, duration1 : 15, level1 : 1;
};
struct rmt_config_t {
    int gpio_num, channel, clk_div, mem_block_num, flags;
    struct { bool carrier_en; int carrier_freq_hz, carrier_duty_percent; } tx_config;
};

#define RMT_DEFAULT_CONFIG_TX(pin, channel) { pin, channel, 80, 1, 0, {} }
#define ESP_ERROR_CHECK(call) assert((call) == 0)

rmt_config_t tx;
int sends;
std::vector<rmt_item32_t> waveform;
int rmt_config(rmt_config_t *config) { tx = *config; return 0; }
int rmt_driver_install(int, int, int) { return 0; }
int rmt_write_items(int channel, const rmt_item32_t *items, int count, bool wait) {
    assert(wait && channel == tx.channel);
    assert(count < tx.mem_block_num * 48);  // Smaller StickS3 memory blocks.
    waveform.assign(items, items + count);
    ++sends;
    return 0;
}
