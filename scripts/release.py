"""Publish firmware assets and stage both stable images for ESP Launchpad."""

import argparse
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile

PROJECT = "M5StickC-RC7150"
RELEASE_DIR = Path(".pio/release")
SITE_DIR = Path(".pio/site")
NUMBER = r"(0|[1-9][0-9]*)"
TAG = re.compile(rf"v{NUMBER}\.{NUMBER}\.{NUMBER}(?:-([0-9A-Za-z.-]+))?")


@dataclass(frozen=True)
class Target:
    env: str
    chip: str
    chip_id: int
    boot_offset: int
    flash_size: int
    suffix: str

    def asset_name(self, tag):
        return f"{PROJECT}-{tag}{self.suffix}.bin"


# Preserve the original ESP32 release filenames and Launchpad URL.
STICK_C = Target("m5stickc", "esp32", 0, 0x1000, 4 * 1024 * 1024, "")
STICK_S3 = Target("m5sticks3", "esp32s3", 9, 0x0, 8 * 1024 * 1024, "-esp32s3")
TARGETS = (STICK_C, STICK_S3)


def stable_version(tag):
    """Return a numeric tuple for stable tags, None for prereleases, or reject."""
    match = TAG.fullmatch(tag)
    if match:
        major, minor, patch, suffix = match.groups()
        if suffix is None:
            return int(major), int(minor), int(patch)
        if all(part and not (part.isdigit() and len(part) > 1 and part.startswith("0"))
               for part in suffix.split(".")):
            return None
    raise ValueError(f"Expected vMAJOR.MINOR.PATCH with optional prerelease, got {tag!r}")


def checksum(image):
    return f"{hashlib.sha256(image.read_bytes()).hexdigest()}  {image.name}\n"


def verified_asset(source, tag, target):
    image = source / target.asset_name(tag)
    digest = image.with_suffix(".bin.sha256")
    if digest.read_text() != checksum(image):
        raise ValueError(f"Release checksum mismatch for {image}")
    return image, digest


def newest_stable():
    tags = subprocess.check_output([
        "gh", "api", "--paginate", "repos/{owner}/{repo}/releases?per_page=100",
        "--jq", ".[] | select(.draft == false and .prerelease == false) | .tag_name",
    ], text=True)
    versions = (stable_version(t) for t in tags.splitlines() if TAG.fullmatch(t) and "-" not in t)
    return max(versions, default=())


def publish(tag):
    version = stable_version(tag)
    assets = [path for target in TARGETS for path in verified_asset(RELEASE_DIR, tag, target)]
    if version is None:
        flag = "--prerelease"
    else:
        flag = "--latest" if version > newest_stable() else "--latest=false"
    subprocess.run([
        "gh", "release", "create", tag, *assets, "--verify-tag", flag,
        "--generate-notes", "--notes",
        f"M5StickC Plus, Plus SE and Plus2: `{STICK_C.asset_name(tag)}`\n\n"
        f"StickS3: `{STICK_S3.asset_name(tag)}`\n\n"
        "Flash the matching complete image at address 0x0.",
    ], check=True)


def stage_site(source, site, tag, base_url):
    images = {target: verified_asset(source, tag, target)[0] for target in TARGETS}
    site.mkdir(parents=True)
    for target, image in images.items():
        name = f"firmware{target.suffix}.bin"
        (site / name).write_bytes(image.read_bytes())
        (site / f"config{target.suffix}.toml").write_text(f'''esp_toml_version = 1.0
supported_apps = ["{PROJECT}"]
multipart = true
chip = "{target.chip}"

[{PROJECT}]
image.{target.chip}.parts = ["{base_url.rstrip('/')}/{name}"]
image.{target.chip}.addresses = ["0x0"]
console_baudrate = 115200
''')


def pages(tag, base_url):
    # A rerun of a failed deployment can happen after a newer release.
    version = stable_version(tag)
    newest = newest_stable()
    if version is None or version < newest:
        print(f"Leaving Pages unchanged for {tag}")
        return
    if version != newest:
        raise RuntimeError(f"Published release {tag} is not visible yet. Retry the Pages job.")
    with tempfile.TemporaryDirectory() as tmp:
        patterns = []
        for target in TARGETS:
            name = target.asset_name(tag)
            patterns.extend(["--pattern", name, "--pattern", name + ".sha256"])
        subprocess.run([
            "gh", "release", "download", tag, "--dir", tmp, *patterns,
        ], check=True)
        stage_site(Path(tmp), SITE_DIR, tag, base_url)
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print("deploy=true", file=output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("publish", "pages"))
    parser.add_argument("tag")
    parser.add_argument("--base-url")
    args = parser.parse_args()
    if args.command == "publish":
        publish(args.tag)
    elif args.base_url:
        pages(args.tag, args.base_url)
    else:
        parser.error("pages requires --base-url")
