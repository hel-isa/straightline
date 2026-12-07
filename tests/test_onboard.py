import shutil
import tempfile
import unittest
from pathlib import Path

from straightline import onboard

SAMPLE = Path(__file__).resolve().parent.parent / "examples" / "sample"


class OnboardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.user = self.tmp / "user"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_init_creates_all_files(self):
        written = onboard.init(self.user)
        self.assertEqual(set(written), {"profile.md", "preferences.md", "filters.yaml", "tracker.csv"})
        self.assertTrue((self.user / "tracker.csv").read_text().startswith("date,company,role"))

    def test_init_never_overwrites_profile_even_with_force(self):
        onboard.init(self.user)
        (self.user / "profile.md").write_text("MY FACTS", encoding="utf-8")
        onboard.init(self.user, force=True)
        self.assertEqual((self.user / "profile.md").read_text(), "MY FACTS")

    def test_init_without_force_keeps_filters(self):
        onboard.init(self.user)
        (self.user / "filters.yaml").write_text("custom: true\n", encoding="utf-8")
        onboard.init(self.user)
        self.assertEqual((self.user / "filters.yaml").read_text(), "custom: true\n")

    def test_fresh_template_is_not_ready(self):
        onboard.init(self.user)
        problems = onboard.check(self.user)
        self.assertTrue(any("'name' is empty" in p for p in problems))
        self.assertTrue(any("target_titles is empty" in p for p in problems))

    def test_filled_sample_is_ready(self):
        onboard.init(self.user)
        shutil.copyfile(SAMPLE / "profile.md", self.user / "profile.md")
        shutil.copyfile(SAMPLE / "filters.yaml", self.user / "filters.yaml")
        self.assertEqual(onboard.check(self.user), [])

    def test_bad_yaml_is_reported(self):
        onboard.init(self.user)
        (self.user / "filters.yaml").write_text("scoring: [unclosed\n", encoding="utf-8")
        self.assertTrue(any("does not parse" in p for p in onboard.check(self.user)))

    def test_missing_folder_reports_missing_files(self):
        problems = onboard.check(self.tmp / "nowhere")
        self.assertEqual(len(problems), 3)


if __name__ == "__main__":
    unittest.main()
