import unittest

from src.automation.answering_mixin import AnsweringMixin


class DummyAnswerAgent(AnsweringMixin):
    def __init__(self) -> None:
        self._skip_current_job = False
        self._skip_reason = ""


class AnsweringMixinTests(unittest.TestCase):
    def setUp(self) -> None:
        self.agent = DummyAnswerAgent()

    def test_extract_first_int(self) -> None:
        self.assertEqual(self.agent._extract_first_int("about 12 years"), 12)
        self.assertEqual(self.agent._extract_first_int("-5"), -5)
        self.assertIsNone(self.agent._extract_first_int("none"))

    def test_to_non_negative_int_str(self) -> None:
        self.assertEqual(self.agent._to_non_negative_int_str("-8"), "0")
        self.assertEqual(self.agent._to_non_negative_int_str("27"), "27")
        self.assertEqual(self.agent._to_non_negative_int_str(None, default=4), "4")

    def test_extract_min_required_years(self) -> None:
        q1 = "You need at least 3 years of experience"
        q2 = "Minimum of 7 years required"
        self.assertEqual(self.agent._extract_min_required_years(q1), 3)
        self.assertEqual(self.agent._extract_min_required_years(q2), 7)

    def test_is_numeric_question(self) -> None:
        self.assertTrue(self.agent._is_numeric_question("How many years?"))
        self.assertTrue(self.agent._is_numeric_question("", field_type="number"))
        self.assertFalse(self.agent._is_numeric_question("Tell us about your strengths"))

    def test_mark_skip_due_to_requirement(self) -> None:
        self.agent._mark_skip_due_to_requirement("Need 5 years", 2, 5)
        self.assertTrue(self.agent._skip_current_job)
        self.assertIn("Experience requirement not met", self.agent._skip_reason)


if __name__ == "__main__":
    unittest.main()
