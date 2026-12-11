# Phases

Status and what each phase does. Each phase lists what it does not do and how it is tested.
PR numbers are in brackets so you can follow each change.

| Phase | Scope | Status |
|---|---|---|
| 0: Foundation | config, templates, ignore rules, docs | merged [#1] |
| 0: Onboarding | create user/ from templates, check it | in review [#11] |
| 1: Score | deterministic scoring and verdict | merged [#5] |
| 1: Header scoping | signals match the posting body, not the company name | in review [#12] |
| 2: Filter | dedupe, hard gate, title pre-filter, search strings, batch table | merged [#10] |
| 3: Resume | truth-guarded plan, confirm gate, HTML output | in review [#13] |
| 3: PDF | WeasyPrint conversion | not started |
| 4: Track | tracker, reply classification, ghosting, learned rules | in review [#14] |
| Evals | promptfoo suite for model-based behaviour | not started |

## Phase 0: Foundation
**Does:** config schema (`config/filters.default.yaml`, `config/preferences.default.md`),
blank profile and resume templates, `.gitignore` for personal data, README.
**Onboarding** (`straightline/onboard.py`): `init` copies the templates into `user/` and never
overwrites `profile.md`. `check` lists what is still missing: empty required profile fields,
placeholder lines, filter problems, and tracker header mismatches.
**Tested by:** YAML validation, a personal-terms scan before each commit, and 7 onboarding tests.

## Phase 1: Score
**Does:** `straightline/score.py` computes a score from 0 to 100. Start at 60, add weights for
matched strengths, subtract weights for soft gaps, clamp to 0 to 100. Inclusive-language postings
use threshold 65 and halve soft penalties. Hard excludes reject with no score, but only on lines
that state a requirement. Trap flags report embedded instructions and AI restrictions.
Signals are matched on the posting body only, so a company name does not trigger a signal [#12].
**Does not:** call a model. The confirm gate is in `AGENTS.md`, the agent instructions.
**Tested by:** 16 unit tests and nine sample postings with expected outcomes.

## Phase 2: Filter
**Does:** `straightline/filter.py`, run before scoring, in this order: duplicate check against
`user/tracker.csv`; hard-exclude gate; red-title skip (whole-word match); green and amber titles go
to scoring. Also builds the saved-search boolean string, and a batch table that never prints posting
text.
**Does not:** fetch postings, touch the network, or call a model.
**Tested by:** 27 unit tests, including an injected instruction that must not change the decision.

## Phase 3: Resume
**Does:** `straightline/resume.py`. A plan selects and orders text from the profile. The validator
rejects any summary line, skill, bullet, certification, or education line that is not an exact
match of profile text. Matched terms must appear in the profile and in the posting body. Dates must
read `Mon YYYY - Mon YYYY`. Dashes are rejected. Output uses standard headings, escaped text, no
tables or images, and the template CSS. `generate` refuses unless `confirmed=True`, and the CLI
refuses without `--confirmed`.
**Does not:** reword profile text. This is deliberate (see D11). Does not yet produce PDF.
**Tested by:** 15 tests covering parsing, each validator rule, the confirm gate, escaping, and headings.

## Phase 3: PDF (not started)
**Will do:** convert the HTML to a text-based PDF with WeasyPrint, then check that the text is
selectable and the headings are present.
**Blocked by:** WeasyPrint is not installed in the current environment.

## Phase 4: Track
**Does:** `straightline/tracker.py`. `add_job` writes one row per processed job and rejects
duplicates. `classify_reply` is keyword matching, with rejections checked before interview wording.
`record_status` and `latest_status` keep a status log, where the latest entry wins. `find_ghosted`
lists applied jobs with no later status after N days. `add_rule` saves a dated rule to
`preferences.md`, once only.
**Does not:** send anything, or read a mailbox. Replies are classified from text the user pastes.
**Tested by:** 13 tests, including a check that rows written by the tracker are read by the Phase 2
duplicate check.

## Evals (not started)
**Will do:** a promptfoo suite for model-based behaviour: invented experience, injected instructions,
and generating without a yes. Runs on pull requests that touch the agent. Needs an API key stored
as a repository secret, and runs only on pull requests from the owner.
