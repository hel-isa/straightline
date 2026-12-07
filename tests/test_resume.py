import tempfile
import unittest
from pathlib import Path

from straightline.resume import (
    PlanError, generate, parse_profile, render_body, validate_plan,
)

SAMPLE = Path(__file__).resolve().parent.parent / "examples" / "sample"
PROFILE = (SAMPLE / "profile.md").read_text(encoding="utf-8")
POSTING = (SAMPLE / "jobs" / "strong_match.md").read_text(encoding="utf-8")
JOB = "Security Engineer, Example Corp"


def good_plan(**overrides):
    plan = {
        "summary": ["Application security engineer with five years of tooling and vulnerability management work."],
        "skills": ["SAST", "SCA", "Python"],
        "experience": [{"job": JOB, "bullets": ["Cut open findings by 60 percent over one year by adding triage rules"]}],
        "certifications": ["Cloud security fundamentals, 2024, held"],
        "education": [],
        "matched_terms": ["SAST", "Python"],
    }
    plan.update(overrides)
    return plan


class ParseTests(unittest.TestCase):
    def test_parses_identity_and_sections(self):
        p = parse_profile(PROFILE)
        self.assertEqual(p.name, "Jordan Example")
        self.assertIn("SAST", p.skills)
        self.assertEqual(p.jobs[0].heading, JOB)
        self.assertEqual(p.jobs[0].dates, "Jan 2021 - Dec 2025")
        self.assertEqual(p.jobs[0].bullets[0], "Cut open findings by 60 percent over one year by adding triage rules")
        self.assertEqual(p.jobs[0].tools, ["Python", "Azure", "CI/CD pipelines"])

    def test_known_gaps_are_not_facts(self):
        p = parse_profile(PROFILE)
        self.assertNotIn("Rust", p.facts())


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.profile = parse_profile(PROFILE)

    def test_valid_plan_passes(self):
        validate_plan(good_plan(), self.profile, POSTING)

    def test_invented_skill_is_rejected(self):
        with self.assertRaises(PlanError):
            validate_plan(good_plan(skills=["Kubernetes"]), self.profile, POSTING)

    def test_reworded_bullet_is_rejected(self):
        plan = good_plan(experience=[{"job": JOB, "bullets": ["Cut findings by 60 percent"]}])
        with self.assertRaises(PlanError):
            validate_plan(plan, self.profile, POSTING)

    def test_unknown_job_is_rejected(self):
        plan = good_plan(experience=[{"job": "CTO, Imaginary Ltd", "bullets": []}])
        with self.assertRaises(PlanError):
            validate_plan(plan, self.profile, POSTING)

    def test_matched_term_must_be_in_posting(self):
        with self.assertRaises(PlanError):
            validate_plan(good_plan(matched_terms=["Azure"]), self.profile, "Required: SAST only.")

    def test_matched_term_must_be_in_profile(self):
        with self.assertRaises(PlanError):
            validate_plan(good_plan(matched_terms=["Kubernetes"]), self.profile, "Required: Kubernetes.")

    def test_bad_date_format_is_rejected(self):
        bad = parse_profile(PROFILE.replace("Jan 2021 - Dec 2025", "2021-2025"))
        with self.assertRaises(PlanError):
            validate_plan(good_plan(), bad, POSTING)

    def test_dash_in_profile_text_is_rejected(self):
        dashed = parse_profile(PROFILE.replace("Cut open", "Cut—open"))
        plan = good_plan(experience=[{"job": JOB, "bullets": ["Cut—open findings by 60 percent over one year by adding triage rules"]}])
        with self.assertRaises(PlanError):
            validate_plan(plan, dashed, POSTING)


class GenerateTests(unittest.TestCase):
    def setUp(self):
        self.profile = parse_profile(PROFILE)

    def test_refuses_without_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(PermissionError):
                generate(PROFILE, POSTING, good_plan(), Path(tmp), confirmed=False)
            self.assertFalse((Path(tmp) / "resume.md").exists())

    def test_writes_markdown_when_confirmed(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = generate(PROFILE, POSTING, good_plan(), Path(tmp), confirmed=True)
            self.assertEqual(out.name, "resume.md")
            text = out.read_text(encoding="utf-8")
            self.assertIn("## Professional Experience", text)
            self.assertNotIn("<", text)  # no HTML in the output

    def test_output_has_no_tables_or_images(self):
        body = render_body(good_plan(), self.profile)
        self.assertNotIn("|", body)  # no tables
        self.assertNotIn("![", body)  # no images

    def test_raw_html_in_profile_is_not_rendered_as_markup(self):
        profile = parse_profile(PROFILE.replace("Jordan Example", "Jordan <script>"))
        body = render_body(good_plan(), profile)
        self.assertIn("# Jordan <script>", body)  # plain text, not an HTML element

    def test_section_headings_are_standard(self):
        body = render_body(good_plan(), self.profile)
        for heading in ("Professional Summary", "Core Skills", "Professional Experience", "Certifications"):
            self.assertIn(f"## {heading}", body)


if __name__ == "__main__":
    unittest.main()
