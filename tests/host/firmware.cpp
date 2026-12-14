// Run the real setup and button loop against recording GPIO, display and RMT drivers.
#include "../../src/main.cpp"

void checkWaveform() {
    // RC5 and RC5X words including start, field and toggle bits, MSB first.
    const unsigned expected[] = {0x329a, 0x3407, 0x255c, 0x37c4, 0x3fc4};
    const int gaps[] = {15000, 20000, 225000, 5000};
    int frame = 0, bits = 0, silence = 0;
    unsigned word = 0;
    for (const auto &item : waveform) {
        assert(item.duration0 && item.duration1);
        if (!item.level0 && !item.level1) {
            assert(bits == 0 && frame > 0 && frame < 5);
            silence += item.duration0 + item.duration1;
            continue;
        }
        assert(frame < 5 && item.level0 != item.level1);
        assert(item.duration0 == 889 && item.duration1 == 889);
        if (bits == 0 && frame) {
            assert(silence + item.duration0 == gaps[frame - 1]);
        }
        word = (word << 1) | item.level1;
        if (++bits == 14) {
            assert(word == expected[frame++]);
            silence = item.level1 ? 0 : item.duration1;
            word = bits = 0;
        }
    }
    assert(frame == 5 && bits == 0);
}

int main(int argc, char **argv) {
    assert(argc == 3);
    M5.Display.board = static_cast<m5::board_t>(std::stoi(argv[1]));
    const int pin = std::stoi(argv[2]);
    setup();
    loop();
    assert(sends == 0);
    M5.BtnA.down = true;
    loop();
    loop();
    if (!pin) {
        assert(sends == 0 && tx.gpio_num == 0 && M5.Display.screens.empty());
        for (const auto &history : writes) assert(history.empty());
        return 0;
    }
    assert(sends == 1);
    assert(tx.gpio_num == pin && tx.clk_div == 80 && tx.tx_config.carrier_en);
    assert(tx.tx_config.carrier_freq_hz == 36000 && tx.tx_config.carrier_duty_percent == 30);
    assert(bool(tx.flags & RMT_CHANNEL_FLAGS_INVERT_SIG) == (pin == 9));
    assert(M5.power.output_power == (pin == 46));
    assert(writes[pin] == std::vector<int>{pin == 9 ? HIGH : LOW});
    if (pin == 9) assert(writes[10] == std::vector<int>({HIGH, LOW, HIGH}));
    else assert(writes[9].empty() && writes[10].empty());
    checkWaveform();

    const auto &screens = M5.Display.screens;
    assert(screens.size() == 3 && screens[0] == screens[2]);
    assert(screens[0].find("READYPressBUTTON A") != std::string::npos);
    assert(screens[1].find("SENDINGKeep aimedAT TV") != std::string::npos);
    M5.BtnA.down = false;
    loop();
    M5.BtnA.down = true;
    loop();
    assert(sends == 2);
    checkWaveform();
}
