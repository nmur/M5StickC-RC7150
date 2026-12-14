from contextlib import chdir
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import patch

from scripts import package_firmware as firmware, release


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        release.RELEASE_DIR.mkdir(parents=True)

    def make_asset(self, tag, target):
        image = release.RELEASE_DIR / target.asset_name(tag)
        image.write_bytes(target.chip.encode())
        image.with_suffix(".bin.sha256").write_text(release.checksum(image))
        return image

    def test_tag_validation(self):
        self.assertEqual(release.stable_version("v0.1.0"), (0, 1, 0))
        self.assertIsNone(release.stable_version("v1.0.0-beta.1"))
        for tag in ["1.2.3", "v1", "v01.2.3", "v1.0.0-", "v1.0.0-beta.01",
                    "v1.0.0-a..b", "v1.0.0-$(id)", "v1.0.0/foo"]:
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                release.stable_version(tag)

    @patch("subprocess.run")
    @patch("subprocess.check_output")
    def test_release_flags(self, list_tags, run):
        cases = [
            ("", "v1.0.0", "--latest"),
            ("v1.0.9", "v1.0.10", "--latest"),
            ("v1.0.9\nv1.0.10\nv1.0.8", "v1.0.7", "--latest=false"),
            ("v1.0.10", "v2.0.0-rc.1", "--prerelease"),
        ]
        for tags, tag, expected in cases:
            with self.subTest(tag=tag):
                list_tags.return_value = tags
                images = [self.make_asset(tag, target) for target in release.TARGETS]
                release.publish(tag)
                command = run.call_args.args[0]
                self.assertIn(expected, command)
                for image in images:
                    self.assertIn(image, command)
                    self.assertIn(image.with_suffix(".bin.sha256"), command)

    @patch("subprocess.run")
    @patch("subprocess.check_output", return_value="v1.0.9\nv1.0.10")
    def test_stale_deployment(self, list_tags, run):
        release.pages("v1.0.9", "https://example.org")
        release.pages("v2.0.0-beta.1", "https://example.org")
        with self.assertRaises(RuntimeError):
            release.pages("v2.0.0", "https://example.org")
        run.assert_not_called()

    @patch.dict(os.environ, GITHUB_OUTPUT="outputs")
    @patch("subprocess.check_output", return_value="v1.0.0")
    @patch("subprocess.run")
    def test_launchpad_files(self, run, list_tags):
        def download(command, check):
            self.assertEqual(command[:4], ["gh", "release", "download", "v1.0.0"])
            dest = Path(command[command.index("--dir") + 1])
            for index, option in enumerate(command):
                if option == "--pattern":
                    name = command[index + 1]
                    (dest / name).write_bytes((release.RELEASE_DIR / name).read_bytes())

        run.side_effect = download
        for target in release.TARGETS:
            self.make_asset("v1.0.0", target)
        release.pages("v1.0.0", "https://example.org/project/")
        self.assertEqual(Path("outputs").read_text(), "deploy=true\n")
        site = release.SITE_DIR
        for chip, suffix in [("esp32", ""), ("esp32s3", "-esp32s3")]:
            with self.subTest(chip=chip):
                name = f"firmware{suffix}.bin"
                self.assertEqual((site / name).read_bytes(), chip.encode())
                config = tomllib.loads((site / f"config{suffix}.toml").read_text())
                self.assertTrue(config["multipart"])
                self.assertEqual(config["chip"], chip)
                app = config[config["supported_apps"][0]]
                self.assertEqual(app["console_baudrate"], 115200)
                self.assertEqual(app["image"], {chip: {
                    "parts": [f"https://example.org/project/{name}"], "addresses": ["0x0"],
                }})

    def test_corrupt_asset(self):
        self.make_asset("v1.0.0", release.STICK_C)
        image = self.make_asset("v1.0.0", release.STICK_S3)
        image.write_bytes(b"bad download")
        with self.assertRaisesRegex(ValueError, "checksum"):
            release.stage_site(image.parent, Path("site"), "v1.0.0", "https://example.org")
        self.assertFalse(Path("site").exists())


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        self.metadata = {
            "prog_path": "firmware.elf",
            "extra": {
                "flash_images": [
                    {"path": "partitions.bin", "offset": "0x8000"},
                    {"path": "bootloader.bin", "offset": "0x1000"},
                    {"path": "boot_app0.bin", "offset": "0xe000"},
                ],
                "application_offset": "0x10000",
            },
        }
        for name in firmware.OFFSETS:
            Path(name).write_bytes(name.encode())
        self.write_images(release.STICK_C)

    def write_images(self, target):
        header = b"\xe9" + bytes(11) + target.chip_id.to_bytes(2, "little")
        Path("bootloader.bin").write_bytes(header)
        Path("firmware.bin").write_bytes(header + b"M5StickC-RC7150 v1.0.0: test\0")

    def test_invalid_flash_inputs(self):
        for name, size in [("bootloader.bin", 0x7001), ("partitions.bin", 0),
                           ("firmware.bin", release.STICK_C.flash_size)]:
            with self.subTest(name=name):
                original = Path(name).read_bytes()
                Path(name).write_bytes(bytes(size))
                with self.assertRaises(ValueError):
                    firmware.flash_inputs(self.metadata, release.STICK_C)
                Path(name).write_bytes(original)
        Path("boot_app0.bin").unlink()
        with self.assertRaises(FileNotFoundError):
            firmware.flash_inputs(self.metadata, release.STICK_C)

    def test_changed_layout(self):
        self.metadata["extra"]["application_offset"] = "0x20000"
        with self.assertRaisesRegex(ValueError, "layout"):
            firmware.flash_inputs(self.metadata, release.STICK_C)

    def test_s3_layout(self):
        with self.assertRaisesRegex(ValueError, "layout"):
            firmware.flash_inputs(self.metadata, release.STICK_S3)
        self.metadata["extra"]["flash_images"][1]["offset"] = "0x0"
        images = firmware.flash_inputs(self.metadata, release.STICK_S3)
        with self.assertRaisesRegex(ValueError, "esp32s3"):
            firmware.verify_image(self.merge(images), images, "v1.0.0", release.STICK_S3)
        self.write_images(release.STICK_S3)
        firmware.verify_image(self.merge(images), images, "v1.0.0", release.STICK_S3)

    def merge(self, images):
        merged = bytearray(0x10000)
        for offset, path in images:
            data = path.read_bytes()
            merged[offset:offset + len(data)] = data
        return merged

    def test_merged_image(self):
        target = release.STICK_C
        images = firmware.flash_inputs(self.metadata, target)
        merged = self.merge(images)
        firmware.verify_image(merged, images, "v1.0.0", target)
        with self.assertRaisesRegex(ValueError, "version"):
            firmware.verify_image(merged, images, "v1.0.1", target)
        merged[0xe000] ^= 1
        with self.assertRaisesRegex(ValueError, "mismatch"):
            firmware.verify_image(merged, images, "v1.0.0", target)
