# Retire unused Lockstep subsystems and legacy residue (Slice 1 / 6A)

Plan size: small

## Why

Production Python code in `agentic-engineering-system-canonical` sits at `14,893 / 15,000` counted lines (`107` lines of headroom). An empirical caller audit across all 108 repositories in `~/code2` confirmed zero external callers for four unused subsystems (`lockstep replay`/`record`/`reads`, `lockstep check helper-reuse`, `planning.skills` / `plugin_settings`, and `python -m lockstep.wiki`) as well as the legacy `.aes/` `documents:`/`files:`/`rubrics:` side-file validator (modern repositories use `document_homes:` and `file_index: true`).

Retiring these unused subsystems (all preserved in git history and tag `v0.1.0`) reclaims over `2,000` production Python lines before adding Lean AES v2 features, while also retiring the remaining legacy residue (`docs/rules/legacy-dispositions.yaml`, `docs/architecture/aes.c4`, `docs/architecture/pane/{aes_parts,aes_loop}.txt`).

## Prior art

No new capability is added here. This change retires superseded, zero-caller code and legacy artifacts per Brian's anti-sprawl rule (`Policy anti-sprawl-repo-budgets`) and explicit approval on 2026-12-06 (`"i apprve all yoru recomemdnaitons"` on recommendation `6A`).

## Affected requirements

Modified:

- `lockstep-checks/each-check-can-be-set-to-block-warn-or-off-in-lockstep-yaml`
- `lockstep-checks/status-lists-each-part-with-its-mode-and-last-gate-result`

Removed:

- `lockstep-checks/helper-reuse-flags-a-rewrite-of-an-existing-function`
- `lockstep-checks/helper-reuse-off-unless-switched-on-and-needs-llm-client`
- `lockstep-checks/python-m-lockstep-wiki-prints-the-layout-wiki`
- `lockstep-checks/the-project-check-reports-company-planning-plugin-drift`
- `lockstep-guard/a-session-s-writes-are-listed-with-what-was-read-first`
- `lockstep-guard/claude-and-codex-session-files-are-both-read`
- `lockstep-guard/a-session-replay-shows-each-hand-over-and-read-mark`
- `lockstep-guard/the-replay-has-a-plan-code-and-wiki-view`
- `lockstep-guard/the-replay-marks-writes-to-the-plan`
- `lockstep-guard/the-replay-shows-each-write-s-plan-standing-requirement-progress-and-the-wiki-read`
- `lockstep-guard/a-command-s-file-changes-are-recorded-for-replay`
- `lockstep-guard/init-writes-the-company-planning-plugin-keys-when-planning-skills-is-on`

## What changes

1. Remove `src/lockstep/replay.py`, `src/lockstep/replay.html`, `src/lockstep/read_before_write.py`, `src/lockstep/record.py`, `src/lockstep/checks/helper_reuse.py`, `src/lockstep/checks/prompts/helper_reuse/`, `src/lockstep/checks/plugin_settings.py`, and `src/lockstep/wiki.py` (plus `print_wiki` in `layout_wiki.py`), along with their CLI wiring, `lockstep.yaml` layout rows, `pyproject.toml` package-data/mutmut entries, `Makefile` target, and dedicated tests.
2. Remove the retired legacy `.aes/` `documents:`/`files:`/`rubrics:` validation paths from `src/lockstep/side_file.py` and `src/lockstep/unplanned_files.py`, keeping `unplanned_reason`, `governing_folder`, `allowed_listing`, `guard`, `fixed`, `seams`, and `planning.project_graph` intact.
3. Remove `docs/rules/legacy-dispositions.yaml`, `docs/architecture/aes.c4`, and `docs/architecture/pane/{aes_parts,aes_loop}.txt`, updating all inbound references to point to git history / `lockstep.c4`.
