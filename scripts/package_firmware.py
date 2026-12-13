"""Build a complete ESP32 image from the project's PlatformIO environment."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from scripts.release import PROJECT, RELEASE_DIR, asset_name, checksum, stable_version

ENV = "m5stickc-plus-se"
FLASH_SIZE = 4 * 1024 * 1024
OFFSETS = {
    "bootloader.bin": 0x1000,
    "partitions.bin": 0x8000,
    "boot_app0.bin": 0xE000,
    "firmware.bin": 0x10000,
}


def flash_inputs(metadata):
    extra = metadata["extra"]
    images = [(int(part["offset"], 0), Path(part["path"])) for part in extra["flash_images"]]
    application = Path(metadata["prog_path"]).with_suffix(".bin")
    images.append((int(extra["application_offset"], 0), application))
    images.sort()
    if [(path.name, offset) for offset, path in images] != list(OFFSETS.items()):
        raise ValueError(f"Unexpected PlatformIO flash layout: {images}")

    end = 0
    for offset, path in images:
        size = path.stat().st_size
        if not size or offset < end or offset + size > FLASH_SIZE:
            raise ValueError(f"Empty, overlapping or oversized flash image: {path}")
        end = offset + size
    return images


def verify_image(merged, images, version):
    if len(merged) > FLASH_SIZE:
        raise ValueError("Merged firmware exceeds 4 MiB")
    for offset, path in images:
        data = path.read_bytes()
        if merged[offset:offset + len(data)] != data:
            raise ValueError(f"Image mismatch at {offset:#x}: {path}")
    if f"{PROJECT} {version}:".encode() not in merged[OFFSETS["firmware.bin"]:]:
        raise ValueError(f"Firmware does not contain version {version}")


def build(tag):
    from platformio.platform.factory import PlatformFactory

    env = os.environ.copy()
    if tag is not None:
        stable_version(tag)  # Validate before passing a tag to the compiler.
        env["PLATFORMIO_BUILD_FLAGS"] = rf'-DFIRMWARE_VERSION=\"{tag}\"'

    pio = [sys.executable, "-m", "platformio"]
    subprocess.run([*pio, "run", "-e", ENV], env=env, check=True)
    metadata = subprocess.check_output(
        [*pio, "project", "metadata", "-e", ENV, "--json-output"], env=env
    )
    images = flash_inputs(json.loads(metadata)[ENV])
    platform = PlatformFactory.from_env(ENV)
    esptool = Path(platform.get_package_dir("tool-esptoolpy")) / "esptool.py"
    version = tag or "dev"
    output = RELEASE_DIR / asset_name(version)
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        sys.executable, esptool, "--chip", "esp32", "merge_bin", "--target-offset", "0x0",
        "-o", output, *[arg for offset, path in images for arg in (hex(offset), path)],
    ], check=True)
    verify_image(output.read_bytes(), images, version)
    output.with_suffix(".bin.sha256").write_text(checksum(output))
    print(f"Verified {output} for flashing at 0x0")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="Release tag, e.g. v1.0.0 or v1.0.0-beta.1")
    build(parser.parse_args().tag)
