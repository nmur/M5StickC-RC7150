# M5StickC-RC7150

Minimal, open-source firmware for the **M5Stack M5StickC Plus SE**, implementing
the Philips RC7150 Dealer Service Tool's **ALIGN** function over infrared.

Just aim at the TV and press the A button to open SAM.

<img src="docs/rc7150.jpg" width="200" alt="M5StickC Plus SE showing ALIGN ready to send with Button A">

## Compatibility
TODO: UPDATE after compatiblity is improved

| Model | Current firmware |
| --- | --- |
| [M5StickC Plus SE](https://docs.m5stack.com/en/core/StickC-Plus_SE) | Supported build target. |
| [M5StickC Plus](https://docs.m5stack.com/en/core/StickC-Plus) | Likely compatible (untested). The display and pin assignments match the Plus SE. |
| [M5StickC](https://docs.m5stack.com/en/core/StickC) | Same IR pin, but the 80 × 160 screen needs a smaller layout. |
| [M5StickC Plus2](https://docs.m5stack.com/en/core/StickC-Plus2) | Needs firmware changes. IR and the status LED share GPIO19. |
| [M5StickS3](https://docs.m5stack.com/en/core/StickS3) | Needs an ESP32-S3 build with IR on GPIO46. |
| [Original M5Stick](https://docs.m5stack.com/en/core/M5Stick) | Unsupported. Uses a 64 × 128 OLED. |
| M5StickV, M5StickT and M5StickT2 | Unsupported camera models. |

## Installation

The web installer will be available after the first stable release.
Use desktop Chrome or Edge and connect the **M5StickC Plus SE** with a USB
data cable. Flashing replaces the installed firmware and may erase settings.

[![Install with ESP Launchpad](https://img.shields.io/badge/Install_firmware-ESP_Launchpad-E7352C?style=for-the-badge&logo=espressif)](https://espressif.github.io/esp-launchpad/minimal-launchpad/?flashConfigURL=https://nmur.github.io/M5StickC-RC7150/config.toml)

Select the board's serial port and follow the prompts. 

## Building locally

With Python 3.11 and PlatformIO Core 6.2.0 in the same environment, run
`python -m scripts.package_firmware` to build and verify a local `dev`
image under `.pio/release/`.

## Acknowledgements

- **Majority.nl** for publishing the [Philips service remote IR codes](https://www.majority.nl/tv_remote_control_codes.htm)
  and [remote control projects](https://www.majority.nl/projects_remote_control.htm),
  which provided command sequences, timing references and background for this project.
- **[OpenAI Codex](https://openai.com/codex/)** for assistance with firmware
  implementation, documentation and software verification.
