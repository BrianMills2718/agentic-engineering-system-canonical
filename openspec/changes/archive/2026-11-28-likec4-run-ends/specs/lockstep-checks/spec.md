## ADDED Requirements

### Requirement: Arch: A LikeC4 run ends without its caller

`lockstep check arch` SHALL send LikeC4's output to a file, not a pipe, and SHALL limit each LikeC4 run to 600
seconds. A run past the limit SHALL be reported as a tool failure, not as an invalid diagram. Where GNU `timeout`
is installed, the limit SHALL stop LikeC4 and the processes it started even after Lockstep has been killed.

Source: inferred by agent from BrianMills2718/personal-file-infra#383: a `likec4 export` whose test run had been
stopped was still using a CPU core more than four hours later. The 600 second figure is inferred by agent: an export
took 5 seconds on 2026-11-28, and the same machine had run test suites about 70 times slower than usual that night.

#### Scenario: Arch: A LikeC4 run past the limit is a tool failure

- **GIVEN** an npx whose LikeC4 process does not finish
- **WHEN** the model is exported and the limit passes
- **THEN** a tool failure is raised, not an invalid diagram, and the process npx started is gone

#### Scenario: Arch: A killed Lockstep leaves no LikeC4 past the limit

- **GIVEN** GNU `timeout`, and an npx whose LikeC4 process does not finish
- **WHEN** the process running the check is killed and the limit passes
- **THEN** the process npx started is gone

#### Scenario: Arch: LikeC4 output does not depend on a living reader

- **GIVEN** an npx whose LikeC4 writes output after the process running the check has been killed
- **WHEN** it writes
- **THEN** the write succeeds and it runs to its end
