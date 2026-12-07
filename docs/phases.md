# Phases

Status as of this document. Each phase lists what it does, what it does not do,
and how it is tested.

## Phase 0: Foundation (merged)
**Does:** config schema (`config/filters.default.yaml`, `config/preferences.default.md`),
blank profile template (`templates/profile.template.md`), resume template
(`templates/resume.template.html`, single column, CSS written once), `.gitignore` for
personal data, README and this document.

**Does not (yet):** onboarding. The step that builds `user/` from the templates is not
written. Until it exists, the scorer and filter fall back to the neutral defaults.

**Tested by:** YAML validation, and a diff scan for personal terms before each commit.

## Phase 1: Score (merged)
**Does:** `straightline/score.py` computes a score from 0 to 100. Start at a base of 60,
add weights for matched strengths, subtract weights for matched soft gaps, clamp to 0 to
100. Inclusive-language postings use a lower threshold (65 instead of 75) and halve the
soft penalties. Hard excludes reject with no score, but only when the term sits on a line
that states a requirement. Trap flags report embedded instructions and AI restrictions.
The output is a verdict block with the score, the decision, and an estimated token count.

**Does not:** call a model. Does not write resumes. The confirm gate lives in
`AGENTS.md`, which is the agent instructions, not in code.

**Tested by:** 13 unit tests (arithmetic, clamping, thresholds, hard-exclude rules, trap
flags) and nine sample postings with expected outcomes (`tests/test_fixtures.py`).

## Phase 2: Filter (in progress, this PR)
**Does:** `straightline/filter.py`, run before scoring, in this order:
1. **Duplicate.** Company and role are normalized and checked against `user/tracker.csv`.
2. **Hard-exclude gate.** The same rules as the scorer. A reject costs no score.
3. **Red title.** Titles on the red list are skipped. Matched as whole words.
4. **Green or amber.** Green (target titles) and amber (anything else) go to the scorer.

It also builds the **saved-search string** for job boards from the target titles, the
search keywords, and the red titles as an exclude group. And it prints a **batch table**
with the company, role, decision, and reason. The table never includes the posting text.

**Does not:** fetch postings, touch the network, or call a model.

**Tested by:** 27 unit tests in total, including duplicate matching, whole-word title
matching, the order of the checks, the exact search string, an injected instruction that
must not change the decision, and a check that the table omits the posting text.

## Phase 3: Generate resume (planned)
**Will do:** build the body of a tailored resume from the profile, then render it to PDF
with WeasyPrint. Only after the user confirms.

**Rules it must follow:** use only facts in the profile; reword only to match terms the
user actually has; report required terms the user lacks as gaps; single column; standard
headings; CSS is never re-emitted.

**Test plan:** a model-based evaluation suite (promptfoo) for truthfulness, injection
resistance, and the confirm gate. Deterministic checks for the rendered PDF: selectable
text, the section headings, and no table or image elements.

## Phase 4: Track (planned)
**Will do:** append the verdict and decision to `user/tracker.csv`, classify replies
(rejected, interview, offer, closed, ghosted), and store user corrections as dated rules
in `user/preferences.md`.

**Test plan:** the tracker columns match what Phase 2 reads, and a round-trip test writes
a row and then finds it as a duplicate.
