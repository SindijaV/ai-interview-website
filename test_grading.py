import unittest
from grading import grade, missing


class GradingTest(unittest.TestCase):
    def mark(self, first, second, quote, verdict="partial"):
        pair = [{"title": "AI", "point": "Review AI."}] * 2
        chat = [{"content": s} for s in ("Explain AI", first, "Give an example", second)]
        row = dict(topic="AI", verdict=verdict, evidence=quote, strengths="Shows understanding.",
                   gaps="Missing example.", corrections="No errors.")
        return grade(pair, chat, dict(first=row, second=row, recommendation="Good work!"))

    def test_placeholders_override_praise(self):
        for text in ("new test", "New test!", "test 123", "pass", "I don't know", "???", "   "):
            data = self.mark(text, text, text)
            self.assertNotIn("Shows understanding", str(data))
            self.assertNotIn("Good work", str(data))
            for key in ("first", "second"):
                self.assertEqual(data[key]["assessment"], "Unanswered. No credit.")

    def test_only_credit_the_answer_with_evidence(self):
        data = self.mark("new test", "A spam filter", "spam filter")
        self.assertIn("Unanswered", data["first"]["assessment"])
        self.assertIn("spam filter", data["second"]["strengths"])
        data = self.mark("A classifier", "A spam filter", "spam filter")
        self.assertNotIn("Shows understanding", data["first"]["strengths"])

    def test_short_answers_and_factual_errors(self):
        self.assertFalse(missing("RAG"))
        self.assertFalse(missing("Test a new model on unseen data."))
        self.assertTrue(missing("Explain AI?", "Explain AI"))
        data = self.mark("AI is always correct", "pass", "", "incorrect")
        self.assertEqual(data["first"]["assessment"], "Incorrect.")
        self.assertNotIn("Shows understanding", str(data))
