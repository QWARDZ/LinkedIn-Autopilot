import json
import tempfile
import unittest
from pathlib import Path

from src.storage.json_store import (
    load_application_history,
    load_daily_stats,
    load_job_queue,
    resolve_workspace_path,
)


class JsonStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _write_json(self, filename: str, payload: object) -> Path:
        path = self.root / filename
        with path.open("w", encoding="utf-8") as file:
            json.dump(payload, file)
        return path

    def test_resolve_workspace_path_keeps_absolute_path(self) -> None:
        absolute = self.root / "abs.json"
        self.assertEqual(resolve_workspace_path(absolute), absolute)

    def test_load_application_history_from_dict_and_list(self) -> None:
        dict_path = self._write_json("history_dict.json", {"111": True, "222": True})
        list_path = self._write_json("history_list.json", [123, "456"])

        from_dict = load_application_history(dict_path)
        from_list = load_application_history(list_path)

        self.assertEqual(set(from_dict), {"111", "222"})
        self.assertEqual(from_list, ["123", "456"])

    def test_load_daily_stats_normalizes_non_int_values(self) -> None:
        stats_path = self._write_json("daily.json", {"2026-01-01": "3", "2026-01-02": "x"})
        loaded = load_daily_stats(stats_path)

        self.assertEqual(loaded["2026-01-01"], 3)
        self.assertEqual(loaded["2026-01-02"], 0)

    def test_load_job_queue_filters_invalid_and_applied(self) -> None:
        queue_path = self._write_json(
            "queue.json",
            [["https://example/a", "id-a"], ["https://example/b", "id-b"], ["bad"], {"x": 1}],
        )

        loaded = load_job_queue(applied_jobs=["id-b"], path_like=queue_path)
        self.assertEqual(loaded, [["https://example/a", "id-a"]])


if __name__ == "__main__":
    unittest.main()
