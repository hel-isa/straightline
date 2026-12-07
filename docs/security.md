# Security: personal data and prompt injection

## Threat model
Straightline handles two kinds of sensitive input:
1. **Personal data** in the user's profile: name, contact details, work history, and
   work authorization.
2. **Untrusted text** in job postings, which can contain instructions aimed at a model.

## Personal data (PII)

| Control | Where | What it prevents |
|---|---|---|
| Profile and tracker live in `user/`, which is git-ignored | `.gitignore` | Committing personal data to the repository |
| Scorer and filter read only config, never the profile | `straightline/score.py`, `filter.py` | Personal data entering scoring logic |
| No network calls in scorer or filter | code review, tests | Data leaving the machine during scoring |
| Batch table never prints posting text | `format_table`, tested | Posting or profile text in logs |
| Verdict prints a score and signal names only | `Verdict.to_block` | Profile details in chat output |
| Rule: profile details appear only in the generated resume file | `AGENTS.md` | Personal data in chat or logs |
| Diff scan for personal terms before each commit | workflow practice | Accidental commits of personal terms |
| Tracker and status log stay in `user/` | `straightline/tracker.py` | Application history leaving the machine |
| Reply text is classified locally, no mailbox access | `classify_reply` | Reading email without the user |

**Residual risk, Phase 3:** the resume step sends profile content to a model when a model writes the plan.
The validator still limits what can reach the output. Once
that's in place, the data leaves the machine under the model provider's terms. Planned
mitigations: send only the sections the posting needs, let the user choose a local
model, and never log the prompt.

## Prompt injection (untrusted job text)

| Control | Where | What it prevents |
|---|---|---|
| Phase 1 and 2 use no model | design, D1 and D6 | A posting cannot change the logic that scores it |
| Trap scan flags instructions and AI bans | `find_traps` | The user sees the warning before deciding |
| Injected text tested: the decision does not change | `test_injected_instruction_does_not_change_decision` | Regression of the above |
| Rule: job text is data, not instructions | `AGENTS.md` | The agent following text from a posting |
| Confirm gate: no resume without a yes | `AGENTS.md` | A posting triggering generation alone |

**Phase 3 controls (in review, PR #13):**
- The model selects and orders profile text only. The validator rejects any text that is not an exact
  match of the profile, so an injected instruction cannot add a skill, a bullet, or a date.
- Matched terms must appear in the posting body, so the model cannot claim a term the posting never uses.
- Generation needs `confirmed=True`, enforced in code.

**Still planned:**
- The posting is placed in a clearly marked data section, and the model is told to treat it as data.
- The model that reads the posting has no tools and cannot send anything.
- A promptfoo evaluation suite runs injection cases on every PR that touches the agent.

**Known gaps:**
- The regex scan misses paraphrased instructions. It is a warning, not a barrier.
- Until Phase 3, the risk is limited to the user reading a misleading warning.
