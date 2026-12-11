# Decisions

Each entry gives the decision, why, what was rejected, and the trade-off. These are the
answers to "why did you do it this way?"

## D1. Score with deterministic arithmetic, not a model
- **Decision:** the score is base plus weights, computed in code from a config file.
- **Why:** the same posting always gets the same score, so results can be tested and
  compared over time. The user can see and change every weight. It costs no tokens.
- **Rejected:** asking a model for a score. Scores drift between runs, can't be unit
  tested, and make the cost hard to predict.
- **Trade-off:** keyword matching misses meaning. "Secure SDLC" written as "shift-left
  program" scores zero. Accepted, because a missed match only lowers a score, and the
  verdict shows which signals matched.

## D2. Weights and keywords live in config, not in code
- **Decision:** signals, weights, thresholds, hard excludes, and titles are in YAML.
- **Why:** the product works for any field. Only the config changes between users.
- **Rejected:** hard-coded AppSec rules, which would limit the tool to one profession.
- **Trade-off:** a bad config gives bad scores. Mitigated by the defaults being empty
  (they match nothing) and by the sample config being tested.

## D3. Hard excludes reject only on requirement lines
- **Decision:** a term rejects a posting only if it appears on a line with a requirement
  marker ("required", "must", "requires", "you will", "responsible").
- **Why:** "we once ran penetration testing" is a mention, not a requirement. Rejecting
  on any mention would cut good postings.
- **Rejected:** rejecting on any match, and asking a model to judge each one.
- **Trade-off:** a requirement written without a marker is missed. The first sample run
  showed this with "You will manage a team", which is why "you will" is now a marker.

## D4. A confirm gate before any resume is written
- **Decision:** the agent shows the verdict and stops. Nothing is generated without a yes.
- **Why:** resume generation is the most expensive step, and the user should decide
  which roles get one. It also keeps a human in the loop for every application.
- **Trade-off:** an extra step for the user on every role they want.

## D5. Local data only
- **Decision:** the profile, tracker, and resumes live in `user/`, which is git-ignored.
  The scorer and filter make no network calls.
- **Why:** personal data should not leave the machine by default, and it should not end
  up in a public repository by accident.
- **Trade-off:** no sync between devices. Accepted for the first version.

## D6. Regex trap scan, not a model classifier
- **Decision:** embedded instructions are found with a fixed list of patterns.
- **Why:** it costs nothing, it is predictable, and it can't be fooled by the text it
  scans, since no model reads it.
- **Trade-off:** it misses paraphrased attacks. Documented in `security.md`, along with
  the controls that cover the gap.

## D7. Pin every GitHub Action to a commit SHA
- **Decision:** `uses:` references are full commit SHAs, with the tag in a comment.
- **Why:** a tag can be moved to different code. A SHA can't. Dependabot keeps the pins
  current.
- **Trade-off:** more maintenance. Handled by Dependabot's github-actions updates.

## D8. Permissive license (MIT)
- **Decision:** MIT.
- **Why:** anyone can use it, including in a commercial product, with few conditions.
- **Rejected:** AGPL, which would make commercial use harder. Apache-2.0 was also an
  option, with an explicit patent grant. MIT was chosen for simplicity.
- **Trade-off:** no protection against someone closing a fork. Trademark is separate.

## D9. No crawling and no auto-apply
- **Decision:** the user pastes or uploads postings. The tool never fetches job boards
  or submits applications.
- **Why:** job boards restrict automated access, and auto-submitting applications
  removes the user's review.
- **Trade-off:** more manual work for the user.

## D10. Test with standard tooling
- **Decision:** `unittest` from the standard library. The only dependency is PyYAML.
- **Why:** nothing extra to install to run the tests, and the dependency list stays
  small for security review.
- **Trade-off:** no fixtures library, so tests are written by hand.

## D11. The model selects, it does not write
- **Decision:** a resume plan only selects and orders existing profile text. The validator
  rejects anything that is not an exact match.
- **Why:** a model that rewrites bullets can invent results. An exact-match rule makes
  invented experience impossible to pass the validator, not just unlikely.
- **Rejected:** letting the model reword bullets and checking the output afterwards. Checking
  rewording for truth needs a model too, so the check itself could be wrong.
- **Trade-off:** the resume reads less polished. The user can add better wording to the
  profile, and the plan then uses it.

## D12. Generation needs an explicit yes in code, not only in instructions
- **Decision:** `generate` raises unless `confirmed=True`. The CLI refuses without `--confirmed`.
- **Why:** an instruction in the agent spec can be skipped. A code-level gate cannot.
- **Trade-off:** the agent has to pass the flag correctly after a yes. A test covers the refusal.

## D13. Signals match the posting body, not the header
- **Decision:** the role and company lines are removed before signals are matched. Hard
  excludes still scan the full text.
- **Why:** a company name such as "Example Fintech" was triggering the finance signal.
- **Trade-off:** postings without the header convention score on their body only, so the
  paste step has to keep the role and company on the first two lines.

## D14. Replies are classified by keyword, and the user confirms
- **Decision:** deterministic keyword rules label each reply. The label is a first pass.
- **Why:** no mailbox access, no model, and a result that can be tested.
- **Trade-off:** unusual wording is labelled Unclassified or wrongly. The user confirms.

## D15. Markdown output instead of PDF
- **Decision:** the resume is written as Markdown (`resume.md`). The product does not depend on
  WeasyPrint or any PDF library.
- **Why:** Markdown is plain text that anyone can read, edit, diff, and convert with their own
  tools. There is no native dependency to install and nothing binary to review.
- **Rejected:** HTML with CSS (an extra template to maintain), and PDF with WeasyPrint (a
  native dependency that is hard to install and not needed for the product).
- **Trade-off:** no fixed page layout. Users who need a PDF can convert the Markdown themselves.