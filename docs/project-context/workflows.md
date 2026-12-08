# Workflows

## Branch Strategy

- Default branch: `main` (per `origin/HEAD`). It is the only long-lived branch; there is no `develop` or `release/*`.
- No documented strategy (no `CONTRIBUTING.md`); this is inferred from branches and history.
- Work happens on short-lived `feature/<kebab-description>` branches, e.g. `feature/support-desk-agent`, `feature/sample-impl`, `feature/trace-and-eval`, `feature/multi-agent-pipeline-approach`. No other prefixes (`fix/`, `hotfix/`) or ticket keys are observed. Branches are pushed to `origin`; merged ones may linger locally.
- Merges into `main` go through GitHub pull requests: the `origin/main` first-parent history is the initial commit plus PR merge commits, with no direct commits.

## Pull / Merge Request Process

- Host: GitHub (merge commits titled `Merge pull request #N from syrilster/feature/...`, merge-commit style rather than squash).
- No PR template, no `CODEOWNERS`, and no documented review or approval rules in the repo.
- No CI, so there are no automated required checks.
- No ticket linking is evidenced.
- <!-- TODO: confirm whether GitHub branch protection or required reviews are configured (not visible from the repo). -->

## Versioning

- No version scheme in use: no git tags, no `pyproject.toml`, no `VERSION` file. Dependencies are declared only in `requirements.txt`.
- No versioning automation (semantic-release, bumpversion, etc.).

## Release Workflow

No release process detected: no release tooling, publish jobs or tags. This is an application run locally per `README.md`.

## CI/CD Pipeline

No CI/CD configuration detected (no `.github/`, `.gitlab-ci.yml` or other pipeline files). There is also no pre-commit or hook config (`.pre-commit-config.yaml`, `.husky/`, `lefthook.yml`), and no active scripts in `.git/hooks`. The only quality check is the eval runner (`PYTHONPATH=src python -m evals.run_eval`, exit code 1 on failure, per `README.md` "Tracing and evals"). It is run manually and needs Postgres and live OpenAI calls.

## Commit Message Format

- No enforced convention: no commitlint, commit template or hooks.
- Observed: short, lowercase, free-form imperative or descriptive phrases, not Conventional Commits. Example: `add trace for one shot run`, `refactor system prompt`.
- Early history is looser (`Initial commit`, `revert deletion`). PR merges use GitHub's default merge-commit message.
