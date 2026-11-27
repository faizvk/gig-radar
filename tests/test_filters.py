import time
import unittest

from gig_radar import filters

PROFILE = {
    "skills": ["react", "next.js", "fastapi", "api"],
    "avoid": ["logo design", "unpaid"],
    "min_budget_usd": 80,
    "max_freelancer_bids": 60,
    "max_age_hours": 72,
}


def gig(**kw):
    base = {
        "key": "freelancer:1", "source": "freelancer", "title": "Build a React dashboard",
        "description": "Need a Next.js and React admin panel.", "posted_ts": int(time.time()),
        "budget": "USD 200–400", "kind": "fixed",
        "extra": {"bids": 10, "currency": "USD", "budget_min": 200, "budget_max": 400},
    }
    base.update(kw)
    return base


class PrefilterTest(unittest.TestCase):
    def run_one(self, g, seen=None):
        kept, dropped = filters.prefilter([g], PROFILE, seen or {})
        return kept, dropped

    def test_keeps_matching_gig(self):
        kept, _ = self.run_one(gig())
        self.assertEqual(len(kept), 1)
        self.assertIn("react", kept[0]["skill_hits"])

    def test_drops_seen(self):
        _, dropped = self.run_one(gig(), {"freelancer:1": 1})
        self.assertEqual(dropped, {"already seen": 1})

    def test_drops_old(self):
        _, dropped = self.run_one(gig(posted_ts=int(time.time()) - 5 * 86400))
        self.assertEqual(dropped, {"too old": 1})

    def test_hn_posts_live_longer(self):
        kept, _ = self.run_one(gig(key="hn:1", source="hn", posted_ts=int(time.time()) - 10 * 86400, extra={}))
        self.assertEqual(len(kept), 1)

    def test_drops_avoid_words(self):
        _, dropped = self.run_one(gig(description="Logo design for a React app"))
        self.assertEqual(dropped, {"avoid list": 1})

    def test_drops_crowded_freelancer_projects(self):
        _, dropped = self.run_one(gig(extra={"bids": 120, "currency": "USD", "budget_max": 400}))
        self.assertEqual(dropped, {"too many bids": 1})

    def test_drops_low_budget_after_currency_conversion(self):
        _, dropped = self.run_one(gig(extra={"bids": 5, "currency": "INR", "budget_max": 3000}))
        self.assertEqual(dropped, {"budget too low": 1})

    def test_skill_match_needs_word_boundaries(self):
        self.assertEqual(filters.skill_hits(gig(title="Rapid prototyping", description="capital"), PROFILE), [])

    def test_flags_scam_wording(self):
        g = gig(description="Contact me on telegram and pay a fee to start")
        self.assertTrue(filters.scam_flags(g))


if __name__ == "__main__":
    unittest.main()
