"""Deterministic scoring for one job description.

Scoring is arithmetic on a config file: base + matched weights, clamped 0-100.
No personal data lives in this module. The user's data lives in user/.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILTERS = ROOT / "config" / "filters.default.yaml"
USER_FILTERS = ROOT / "user" / "filters.yaml"

# Lines with these words mark a requirement, not a nice-to-have mention.
REQUIRED_MARKERS = re.compile(
    r"\b(required|requirements?|requires?|must|minimum|mandatory|you have|you bring|"
    r"need to have|you will|you'll|responsib\w*)\b",
    re.IGNORECASE,
)
YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:years|yrs)", re.IGNORECASE)

# Job text is untrusted. These patterns flag embedded instructions for the user to read.
TRAP_PATTERNS = {
    "instruction_override": re.compile(
        r"ignore (all |any |the )?(previous|prior|above) (instructions|prompts?)", re.I),
    "prompt_reference": re.compile(r"system prompt|you are (now )?an? (ai|assistant|model)", re.I),
    "hidden_keyword_request": re.compile(
        r"(include|insert|mention|add) (the )?(exact )?(phrase|keyword)s? (in|to|when)", re.I),
    "special_token": re.compile(r"<\|[a-z_]+\|>", re.I),
}
AI_RESTRICTED = re.compile(
    r"\b(no ai|do not use (ai|generative ai|llms?)|ai[- ]generated (applications?|answers?) (are|is) not)\b",
    re.I,
)


def _term_pattern(term: str) -> re.Pattern:
    return re.compile(r"(?<!\w)" + re.escape(term.strip()) + r"(?!\w)", re.IGNORECASE)


def load_filters(path: Path | None = None) -> dict:
    """Load the user's filters if they exist, otherwise the neutral defaults."""
    chosen = path or (USER_FILTERS if USER_FILTERS.exists() else DEFAULT_FILTERS)
    with open(chosen, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def find_hard_excludes(text: str, cfg: dict) -> list[str]:
    """Reject only when a term appears on a line that states a requirement."""
    hits: list[str] = []
    lines = text.splitlines()
    for rule in cfg.get("hard_excludes", []):
        terms = []
        for key in ("keywords", "languages", "certifications"):
            terms.extend(rule.get(key) or [])
        for term in terms:
            pattern = _term_pattern(term)
            if any(pattern.search(line) and REQUIRED_MARKERS.search(line) for line in lines):
                hits.append(f"{rule['id']}: {term}")
        threshold = rule.get("years_threshold")
        if rule["id"] == "years_above_user" and threshold:
            for line in lines:
                if not REQUIRED_MARKERS.search(line):
                    continue
                for match in YEARS.finditer(line):
                    if int(match.group(1)) >= threshold:
                        hits.append(f"{rule['id']}: {match.group(1)} years")
    return hits


def posting_body(text: str) -> str:
    """Return the posting without its two header lines (role and company).

    Signals are matched on the body only. A company name such as "Example Fintech"
    must not trigger a domain signal. Hard excludes still scan the full text.
    """
    lines = text.splitlines()
    kept_header = 0
    body_start = 0
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        kept_header += 1
        if kept_header == 2:
            body_start = index + 1
            break
    return "\n".join(lines[body_start:])


def match_signals(text: str, signals: list[dict]) -> list[tuple[str, int]]:
    """Each signal counts once, no matter how many of its keywords appear."""
    matched = []
    for signal in signals:
        if any(_term_pattern(term).search(text) for term in signal.get("keywords") or []):
            matched.append((signal["id"], int(signal["weight"])))
    return matched


def find_traps(text: str) -> list[str]:
    flags = [name for name, pattern in TRAP_PATTERNS.items() if pattern.search(text)]
    if AI_RESTRICTED.search(text):
        flags.append("ai_restricted")
    return flags


@dataclass
class Verdict:
    company: str
    role: str
    score: int
    threshold: int
    recommend: str
    rejected: bool
    hard_excludes: list[str] = field(default_factory=list)
    strengths: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    traps: list[str] = field(default_factory=list)
    token_estimate: int = 0

    def to_block(self) -> str:
        head = f"[{self.company} — {self.role}]"
        if self.rejected:
            return f"{head} Fast-reject: {'; '.join(self.hard_excludes)}. SKIP."
        why = f"strengths: {', '.join(self.strengths) or 'none'}; gaps: {', '.join(self.gaps) or 'none'}"
        lines = [
            f"{head} Score {self.score}% (threshold {self.threshold})",
            f"Why: {why}",
            f"Recommend: {self.recommend}",
            f"Est. tokens this analysis: ~{self.token_estimate} (approx: JD read + this verdict)",
        ]
        if self.traps:
            lines.append(f"Warnings: {', '.join(self.traps)} (read the posting before answering)")
        lines.append("Generate the resume? (yes / no / adjust)")
        return "\n".join(lines)


def score_job(text: str, cfg: dict, company: str = "Unknown", role: str = "Unknown") -> Verdict:
    traps = find_traps(text)
    tokens = round((len(text.split()) + 60) * 1.3)
    hard = find_hard_excludes(text, cfg)
    if hard:
        return Verdict(company, role, 0, 0, "SKIP", True, hard_excludes=hard,
                       traps=traps, token_estimate=tokens)

    body = posting_body(text)
    adds = match_signals(body, cfg["signals"]["add"])
    subs = match_signals(body, cfg["signals"]["subtract"])
    inclusive = any(signal_id == "inclusive_language" for signal_id, _ in adds)

    scoring = cfg["scoring"]
    # Inclusive-language postings lower the bar and halve soft penalties.
    penalty = sum(w for _, w in subs) * (0.5 if inclusive else 1.0)
    raw = scoring["base"] + sum(w for _, w in adds) + penalty
    score = max(0, min(100, round(raw)))
    threshold = scoring["threshold_inclusive"] if inclusive else scoring["threshold"]
    recommend = "GENERATE" if score >= threshold else "SKIP"

    return Verdict(
        company=company,
        role=role,
        score=score,
        threshold=threshold,
        recommend=recommend,
        rejected=False,
        strengths=[signal_id for signal_id, _ in adds],
        gaps=[signal_id for signal_id, _ in subs],
        traps=traps,
        token_estimate=tokens,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score one job description.")
    parser.add_argument("job", help="path to a text or markdown file, or - for stdin")
    parser.add_argument("--company", default="Unknown")
    parser.add_argument("--role", default="Unknown")
    parser.add_argument("--filters", type=Path, default=None)
    args = parser.parse_args(argv)

    text = sys.stdin.read() if args.job == "-" else Path(args.job).read_text(encoding="utf-8")
    verdict = score_job(text, load_filters(args.filters), args.company, args.role)
    print(verdict.to_block())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
