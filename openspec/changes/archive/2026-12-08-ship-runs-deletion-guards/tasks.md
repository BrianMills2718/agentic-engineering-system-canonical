## 1. Guards in lockstep

- [x] 1.1 Move the contract lock and criteria coverage scripts and their tests into lockstep; import `requirement_slug`
- [x] 1.2 Exit 2 on a `--base` that does not resolve
- [x] 1.3 `lockstep contract-lock` and `lockstep criteria-coverage` subcommands

## 2. Ship gate

- [x] 2.1 `deletion_guards.refusal` runs both guards against the merge base; refuse on 1, 2, or no merge base
- [x] 2.2 Call it from `ship` before the check; tests for refuse, approved change, silent repository, no merge base

## 3. Records

- [x] 3.1 `lockstep.yaml` layout rows; archive the change
