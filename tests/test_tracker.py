import datetime as dt
import shutil
import tempfile
import unittest
from pathlib import Path

from straightline.filter import load_tracker_keys
from straightline.tracker import (
    DuplicateError, add_job, add_rule, classify_reply, find_ghosted, latest_status, record_status,
)

D = dt.date(2026, 12, 1)


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.tracker = self.tmp / "tracker.csv"
        self.status = self.tmp / "status.csv"
        self.prefs = self.tmp / "preferences.md"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_add_writes_header_and_row(self):
        add_job(self.tracker, "Example Co", "Application Security Engineer", 88, "GENERATE", "strengths match", D)
        lines = self.tracker.read_text().splitlines()
        self.assertEqual(lines[0], "date,company,role,score,verdict,reason")
        self.assertIn("2026-12-01,Example Co,Application Security Engineer,88,GENERATE", lines[1])

    def test_duplicate_is_rejected(self):
        add_job(self.tracker, "Example Co", "Security Engineer", 70, "SKIP", "", D)
        with self.assertRaises(DuplicateError):
            add_job(self.tracker, "example  co", "SECURITY ENGINEER", 80, "GENERATE", "", D)

    def test_unknown_verdict_is_rejected(self):
        with self.assertRaises(ValueError):
            add_job(self.tracker, "Example Co", "Security Engineer", 70, "MAYBE", "", D)

    def test_rows_written_here_are_read_by_the_filter(self):
        add_job(self.tracker, "Example Co", "Security Engineer", 70, "SKIP", "", D)
        keys = load_tracker_keys(self.tracker)
        self.assertIn(("example co", "security engineer"), keys)

    def test_reply_classification(self):
        self.assertEqual(classify_reply("Thank you for applying. We received your application."), "Applied")
        self.assertEqual(classify_reply("We would like to schedule a call next week."), "Interview")
        self.assertEqual(classify_reply("Unfortunately we will not be moving forward."), "Rejected")
        self.assertEqual(classify_reply("We are pleased to offer you the role."), "Offer")
        self.assertEqual(classify_reply("The position has been filled."), "Closed")
        self.assertEqual(classify_reply("Hello there."), "Unclassified")

    def test_rejection_mentioning_interview_is_rejected(self):
        self.assertEqual(classify_reply("Unfortunately we will not be moving forward to interview."), "Rejected")

    def test_latest_status_wins(self):
        record_status(self.status, "Example Co", "Security Engineer", "Applied", today=dt.date(2026, 11, 1))
        record_status(self.status, "Example Co", "Security Engineer", "Interview", today=dt.date(2026, 11, 5))
        latest = latest_status(self.status)
        self.assertEqual(latest[("example co", "security engineer")].status, "Interview")

    def test_ghosted_after_threshold(self):
        record_status(self.status, "Old Co", "Security Engineer", "Applied", today=dt.date(2026, 11, 1))
        record_status(self.status, "New Co", "Security Engineer", "Applied", today=dt.date(2026, 11, 28))
        ghosted = find_ghosted(self.status, days=14, today=D)
        self.assertEqual([e.company for e in ghosted], ["Old Co"])

    def test_answered_application_is_not_ghosted(self):
        record_status(self.status, "Old Co", "Security Engineer", "Applied", today=dt.date(2026, 11, 1))
        record_status(self.status, "Old Co", "Security Engineer", "Rejected", today=dt.date(2026, 11, 3))
        self.assertEqual(find_ghosted(self.status, days=14, today=D), [])

    def test_unknown_status_is_rejected(self):
        with self.assertRaises(ValueError):
            record_status(self.status, "Example Co", "Security Engineer", "Maybe", today=D)

    def test_rule_is_saved_once(self):
        self.assertTrue(add_rule(self.prefs, "no em dashes in resumes", D))
        self.assertFalse(add_rule(self.prefs, "no em dashes in resumes", D))
        self.assertEqual(self.prefs.read_text().count("no em dashes"), 1)

    def test_empty_rule_is_rejected(self):
        with self.assertRaises(ValueError):
            add_rule(self.prefs, "   ", D)


if __name__ == "__main__":
    unittest.main()
