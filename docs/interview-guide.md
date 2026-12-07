# Interview guide: Straightline

Talking points for explaining the project. Each answer is short. Expand on the ones the
interviewer asks about.

## 30-second pitch
Straightline scores job postings against a user's own profile, filters out roles that
don't fit, and writes a tailored resume only after the user confirms. The score and
filter are deterministic code, so results are testable. The model is only used where
language is needed, and it is never allowed to invent experience.

## Why deterministic scoring instead of asking a model?
Consistency, cost, and testability. The same posting gets the same score every time, and
the user can change any weight in a file. A model would drift between runs and would be
hard to test. The model is reserved for writing, where language matters.

## Why a config file for the weights?
One codebase, many professions. The defaults are empty, so nothing is scored until the user
sets their own signals. The sample config is tested, so changes that break scoring show up in CI.

## How do hard excludes avoid rejecting good jobs?
A keyword only rejects when it sits on a line that states a requirement. A mention
like "we once ran a pentest" doesn't reject. The first sample run found requirements
written as "You will manage a team" that were missed, so that marker was added.

## How do you stop the model from making up experience?
Three layers. The rules say the model may use only facts in the profile. A required skill
the user lacks is reported as a gap, not filled in. And Phase 3 will have a
model-based evaluation suite that checks the output against the profile on every PR.

## How do you protect personal data?
The profile and tracker stay in a git-ignored folder. The scorer and filter never read the
profile and make no network calls. The output never prints posting text or profile
details. The one place personal data leaves the machine is the resume step, and it's
being designed to send only the needed sections.

## How do you protect against prompt injection?
Two things. First, the scoring and filtering have no model in them, so a posting can't
change the logic. Second, the text is scanned for injected instructions and the user sees
a warning. A test confirms that an injected instruction doesn't change the decision.
The honest limit: a regex misses paraphrased attacks. That's why the model step gets
its own controls, and why the user confirms before anything is generated.

## What about the supply chain?
Every GitHub Action is pinned to a commit SHA, not a tag. Dependabot keeps the pins
current. CodeQL scans the Python and the workflows, Gitleaks scans the git history for
secrets, and the SCA job generates an SBOM and fails on fixable high-severity
vulnerabilities. Branch protection means every change goes through a pull request with CI.

## How do you test a model-based feature?
Two ways. Deterministic checks for anything that can be checked as code, such as the
PDF's text and headings. Property-based checks for model output: did it invent a skill,
did it follow an injected instruction, did it generate without a yes. The checks look
for properties, not exact text, since model output varies.

## What would you do differently or next?
- Pin the model version and log evaluation scores, so changes are visible.
- Scope signals to the body of the posting, so a company name can't trigger a domain match.
- Add the promptfoo suite and garak, a model vulnerability scanner.
- Build the onboarding step, which is still open.

## Limits to state honestly
- The model-based parts are not yet built or evaluated.
- Keyword matching misses meaning.
- The regex injection scan is a warning, not a guarantee.
- There is no sync between devices.
