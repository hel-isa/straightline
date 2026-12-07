"""Onboarding: create the local user/ folder from the templates, then check it.

Nothing here reads or writes personal data beyond the user's own files in user/.
`init` never overwrites an existing file unless --force is given, and never
overwrites profile.md with --force. The user fills in the profile by hand, or with
the agent asking one fact at a time, and confirms each fact.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

import yaml

from straightline.score import ROOT

USER_DIR = ROOT / "user"
TEMPLATES = ROOT / "templates"
CONFIG = ROOT / "config"

REQUIRED_PROFILE_FIELDS = ("name", "headline", "work_authorization")
TRACKER_HEADER = "date,company,role,score,verdict,reason\n"


def init(user_dir: Path = USER_DIR, force: bool = False) -> list[str]:
    """Copy templates into user_dir. Returns the list of files written."""
    user_dir.mkdir(parents=True, exist_ok=True)
    plan = {
        "profile.md": TEMPLATES / "profile.template.md",
        "preferences.md": CONFIG / "preferences.default.md",
        "filters.yaml": CONFIG / "filters.default.yaml",
    }
    written = []
    for name, source in plan.items():
        target = user_dir / name
        if target.exists() and (name == "profile.md" or not force):
            continue
        shutil.copyfile(source, target)
        written.append(name)
    tracker = user_dir / "tracker.csv"
    if not tracker.exists():
        tracker.write_text(TRACKER_HEADER, encoding="utf-8")
        written.append("tracker.csv")
    return written


def check(user_dir: Path = USER_DIR) -> list[str]:
    """Return a list of problems. An empty list means the folder is ready."""
    problems: list[str] = []

    profile = user_dir / "profile.md"
    if not profile.exists():
        problems.append("profile.md is missing: run `init` first")
    else:
        text = profile.read_text(encoding="utf-8")
        for field in REQUIRED_PROFILE_FIELDS:
            if re.search(rf"^- {field}:\s*$", text, re.MULTILINE):
                problems.append(f"profile.md: '{field}' is empty")
        if re.search(r"^- \(", text, re.MULTILINE):
            problems.append("profile.md: placeholder lines '- (...)' are still in the file")

    filters = user_dir / "filters.yaml"
    if not filters.exists():
        problems.append("filters.yaml is missing: run `init` first")
    else:
        try:
            cfg = yaml.safe_load(filters.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as exc:
            problems.append(f"filters.yaml does not parse: {exc}")
        else:
            if not cfg.get("target_titles"):
                problems.append("filters.yaml: target_titles is empty")
            signals = (cfg.get("signals") or {}).get("add") or []
            if not any(s.get("keywords") for s in signals):
                problems.append("filters.yaml: no strength signal has keywords, so every score will be the base")

    tracker = user_dir / "tracker.csv"
    if not tracker.exists():
        problems.append("tracker.csv is missing: run `init` first")
    elif not tracker.read_text(encoding="utf-8").startswith("date,company,role"):
        problems.append("tracker.csv: header does not match the expected columns")

    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Set up and check the local user/ folder.")
    sub = parser.add_subparsers(dest="command", required=True)
    init_p = sub.add_parser("init", help="create user/ from the templates")
    init_p.add_argument("--force", action="store_true", help="overwrite filters and preferences (never profile)")
    sub.add_parser("check", help="report what is still missing")
    args = parser.parse_args(argv)

    if args.command == "init":
        written = init(force=args.force)
        print("created: " + (", ".join(written) if written else "nothing (files already exist)"))
        print("next: fill in user/profile.md and user/filters.yaml, then run `check`")
        return 0

    problems = check()
    if problems:
        for problem in problems:
            print(f"- {problem}")
        return 1
    print("ready")
    return 0


if __name__ == "__main__":
    sys.exit(main())
