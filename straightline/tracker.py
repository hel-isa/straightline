"""Phase 4: track applications locally and record what happened.

Files, all in user/ (git-ignored):
- tracker.csv: one row per job processed (date, company, role, score, verdict, reason)
- status.csv: one row per status change (date, company, role, status, note)
- preferences.md: dated rules the user taught the agent

Reply classification is deterministic keyword matching. It is a first pass for the
user to confirm, not a final decision.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from straightline.filter import normalize
from straightline.score import ROOT

USER_DIR = ROOT / "user"
TRACKER_FIELDS = ["date", "company", "role", "score", "verdict", "reason"]
STATUS_FIELDS = ["date", "company", "role", "status", "note"]
STATUSES = ("Applied", "Interview", "Offer", "Rejected", "Closed", "Ghosted", "Unclassified")

# Order matters: a rejection that mentions "interview" must be read as a rejection.
_RULES = [
    ("Rejected", [r"unfortunately", r"not moving forward", r"not (be )?(selected|proceeding)",
                  r"other candidates", r"decided to (move|go) forward with", r"won'?t be moving forward"]),
    ("Offer", [r"pleased to offer", r"offer letter", r"extend (you )?an offer", r"we would like to offer"]),
    ("Interview", [r"interview", r"schedule (a )?(call|chat|time)", r"would like to (speak|talk|meet)",
                   r"availability"]),
    ("Closed", [r"position (has been|is) (filled|closed)", r"no longer (accepting|hiring|open)",
                r"role (has been )?closed"]),
    ("Applied", [r"received your application", r"thank you for (applying|your application)",
                 r"application (was|has been) (received|submitted)"]),
]


class DuplicateError(ValueError):
    """The job is already in the tracker."""


@dataclass(frozen=True)
class Event:
    date: str
    company: str
    role: str
    status: str
    note: str


def _key(company: str, role: str) -> tuple[str, str]:
    return normalize(company), normalize(role)


def _read_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _append(path: Path, fields: list[str], row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists() or path.stat().st_size == 0
    with open(path, "a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        if new_file:
            writer.writeheader()
        writer.writerow({k: row.get(k, "") for k in fields})


def add_job(path: Path, company: str, role: str, score: int, verdict: str, reason: str,
            today: dt.date | None = None) -> None:
    """Add one processed job. Raises DuplicateError if it is already there."""
    if verdict not in ("GENERATE", "SKIP", "FAST-REJECT", "DUPLICATE"):
        raise ValueError(f"unknown verdict: {verdict}")
    existing = {_key(r["company"], r["role"]) for r in _read_rows(path)}
    if _key(company, role) in existing:
        raise DuplicateError(f"already tracked: {company} / {role}")
    _append(path, TRACKER_FIELDS, {
        "date": (today or dt.date.today()).isoformat(), "company": company, "role": role,
        "score": score, "verdict": verdict, "reason": reason,
    })


def classify_reply(text: str) -> str:
    lowered = normalize(text)
    for status, patterns in _RULES:
        if any(re.search(p, lowered) for p in patterns):
            return status
    return "Unclassified"


def record_status(path: Path, company: str, role: str, status: str, note: str = "",
                  today: dt.date | None = None) -> None:
    if status not in STATUSES:
        raise ValueError(f"unknown status: {status}")
    _append(path, STATUS_FIELDS, {
        "date": (today or dt.date.today()).isoformat(), "company": company, "role": role,
        "status": status, "note": note,
    })


def latest_status(path: Path) -> dict[tuple[str, str], Event]:
    latest: dict[tuple[str, str], Event] = {}
    for r in _read_rows(path):
        event = Event(r["date"], r["company"], r["role"], r["status"], r.get("note", ""))
        key = _key(event.company, event.role)
        if key not in latest or event.date >= latest[key].date:
            latest[key] = event
    return latest


def find_ghosted(status_path: Path, days: int, today: dt.date | None = None) -> list[Event]:
    """Applied, with no later status, for at least `days` days."""
    today = today or dt.date.today()
    out = []
    for event in latest_status(status_path).values():
        if event.status != "Applied":
            continue
        age = (today - dt.date.fromisoformat(event.date)).days
        if age >= days:
            out.append(event)
    return out


def add_rule(preferences: Path, rule: str, today: dt.date | None = None) -> bool:
    """Append a dated rule to preferences.md. Returns False if it is already there."""
    rule = rule.strip()
    if not rule:
        raise ValueError("rule is empty")
    line = f"- [stated] {(today or dt.date.today()).isoformat()}: {rule}"
    current = preferences.read_text(encoding="utf-8") if preferences.exists() else ""
    if any(rule in existing for existing in current.splitlines()):
        return False
    preferences.parent.mkdir(parents=True, exist_ok=True)
    with open(preferences, "a", encoding="utf-8") as fh:
        if current and not current.endswith("\n"):
            fh.write("\n")
        fh.write(line + "\n")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Track applications and replies locally.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--company", required=True)
    a.add_argument("--role", required=True)
    a.add_argument("--score", type=int, required=True)
    a.add_argument("--verdict", required=True)
    a.add_argument("--reason", default="")
    r = sub.add_parser("reply", help="classify a reply and record it")
    r.add_argument("--company", required=True)
    r.add_argument("--role", required=True)
    r.add_argument("--text", required=True)
    g = sub.add_parser("ghosted")
    g.add_argument("--days", type=int, default=14)
    rule = sub.add_parser("rule")
    rule.add_argument("--text", required=True)
    args = parser.parse_args(argv)

    tracker = USER_DIR / "tracker.csv"
    status = USER_DIR / "status.csv"
    prefs = USER_DIR / "preferences.md"
    try:
        if args.cmd == "add":
            add_job(tracker, args.company, args.role, args.score, args.verdict, args.reason)
            print("added")
        elif args.cmd == "reply":
            label = classify_reply(args.text)
            record_status(status, args.company, args.role, label, note="from reply text")
            print(f"recorded: {label} (confirm this before relying on it)")
        elif args.cmd == "ghosted":
            for event in find_ghosted(status, args.days):
                print(f"{event.company} | {event.role} | applied {event.date}")
        elif args.cmd == "rule":
            print("saved" if add_rule(prefs, args.text) else "already saved")
    except DuplicateError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
