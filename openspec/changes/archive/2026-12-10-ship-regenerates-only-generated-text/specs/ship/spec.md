## MODIFIED Requirements

### Requirement: Ship regenerates stale generated pages before the check

Before the check, when `lockstep.yaml` exists on the default branch at `origin` and `ship.regenerate` is not `off` (`on` is the default), `ship` SHALL run the regenerate command (`uv run lockstep check project`, fixed in AES code with no environment override) on the clean tree. When it exits 0 and changed only generated text, `ship` SHALL commit exactly those files in one commit before the privacy read, the gates and the check see the head, and SHALL print the paths and the commit's short ID. Generated text is a whole file under `generated/`, `docs/status.md` or `docs/links.json`, or a marked generated block inside another file: a `Requirement text (generated):` docstring block, a `<!-- lockstep status -->` (or older `code2check status`) block, a `<!-- lockstep facts: ID -->` block, or the `<!-- lockstep:specs:start -->` block. A file whose text outside those blocks differs after the run, ignoring blank lines, and any other new or deleted file SHALL be refused naming the files. A regenerate command that exits non-zero SHALL be refused with the tail of its output. After either refusal `ship` SHALL put back every tracked file the run changed and remove every untracked file it added, commit nothing and push nothing. The setting SHALL be read from the default branch, never the branch being shipped; a value other than `on` or `off` SHALL refuse the merge naming `ship.regenerate`. The check SHALL still run unchanged, so a failure that regeneration does not fix still stops the merge.

Source: issue #1258 (from #1255 recommendation a, 2026-12-09); the default `on` is inferred by agent. Brian, 2026-12-10, confirmed the scenarios for #1255(a) ("those look fine to me"): restore the tree on error, refuse changes outside generated blocks, no environment-variable skip, and log the paths and the commit ID.

#### Scenario: A stale generated page is regenerated and committed

- **GIVEN** a branch whose generated page is stale and `lockstep.yaml` on the default branch
- **WHEN** `ship` runs
- **THEN** the regenerated page is committed on the branch before the check, the printed line names the page and the commit's short ID, and the merge proceeds

#### Scenario: The setting off leaves stale pages to the check

- **GIVEN** `ship.regenerate: off` on the default branch
- **WHEN** `ship` runs
- **THEN** the regenerate command does not run

#### Scenario: A failing regenerate command refuses

- **GIVEN** a regenerate command that exits non-zero
- **WHEN** `ship` runs
- **THEN** ship refuses with the command's output tail and nothing is pushed

#### Scenario: A non-generated failure still stops the merge

- **GIVEN** a regenerate command that changes nothing and a check that fails
- **WHEN** `ship` runs
- **THEN** the check fails and nothing is pushed

#### Scenario: A malformed setting refuses

- **GIVEN** `ship.regenerate: maybe` on the default branch
- **WHEN** `ship` runs
- **THEN** ship refuses naming `ship.regenerate`

#### Scenario: A regenerate command that fails partway leaves the tree as it was

- **GIVEN** a regenerate command that rewrites a tracked file, adds a new file, then exits non-zero
- **WHEN** `ship` runs
- **THEN** ship refuses, the tracked file holds its committed text, the new file is gone, no commit was added and nothing is pushed

#### Scenario: A write outside generated text refuses and is put back

- **GIVEN** a regenerate command that also changes a file that is not generated
- **WHEN** `ship` runs
- **THEN** ship refuses naming that file, the tree is as it was, no commit was added and nothing is pushed

#### Scenario: A hand-written line changed next to a generated block refuses

- **GIVEN** a regenerate command that rewrites a `Requirement text (generated):` block and also a hand-written line in the same file
- **WHEN** `ship` runs
- **THEN** ship refuses naming that file and the file holds its committed text

#### Scenario: Changes only inside marked blocks are committed

- **GIVEN** a regenerate command that rewrites only a docstring block, a plan status block, a facts block and the specs index block in hand-written files
- **WHEN** `ship` runs
- **THEN** those files are committed in the regeneration commit and the merge proceeds

#### Scenario: The real generator's output counts as generated text

- **GIVEN** a repository whose requirement docstring block is stale and the real `lockstep check project` as the command
- **WHEN** `ship` runs
- **THEN** the rewritten file is committed and the merge proceeds

#### Scenario: An environment variable cannot replace the regenerate command

- **GIVEN** `SHIP_REGENERATE` set to a command in the environment
- **WHEN** `ship` runs
- **THEN** that command does not run and the fixed regenerate command does

### Requirement: Regenerate a status-page conflict and rerun hidden tests after ship's own rebase

When the rebase in "Rebase a branch that is behind the default branch before checking it" stops and every conflicted
path is `docs/status.md`, `ship` SHALL take the default branch's copy, continue the rebase (a commit left empty is
dropped), run the regenerate command (`uv run lockstep check project`, fixed in AES code) and commit the page
when it changed, under the same generated-text rule as "Ship regenerates stale generated pages before the check";
when any other path conflicts it SHALL abort as that requirement says. When `ship` itself rebased
the branch and the newest hidden-test record passed at the head before that rebase, `ship` SHALL run the hidden tests
again (`SHIP_ACCEPT_RERUN`, default `uv run lockstep accept check <change> --run-dir <run folder>`) and judge the
rewritten record; a record out of date for any other reason SHALL still be refused.

Source: Brian, 2026-11-20: "the whole thing should be configurable and shareable/protable"; inferred by agent from the
2026-11-21 milestone run, where two plans merged one after the other each stopped on a `docs/status.md` conflict and
then on a hidden-test record made stale by the rebase. Brian, 2026-12-10: no environment-variable override of the regenerate command.

#### Scenario: A conflict only in the status page is regenerated

- **GIVEN** a branch and its default branch that each rewrote `docs/status.md`, and nothing else in common
- **WHEN** ship runs
- **THEN** it rebases, the page holds the regenerate command's output, the branch keeps its other changes, and it merges

#### Scenario: Hidden tests run again after ship's own rebase

- **GIVEN** a passing hidden-test record at the branch head and a default branch that moved on
- **WHEN** ship rebases the branch
- **THEN** it runs the hidden tests again on the rebased commit and merges only when the new record passes
