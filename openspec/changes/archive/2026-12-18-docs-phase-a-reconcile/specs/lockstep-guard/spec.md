## MODIFIED Requirements

### Requirement: A repository made with the defaults works for anyone

A repository made with `copier copy --defaults` SHALL have a `lefthook.yml` with no `remotes:` block, whose pre-commit jobs refuse a staged `.env` file and run `gitleaks` on the staged changes; an `AGENTS.md`, `pyproject.toml` and `lefthook.yml` that name no home-folder path (`~/`), SSH alias, person or e-mail address of the template's owner, other than the public URL Lockstep installs from; no `authors` line when `author` is empty; no local git `user.name` or `user.email` unless `git_user_name` and `git_user_email` were answered; and `.copier-answers.yml` with `code2_workspace: false`. Its `make check` SHALL exit 0.

Source: Brian, 2026-11-20: "the whole thing should be configurable and shareable/protable. we shoudl start with the minimal core than add on other things as needed after the first minimal core milestone". Retired Company Planning copier answers removed 2026-12-18 (Brian: "proceed" after Muse Ember docs audit).

#### Scenario: Default copy has no machine-bound parts

- **GIVEN** the template rendered with `--defaults`, a project name and a description
- **WHEN** its files are read
- **THEN** `lefthook.yml` has no `remotes:` and has the jobs `no-env-file` and `secrets-staged`, `AGENTS.md`, `pyproject.toml` and `lefthook.yml` contain no `~/`, `github-personal`, `Brian` (outside the Lockstep URL) or e-mail address, the local git config has no `user.name`, the answers file has `code2_workspace: false`, and `make check` exits 0
