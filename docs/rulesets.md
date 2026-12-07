# Branch protection for main

`.github/rulesets/protect-main.json` is the ruleset for `main`. It applies to the
default branch only. Feature branches are not affected.

## What it enforces
- **No direct pushes to main.** Every change goes through a pull request.
- **One approving review** before merge. A new push dismisses stale approvals.
- **Review threads resolved** before merge.
- **No deleting main and no force-pushes.**
- **Owner bypass.** The repository admin role can merge its own PRs. This lets the
  owner merge while Copilot and other reviewers comment.

## How to apply
Option 1, GitHub UI: Settings, then Rules, then Rulesets, then New branch ruleset,
and enter the values from the JSON file.

Option 2, API (repository admin token):
```
gh api repos/hel-isa/straightline/rulesets --input .github/rulesets/protect-main.json
```

## To add later
Required status checks. Add these once the SSDLC workflow has run at least once,
since GitHub only lists checks it has seen. Use the exact check names it shows:
`dependency-review` and the Trivy SCA job.
