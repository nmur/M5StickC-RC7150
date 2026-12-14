# M5StickC-RC7150

Minimal, open-source firmware for the **M5Stack M5StickC Plus, Plus SE, Plus2
and StickS3**, implementing the Philips RC7150 Dealer Service Tool's **ALIGN**
function over infrared.

Just aim at the TV and press the A button to open Service Alignment Mode (SAM).

<img src="docs/rc7150.jpg" width="200" alt="M5StickC Plus SE showing ALIGN ready to send with Button A">

## Supported models

[M5StickC Plus](https://docs.m5stack.com/en/core/StickC-Plus),
[M5StickC Plus SE](https://docs.m5stack.com/en/core/StickC-Plus_SE),
[M5StickC Plus2](https://docs.m5stack.com/en/core/StickC-Plus2) and
[StickS3](https://docs.m5stack.com/en/core/StickS3).

**StickS3 power** — The IR transmitter shares its 5 V supply with Grove and
HAT. Use USB or the battery and leave the Grove and HAT EXT_5V outputs
disconnected from external power. See [M5Stack’s power notes](https://docs.m5stack.com/en/core/StickS3).

Other M5Stick/M5Stack models with built-in IR transmitters could be supported in the future, but the would need the UI adapted for their screen size and for testing to be carried out as well. If you have a device that you want supported, feel free to raise an issue.

## Installation

The web installers use the latest stable release. Support for additional
models will be available once this version is released.

Connect your device with a USB data cable. In desktop Chrome or Edge, choose
the installer for your model and select its serial port. Flashing replaces the
installed firmware and may erase settings.

[![Install for M5StickC Plus, Plus SE or Plus2](https://img.shields.io/badge/Install-M5StickC_Plus_series-E7352C?style=for-the-badge&logo=espressif)](https://espressif.github.io/esp-launchpad/minimal-launchpad/?flashConfigURL=https://nmur.github.io/M5StickC-RC7150/config.toml)

[![Install for StickS3](https://img.shields.io/badge/Install-StickS3-E7352C?style=for-the-badge&logo=espressif)](https://espressif.github.io/esp-launchpad/minimal-launchpad/?flashConfigURL=https://nmur.github.io/M5StickC-RC7150/config-esp32s3.toml)

To enter download mode on StickS3, hold the power button while connected to
USB and release it when the green LED blinks.

## Acknowledgements

- **Majority.nl** for publishing the [Philips service remote IR codes](https://www.majority.nl/tv_remote_control_codes.htm)
  and [remote control projects](https://www.majority.nl/projects_remote_control.htm),
  which provided command sequences, timing references and background for this project.
- **[OpenAI Codex](https://openai.com/codex/)** for assistance with firmware
  implementation, documentation and software verification.
