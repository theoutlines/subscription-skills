#!/usr/bin/env python3
"""Tests for paywall-teardown's scoring. Run: python3 tools/test_score.py

Regenerate the patch after editing the skill, from the repo root (BASE = a commit with Adapty's version, e.g. a5206e2):
  git add -N plugins/subscription-skills/skills/paywall-teardown
  git diff BASE -- plugins/subscription-skills/skills/paywall-teardown > scripts/patches/paywall-teardown-scoring.patch
"""
import copy
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "plugins/subscription-skills/skills/paywall-teardown")
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(SKILL, "scripts"))
import score  # noqa: E402

FULL = {c: "full" for _, _, cs in score.RUBRIC for c, _, _ in cs}


def run(conflict=False, **marks):
    return score.compute({"checks": dict(FULL, **marks), "price_conflict": conflict})


class Score(unittest.TestCase):
    def test_all_full_is_100(self):
        self.assertEqual(run()["total"], 100)

    def test_rubric_text_matches_script(self):
        text = open(os.path.join(SKILL, "references/scoring.md"), encoding="utf-8").read()
        rows = re.findall(r"^\| `(\w+)` \|.*\| (\d+) \|$", text, re.M)
        self.assertEqual(rows, [(c, str(w)) for _, _, cs in score.RUBRIC for c, w, _ in cs])

    def test_half_rounds_down(self):
        self.assertEqual(run(cta_width="half")["total"], 98)

    def test_cap_applies_only_on_conflict(self):
        self.assertEqual(run("Was $90 vs $60 a year")["total"], 85)
        self.assertEqual(run("x", period="zero", equivalent="zero", savings="zero", terms="half")["total"], 82)

    def test_bad_input_refused(self):
        bad = [{"dimensions": [{"score": 14, "max": 15}]},
               {"checks": dict(FULL, urgency="half"), "price_conflict": False},
               {"checks": dict(FULL, hero=2), "price_conflict": False},
               {"checks": dict(FULL, bonus="full"), "price_conflict": False},
               {"checks": FULL}, {"checks": FULL, "price_conflict": True},
               {"checks": {"hero": "full"}, "price_conflict": False}]
        for b in bad:
            with self.assertRaises(ValueError):
                score.compute(b)

    def test_change_lists_moved_checks(self):
        old = {"score": {"checks": dict(FULL, hero="zero"), "price_conflict": False}}
        new = copy.deepcopy(old)
        new["score"]["checks"]["hero"] = "full"
        self.assertIn("Change: 97 -> 100\n- Hero is relevant: zero -> full (+3)", score.report(new, old))

    def test_example(self):
        with open(os.path.join(SKILL, "scripts/example.json"), encoding="utf-8") as fh:
            self.assertTrue(score.report(json.load(fh)).startswith("Total: 28/100 · Needs work"))


if __name__ == "__main__":
    unittest.main()
