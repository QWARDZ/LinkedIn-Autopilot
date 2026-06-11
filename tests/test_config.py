import tempfile
import unittest
from pathlib import Path

from src import config


class ConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_load_json_returns_default_for_missing_file(self) -> None:
        missing_path = self.root / "missing.json"
        default = {"value": 1}
        result = config._load_json(missing_path, default)
        self.assertEqual(result, default)

    def test_load_json_returns_default_for_invalid_json(self) -> None:
        bad_path = self.root / "bad.json"
        bad_path.write_text("{ invalid json }", encoding="utf-8")
        default = [1, 2, 3]
        result = config._load_json(bad_path, default)
        self.assertEqual(result, default)

    def test_load_json_reads_valid_json(self) -> None:
        data_path = self.root / "good.json"
        data_path.write_text('{"name": "autopilot", "max": 5}', encoding="utf-8")

        result = config._load_json(data_path, {})
        self.assertEqual(result["name"], "autopilot")
        self.assertEqual(result["max"], 5)


if __name__ == "__main__":
    unittest.main()
