import time
import unittest

from gig_radar import report

GIG = {
    "key": "hn:1", "source": "hn", "title": "Acme <Contract> | React", "url": "https://example.com/1",
    "description": "", "posted_ts": int(time.time()) - 3600, "budget": "", "kind": "contract",
    "extra": {}, "skill_hits": ["react"], "score": 72,
    "ai": {"fit": 80, "win": 60, "why": "Small React job", "red_flags": []},
    "kit": {"summary": "Fix a dashboard", "proposal": "Hi <team>, ...", "price": "USD 300 fixed",
            "timeline": "4 days", "milestones": ["50% start", "50% delivery"],
            "questions": ["Repo access?"], "follow_up": "Hi again", "prep": ["Check site"], "risks": ""},
}


class ReportTest(unittest.TestCase):
    def test_markdown_has_proposal_and_quote(self):
        md = report.markdown("2026-11-27", [GIG], {"hn": 1}, {})
        self.assertIn("### Proposal (copy this)", md)
        self.assertIn("USD 300 fixed", md)
        self.assertIn("1h ago", md)

    def test_markdown_empty_day(self):
        self.assertIn("No strong matches today.", report.markdown("2026-11-27", [], {}, {}))

    def test_telegram_escapes_html(self):
        msgs = report.telegram_messages("2026-11-27", [GIG], "")
        self.assertEqual(len(msgs), 2)
        self.assertIn("&lt;Contract&gt;", msgs[1])
        self.assertIn("&lt;team&gt;", msgs[1])
        self.assertNotIn("<Contract>", msgs[1])


if __name__ == "__main__":
    unittest.main()
