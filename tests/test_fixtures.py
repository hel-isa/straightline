"""Run the scorer on fictional job descriptions and compare with hand-written expectations.

The expectations in examples/fixtures/expected.json were written by hand before running
the scorer. A failing case means the scorer or the fixture is wrong, and needs a look.
"""
import json
import unittest
from pathlib import Path

from straightline.score import load_filters, score_job

FIXTURES = Path(__file__).resolve().parent.parent / "examples" / "fixtures"
CFG = load_filters(FIXTURES / "filters.fake.yaml")
EXPECTED = json.loads((FIXTURES / "expected.json").read_text(encoding="utf-8"))


class FixtureTests(unittest.TestCase):
    def test_all_fixtures(self):
        for name, want in EXPECTED.items():
            with self.subTest(job=name):
                text = (FIXTURES / "jobs" / name).read_text(encoding="utf-8")
                got = score_job(text, CFG)
                self.assertEqual(got.rejected, want["rejected"], name)
                if want["rejected"]:
                    ids = {hit.split(":")[0] for hit in got.hard_excludes}
                    for expected_id in want["hard_excludes"]:
                        self.assertIn(expected_id, ids, name)
                else:
                    self.assertEqual(got.score, want["score"], name)
                    self.assertEqual(got.threshold, want["threshold"], name)
                    self.assertEqual(got.recommend, want["recommend"], name)
                    self.assertEqual(sorted(got.traps), sorted(want["traps"]), name)


if __name__ == "__main__":
    unittest.main()
