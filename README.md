# Straightline

An AI job-search assistant that scores job descriptions against your own
profile, generates a truthful tailored resume only after you confirm, and tracks
your applications.

> Status: phases 0 to 4 are complete. Optional PDF output and model-based evaluations are not included.

## What it does

1. **Score.** Scores a job description from 0 to 100 using a weighted table you control, with a short verdict.
2. **Filter.** Rejects roles that hit hard excludes, removes duplicates, and builds saved-search strings from your target titles.
3. **Generate resume.** Writes a tailored resume as Markdown (`resume.md`) from your profile, only after you confirm. It never adds experience you did not list.
4. **Track.** Keeps a local tracker of applications, classifies replies, and learns from your corrections.

## Principles

- **Truthful.** Resumes use only facts in your profile. Gaps are reported, never filled in.
- **Confirm before generating.** Nothing is written for a role until you say yes.
- **Local data.** Your profile, tracker, and resumes stay on your machine and are excluded from git.
- **Untrusted job text.** Job descriptions are treated as data. Embedded instructions are flagged, never followed.
- **Configurable.** Titles, signals, weights, and style rules live in config files, not in code.

## Repository layout

```
config/       default filters and preferences (copied to user/ on setup)
templates/    blank profile template
docs/         phase plans and design notes
user/         YOUR data, created locally, never committed
```

## Quick start

Requires Python 3.10+ and PyYAML (`pip install -r requirements.txt`).

```
python3 -m straightline.onboard init     # create user/ from the templates
python3 -m straightline.onboard check    # list what is still missing
python3 -m straightline.score job.md --company "Acme" --role "AppSec Engineer"
python3 -m straightline.filter job.md    # decide before scoring; prints a table
python3 -m straightline.filter --search  # saved-search string for job boards
python3 -m straightline.resume --plan plan.json --job job.md --company "Acme" --confirmed
python3 -m straightline.tracker add ...  # record an application
```

Your data lives in `user/` and is never committed. Try the sample data in
`examples/sample/` first.

## Disclaimer

Straightline is a screening and writing aid. It does not provide legal, career,
or financial advice, and a score is not a prediction of hiring outcomes. You are
responsible for checking every resume before you send it. The software is
provided as-is under the MIT License.

## License

MIT. See [LICENSE](LICENSE).

## Security checks (CI)

The `SSDLC - Software Composition Analysis` workflow runs on pull requests,
pushes to `main`, and weekly:

- **Dependency review** on pull requests fails on high-severity or copyleft-license changes.
- **Trivy SCA** reports vulnerabilities to code scanning and fails the build on fixable HIGH or CRITICAL findings.
- **SBOM** (CycloneDX) is generated on every run and kept as a 90-day artifact.
- **Dependabot** opens weekly updates for GitHub Actions and Python dependencies.
- **CodeQL** scans the Python code and the workflow files for security and quality issues, and reports to code scanning.
- **Gitleaks** scans the full git history for committed secrets.
