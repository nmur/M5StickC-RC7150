"""Build and verify complete ESP32 and ESP32-S3 images."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from scripts.release import PROJECT, RELEASE_DIR, TARGETS, checksum, stable_version

OFFSETS = {
    "partitions.bin": 0x8000,
    "boot_app0.bin": 0xE000,
    "firmware.bin": 0x10000,
}


def flash_inputs(metadata, target):
    extra = metadata["extra"]
    images = [(int(part["offset"], 0), Path(part["path"])) for part in extra["flash_images"]]
    application = Path(metadata["prog_path"]).with_suffix(".bin")
    images.append((int(extra["application_offset"], 0), application))
    images.sort()
    expected = {"bootloader.bin": target.boot_offset, **OFFSETS}
    if [(path.name, offset) for offset, path in images] != list(expected.items()):
        raise ValueError(f"Unexpected PlatformIO flash layout: {images}")

    end = 0
    for offset, path in images:
        size = path.stat().st_size
        if not size or offset < end or offset + size > target.flash_size:
            raise ValueError(f"Empty, overlapping or oversized flash image: {path}")
        end = offset + size
    return images


def verify_image(merged, images, version, target):
    if len(merged) > target.flash_size:
        raise ValueError(f"Merged firmware exceeds flash size for {target.env}")
    for offset, path in images:
        data = path.read_bytes()
        if merged[offset:offset + len(data)] != data:
            raise ValueError(f"Image mismatch at {offset:#x}: {path}")
        if path.name in ("bootloader.bin", "firmware.bin"):
            # Espressif extended image header stores the chip ID at bytes 12-13.
            if data[:1] != b"\xe9" or data[12:14] != target.chip_id.to_bytes(2, "little"):
                raise ValueError(f"Expected {target.chip} image: {path}")
    if f"{PROJECT} {version}:".encode() not in merged[OFFSETS["firmware.bin"]:]:
        raise ValueError(f"Firmware does not contain version {version}")


def build(target, tag):
    from platformio.platform.factory import PlatformFactory

    env = os.environ.copy()
    if tag is not None:
        stable_version(tag)  # Validate before passing a tag to the compiler.
        env["PLATFORMIO_BUILD_SRC_FLAGS"] = rf'-DFIRMWARE_VERSION=\"{tag}\"'

    pio = [sys.executable, "-m", "platformio"]
    subprocess.run([*pio, "run", "-e", target.env], env=env, check=True)
    metadata = subprocess.check_output(
        [*pio, "project", "metadata", "-e", target.env, "--json-output"], env=env
    )
    images = flash_inputs(json.loads(metadata)[target.env], target)
    platform = PlatformFactory.from_env(target.env)
    esptool = Path(platform.get_package_dir("tool-esptoolpy")) / "esptool.py"
    version = tag or "dev"
    output = RELEASE_DIR / target.asset_name(version)
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        sys.executable, esptool, "--chip", target.chip, "merge_bin", "--target-offset", "0x0",
        "-o", output, *[arg for offset, path in images for arg in (hex(offset), path)],
    ], check=True)
    verify_image(output.read_bytes(), images, version, target)
    output.with_suffix(".bin.sha256").write_text(checksum(output))
    print(f"Verified {output} for flashing at 0x0")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="Release tag, e.g. v1.0.0 or v1.0.0-beta.1")
    args = parser.parse_args()
    for target in TARGETS:
        build(target, args.tag)
