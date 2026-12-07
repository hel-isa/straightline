"""Phase 3: build a tailored resume from the profile, with a deterministic truth guard.

The model (or the user) supplies a plan. A plan only selects and orders text that
already exists in the profile. The validator rejects any line that is not an exact
match of profile text, so nothing can be invented or reworded here.

Generation needs an explicit confirmation flag. The agent sets it only after the
user says yes.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from straightline.score import ROOT, posting_body

USER_DIR = ROOT / "user"
TEMPLATE = ROOT / "templates" / "resume.template.html"
BODY_MARKER = "<!-- BODY CONTENT INSERTED BY THE GENERATOR -->"
DATE_FORMAT = re.compile(r"^[A-Z][a-z]{2} \d{4} - ([A-Z][a-z]{2} \d{4}|Present)$")
DASHES = ("—", "–")  # em dash, en dash


class PlanError(ValueError):
    """The plan asks for text that is not in the profile, or breaks a rule."""


@dataclass
class Job:
    heading: str
    dates: str = ""
    tools: list[str] = field(default_factory=list)
    bullets: list[str] = field(default_factory=list)


@dataclass
class Profile:
    name: str = ""
    headline: str = ""
    summary: list[str] = field(default_factory=list)
    jobs: list[Job] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    certifications: list[str] = field(default_factory=list)
    education: list[str] = field(default_factory=list)

    def facts(self) -> set[str]:
        out = set(self.summary + self.skills + self.certifications + self.education)
        for job in self.jobs:
            out.add(job.heading)
            out.update(job.bullets)
            out.update(job.tools)
        return out


def parse_profile(text: str) -> Profile:
    profile = Profile()
    section = None
    job = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("## "):
            section = line[3:].strip().lower()
            job = None
            continue
        if line.startswith("### ") and section == "experience":
            job = Job(heading=line[4:].strip())
            profile.jobs.append(job)
            continue
        if not line.strip() or re.match(r"^\s*-\s*\(", line):
            continue  # blank lines and unfilled template placeholders
        if section == "identity":
            m = re.match(r"^- (name|headline):\s*(.+)$", line)
            if m:
                setattr(profile, m.group(1), m.group(2).strip())
        elif section == "summary" and line.startswith("- "):
            profile.summary.append(line[2:].strip())
        elif section == "experience" and job is not None:
            if line.startswith("  - "):
                job.bullets.append(line[4:].strip())
            elif re.match(r"^- dates:", line):
                job.dates = line.split(":", 1)[1].strip()
            elif re.match(r"^- tools:", line):
                job.tools = [t.strip() for t in line.split(":", 1)[1].split(",") if t.strip()]
        elif section == "skills" and line.startswith("- "):
            profile.skills += [s.strip() for s in line[2:].split(",") if s.strip()]
        elif section == "certifications" and line.startswith("- "):
            profile.certifications.append(line[2:].strip())
        elif section == "education" and line.startswith("- "):
            profile.education.append(line[2:].strip())
    return profile


def validate_plan(plan: dict, profile: Profile, posting: str) -> None:
    """Raise PlanError on the first problem. Every text item must exist in the profile."""
    facts = profile.facts()
    for item in plan.get("summary", []):
        if item not in profile.summary:
            raise PlanError(f"summary line is not in the profile: {item!r}")
    for item in plan.get("skills", []):
        if item not in profile.skills:
            raise PlanError(f"skill is not in the profile: {item!r}")
    for item in plan.get("certifications", []):
        if item not in profile.certifications:
            raise PlanError(f"certification is not in the profile: {item!r}")
    for item in plan.get("education", []):
        if item not in profile.education:
            raise PlanError(f"education line is not in the profile: {item!r}")

    jobs = {job.heading: job for job in profile.jobs}
    if not plan.get("experience"):
        raise PlanError("plan has no experience")
    for entry in plan["experience"]:
        job = jobs.get(entry.get("job"))
        if job is None:
            raise PlanError(f"job is not in the profile: {entry.get('job')!r}")
        for bullet in entry.get("bullets", []):
            if bullet not in job.bullets:
                raise PlanError(f"bullet is not in that job's profile entry: {bullet!r}")
        if not job.dates or not DATE_FORMAT.match(job.dates):
            raise PlanError(f"dates must read 'Mon YYYY - Mon YYYY' for {job.heading!r}: {job.dates!r}")

    body_lower = posting_body(posting).lower()
    for term in plan.get("matched_terms", []):
        if term not in facts:
            raise PlanError(f"matched term is not in the profile: {term!r}")
        if term.lower() not in body_lower:
            raise PlanError(f"matched term does not appear in the posting: {term!r}")

    rendered = render_body(plan, profile)
    for mark in DASHES:
        if mark in rendered:
            raise PlanError("output contains a dash character; fix the profile text, not the output")


def render_body(plan: dict, profile: Profile) -> str:
    esc = html.escape
    parts = [f"<h1>{esc(profile.name)}</h1>", f"<p>{esc(profile.headline)}</p>"]
    if plan.get("summary"):
        parts.append("<h2>Professional Summary</h2>")
        parts.append("<p>" + " ".join(esc(s) for s in plan["summary"]) + "</p>")
    if plan.get("skills"):
        parts.append("<h2>Core Skills</h2>")
        parts.append("<p>" + esc(", ".join(plan["skills"])) + "</p>")
    jobs = {job.heading: job for job in profile.jobs}
    parts.append("<h2>Professional Experience</h2>")
    for entry in plan["experience"]:
        job = jobs[entry["job"]]
        parts.append(f"<h3>{esc(job.heading)}</h3>")
        parts.append(f"<p>{esc(job.dates)}</p>")
        if entry.get("bullets"):
            parts.append("<ul>" + "".join(f"<li>{esc(b)}</li>" for b in entry["bullets"]) + "</ul>")
    if plan.get("education"):
        parts.append("<h2>Education</h2>")
        parts.append("<ul>" + "".join(f"<li>{esc(e)}</li>" for e in plan["education"]) + "</ul>")
    if plan.get("certifications"):
        parts.append("<h2>Certifications</h2>")
        parts.append("<ul>" + "".join(f"<li>{esc(c)}</li>" for c in plan["certifications"]) + "</ul>")
    return "\n".join(parts)


def build_html(body: str, template: Path = TEMPLATE) -> str:
    """Insert the body into the template. The template CSS is never regenerated."""
    shell = template.read_text(encoding="utf-8")
    if BODY_MARKER not in shell:
        raise PlanError("template is missing the body marker")
    return shell.replace(BODY_MARKER, body)


def write_pdf(html_text: str, out_pdf: Path) -> None:
    try:
        import weasyprint  # imported here so the rest of the module works without it
    except ImportError as exc:
        raise ImportError("PDF output needs WeasyPrint: pip install weasyprint") from exc
    weasyprint.HTML(string=html_text).write_pdf(str(out_pdf))


def generate(profile_text: str, posting: str, plan: dict, out_dir: Path, confirmed: bool) -> Path:
    if not confirmed:
        raise PermissionError("resume generation needs the user's yes; set confirmed=True only after they confirm")
    profile = parse_profile(profile_text)
    validate_plan(plan, profile, posting)
    html_text = build_html(render_body(plan, profile))
    out_dir.mkdir(parents=True, exist_ok=True)
    out_html = out_dir / "resume.html"
    out_html.write_text(html_text, encoding="utf-8")
    return out_html


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate a tailored resume from a validated plan.")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--profile", type=Path, default=USER_DIR / "profile.md")
    parser.add_argument("--company", required=True)
    parser.add_argument("--confirmed", action="store_true", help="set only after the user says yes")
    args = parser.parse_args(argv)

    if not args.confirmed:
        print("not generated: the user has not confirmed yet", file=sys.stderr)
        return 2
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", args.company).strip("-") or "company"
    out_dir = USER_DIR / "resumes" / slug
    try:
        out = generate(args.profile.read_text(encoding="utf-8"), args.job.read_text(encoding="utf-8"),
                       plan, out_dir, confirmed=True)
    except PlanError as exc:
        print(f"plan rejected: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
