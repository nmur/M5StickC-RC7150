# M5StickC-RC7150

Minimal, open-source firmware for the **M5Stack M5StickC Plus SE**, implementing
the Philips RC7150 Dealer Service Tool's **ALIGN** function over infrared.

Just aim at the TV and press the A button to open SAM.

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
