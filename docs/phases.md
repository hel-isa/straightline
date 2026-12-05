# Phases

- **Phase 0, Foundation (in progress):** repo layout, default config (filters and preferences), profile and resume templates, ignore rules.
- **Phase 1, Score:** read a job description (paste or file), trap scan, weighted score, verdict block, confirm gate, token estimate.
- **Phase 2, Filter:** hard-exclude gate, dedupe, 10-second pre-filter, batch verdict table, saved-search string builder.
- **Phase 3, Generate resume:** truthful tailoring, ATS checks, template-based PDF, CSS written once.
- **Phase 4, Track:** local tracker, reply classification, learned rules saved to preferences.

Scoring order: the filter runs before the score, so a hard exclude never gets a score.
