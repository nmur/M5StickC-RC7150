"""Publish firmware assets and stage the newest stable image for ESP Launchpad."""

import argparse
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


def asset_name(tag):
    return f"{PROJECT}-{tag}.bin"


def checksum(image):
    return f"{hashlib.sha256(image.read_bytes()).hexdigest()}  {image.name}\n"


def verified_asset(source, tag):
    image = source / asset_name(tag)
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
    image, digest = verified_asset(RELEASE_DIR, tag)
    if version is None:
        flag = "--prerelease"
    else:
        flag = "--latest" if version > newest_stable() else "--latest=false"
    subprocess.run([
        "gh", "release", "create", tag, image, digest, "--verify-tag", flag,
        "--generate-notes", "--notes",
        "M5Stack M5StickC Plus SE. Flash the complete .bin image at address 0x0.",
    ], check=True)


def stage_site(source, site, tag, base_url):
    image, _ = verified_asset(source, tag)
    site.mkdir(parents=True)
    (site / "firmware.bin").write_bytes(image.read_bytes())
    (site / "config.toml").write_text(f'''esp_toml_version = 1.0
supported_apps = ["{PROJECT}"]
multipart = true
chip = "esp32"

[{PROJECT}]
image.esp32.parts = ["{base_url.rstrip('/')}/firmware.bin"]
image.esp32.addresses = ["0x0"]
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
        subprocess.run([
            "gh", "release", "download", tag, "--dir", tmp,
            "--pattern", asset_name(tag), "--pattern", asset_name(tag) + ".sha256",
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
