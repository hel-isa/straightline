"""Phase 2: filter jobs before scoring. Deterministic: no LLM, no network.

Order for each job:
1. Duplicate: already in the local tracker (company and role match).
2. Hard-exclude gate: same rules as the scorer, so a reject costs no score.
3. Red title: skip without scoring.
4. Green or amber title: send to the scorer.

Job files: the first non-empty line is the role, the second is the company,
and the whole file is the posting text.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from straightline.score import ROOT, find_hard_excludes, load_filters

USER_TRACKER = ROOT / "user" / "tracker.csv"


def normalize(text: str) -> str:
    text = re.sub(r"[^a-z0-9+#/ ]+", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def _has_term(text: str, term: str) -> bool:
    """Whole-word match on normalized text, so 'SRE' does not match 'sresomething'."""
    needle = normalize(term)
    return bool(needle) and re.search(r"\b" + re.escape(needle) + r"\b", normalize(text)) is not None


def load_tracker_keys(path: Path) -> set[tuple[str, str]]:
    if not path.exists():
        return set()
    with open(path, newline="", encoding="utf-8") as fh:
        return {(normalize(r.get("company", "")), normalize(r.get("role", ""))) for r in csv.DictReader(fh)}


def title_class(role: str, cfg: dict) -> str:
    if any(_has_term(role, term) for term in cfg.get("red_titles") or []):
        return "red"
    if any(_has_term(role, term) for term in cfg.get("target_titles") or []):
        return "green"
    return "amber"


@dataclass(frozen=True)
class Decision:
    company: str
    role: str
    action: str   # "duplicate" | "fast_reject" | "skip" | "score"
    reason: str


def decide(company: str, role: str, text: str, cfg: dict, tracker_keys: set) -> Decision:
    if (normalize(company), normalize(role)) in tracker_keys:
        return Decision(company, role, "duplicate", "already in tracker")
    hard = find_hard_excludes(text, cfg)
    if hard:
        return Decision(company, role, "fast_reject", "; ".join(hard))
    cls = title_class(role, cfg)
    if cls == "red":
        return Decision(company, role, "skip", "red title")
    if cls == "green":
        return Decision(company, role, "score", "target title")
    return Decision(company, role, "score", "title not on either list")


def parse_job_file(path: Path) -> tuple[str, str, str]:
    text = path.read_text(encoding="utf-8")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    role = lines[0] if lines else ""
    company = lines[1] if len(lines) > 1 else ""
    return company, role, text


def build_search_string(cfg: dict) -> str:
    titles = cfg.get("target_titles") or []
    if not titles:
        raise ValueError("target_titles is empty: add titles to the filters file first")
    search = cfg.get("search") or {}

    def group(items):
        return "(" + " OR ".join(f'"{item.replace(chr(34), "")}"' for item in items) + ")"

    out = group(titles)
    if search.get("keywords"):
        out += " AND " + group(search["keywords"])
    excluded = list(dict.fromkeys(list(search.get("exclude") or []) + list(cfg.get("red_titles") or [])))
    if excluded:
        out += " NOT " + group(excluded)
    return out


def format_table(decisions: list[Decision]) -> str:
    rows = [("Company", "Role", "Decision", "Reason")]
    rows += [(d.company, d.role, d.action, d.reason) for d in decisions]
    widths = [max(len(row[i]) for row in rows) for i in range(4)]
    return "\n".join(
        " | ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip() for row in rows
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Filter job postings before scoring.")
    parser.add_argument("jobs", nargs="*", help="job files (text or markdown)")
    parser.add_argument("--filters", type=Path, default=None)
    parser.add_argument("--tracker", type=Path, default=USER_TRACKER)
    parser.add_argument("--search", action="store_true", help="print the saved-search string and exit")
    args = parser.parse_args(argv)

    cfg = load_filters(args.filters)
    if args.search:
        print(build_search_string(cfg))
        return 0
    keys = load_tracker_keys(args.tracker)
    decisions = []
    for name in args.jobs:
        company, role, text = parse_job_file(Path(name))
        decisions.append(decide(company, role, text, cfg, keys))
    print(format_table(decisions))
    return 0


if __name__ == "__main__":
    sys.exit(main())
