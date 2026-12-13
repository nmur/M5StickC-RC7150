import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


class FirmwareTests(unittest.TestCase):
    def test_boards(self):
        # Fake M5GFX board ID and expected IR GPIO. Plus and Plus SE share ID 2.
        # Pin 0 expects rejection, including the 80 × 160 M5StickC (ID 1).
        cases = {
            "ESP32": [(2, 9), (3, 19), (1, 0), (0, 0), (4, 0)],
            "ESP32S3": [(4, 46), (0, 0), (2, 0)],
        }
        host = Path(__file__).parent / "host"
        binary = Path(self.enterContext(TemporaryDirectory())) / "test"
        for chip, boards in cases.items():
            for tag in ["v1.0.0", "v1.1.0-beta.12345", "v1.2.3-preview.123456789012345"]:
                subprocess.run([
                    "c++", "-std=c++11", f"-I{host}", f"-DCONFIG_IDF_TARGET_{chip}",
                    f'-DFIRMWARE_VERSION="{tag}"', host / "firmware.cpp", "-o", binary,
                ], check=True)
                for board, pin in boards:
                    with self.subTest(chip=chip, board=board, tag=tag):
                        subprocess.run([binary, str(board), str(pin)], check=True)
