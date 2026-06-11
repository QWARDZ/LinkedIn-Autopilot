import unittest

from src.models import SessionStats


class SessionStatsTests(unittest.TestCase):
    def test_log_sanitizes_message_and_prefix(self) -> None:
        stats = SessionStats()
        stats.log("[FAIL] This failed with emoji :: done")

        self.assertEqual(len(stats.activity_log), 1)
        entry = stats.activity_log[0]
        self.assertIn("ERROR", entry)
        self.assertIn("This failed with emoji :: done", entry)

    def test_log_keeps_maximum_entries(self) -> None:
        stats = SessionStats()
        for index in range(205):
            stats.log(f"Message {index}")

        self.assertEqual(len(stats.activity_log), 200)


if __name__ == "__main__":
    unittest.main()
