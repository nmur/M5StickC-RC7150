from contextlib import chdir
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

    def make_asset(self, tag):
        image = release.RELEASE_DIR / release.asset_name(tag)
        image.write_bytes(b"test firmware")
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
                image = self.make_asset(tag)
                release.publish(tag)
                command = run.call_args.args[0]
                self.assertIn(expected, command)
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

    def test_launchpad_files(self):
        image = self.make_asset("v1.0.0")
        site = Path("site")
        release.stage_site(image.parent, site, "v1.0.0", "https://example.org/project/")
        self.assertEqual(sorted(p.name for p in site.iterdir()), ["config.toml", "firmware.bin"])
        self.assertEqual((site / "firmware.bin").read_bytes(), image.read_bytes())
        config = tomllib.loads((site / "config.toml").read_text())
        self.assertTrue(config["multipart"])
        self.assertEqual(config["chip"], "esp32")
        app = config[config["supported_apps"][0]]
        self.assertEqual(app["console_baudrate"], 115200)
        self.assertEqual(app["image"]["esp32"], {
            "parts": ["https://example.org/project/firmware.bin"], "addresses": ["0x0"],
        })

    def test_corrupt_asset(self):
        image = self.make_asset("v1.0.0")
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
        Path("firmware.bin").write_bytes(b"M5StickC-RC7150 v1.0.0: test\0")

    def test_invalid_flash_inputs(self):
        for name, size in [("bootloader.bin", 0x7001), ("partitions.bin", 0),
                           ("firmware.bin", firmware.FLASH_SIZE)]:
            with self.subTest(name=name):
                original = Path(name).read_bytes()
                Path(name).write_bytes(bytes(size))
                with self.assertRaises(ValueError):
                    firmware.flash_inputs(self.metadata)
                Path(name).write_bytes(original)
        Path("boot_app0.bin").unlink()
        with self.assertRaises(FileNotFoundError):
            firmware.flash_inputs(self.metadata)

    def test_changed_layout(self):
        self.metadata["extra"]["application_offset"] = "0x20000"
        with self.assertRaisesRegex(ValueError, "layout"):
            firmware.flash_inputs(self.metadata)

    def test_merged_image(self):
        images = firmware.flash_inputs(self.metadata)
        merged = bytearray(0x10000)
        for offset, path in images:
            data = path.read_bytes()
            merged[offset:offset + len(data)] = data
        firmware.verify_image(merged, images, "v1.0.0")
        with self.assertRaisesRegex(ValueError, "version"):
            firmware.verify_image(merged, images, "v1.0.1")
        merged[0xe000] ^= 1
        with self.assertRaisesRegex(ValueError, "mismatch"):
            firmware.verify_image(merged, images, "v1.0.0")
