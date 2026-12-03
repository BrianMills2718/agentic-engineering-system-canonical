# learning-loop Specification

## Purpose

Legacy feedback loop, concern repair verifier, external idea intake, operator notices, instruction audit, and characterization.

## Requirements

### Requirement: An open concern's title follows the repository's current status

`scripts/concern_issue.py open` SHALL give an existing issue for the key the title it was called with
whenever the two differ (`gh issue edit --title`), whether it comments on the open issue, finds the
occurrence already recorded, or reopens a closed issue, and SHALL create no second issue for the key.
Because the compliance list passes `Planning package <status>` on every run, a repository's
`planning-compliance` issue SHALL carry its current status in its title, and a repository SHALL have
one such issue, not one per status. A failed edit SHALL fail the call.

Source: code2-workspace #93 (Brian's issue, 2026-11-05: "Concerns should be keyed by repository and
retitled to the current status"); the choice to retitle inside the shared adapter, so every caller gets it, is the
agent's. Copied from code2-workspace `openspec/specs/compliance-list/spec.md` for AES's copy of the script (Brian,
2026-11-23: "i approve", to Q52).

#### Scenario: An open concern's title follows the repository's current status

- **GIVEN** an open `planning-compliance` issue titled "Planning package error" and a repository the list now reads as out of date
- **WHEN** the concern is opened with the title "Planning package out of date"
- **THEN** the same issue is retitled and commented on, and no second issue is created

#### Scenario: A current title is left alone

- **GIVEN** an open issue already titled "Planning package out of date"
- **WHEN** the concern is opened with that title
- **THEN** the issue is commented on and not edited

#### Scenario: A reopened concern takes the current title

- **GIVEN** a closed issue titled "Planning package error"
- **WHEN** the concern is opened with the title "Planning package not compliant"
- **THEN** the issue is reopened and retitled

#### Scenario: An issue that already records the occurrence is still retitled

- **GIVEN** an open issue with the old title that already holds this occurrence
- **WHEN** the concern is opened with the same occurrence and a new title
- **THEN** the issue is retitled and not commented on again

#### Scenario: A failed retitle fails the call

- **GIVEN** an open issue with an old title and a `gh issue edit` that fails
- **WHEN** the concern is opened with a new title
- **THEN** the call raises

### Requirement: Closure needs all five gates, judged by the verifier

The verifier SHALL pass a repair only when all five gates pass: the committed report validates and matches the executor binding; every declared prevention path changed in the diff; the recurrence proof fails on the observed revision (with only its declared harness files copied in) and passes on the fix; the concern's own source signal is green; and an independent reviewer judges the diff a root-cause fix. It SHALL NOT run the reviewer when a mechanical gate failed.

Source: inferred by agent (copied unchanged from Project Meta's concern repair verifier in commit 73c0f43a2, 2026-11-16, retirement plan slice 3; spec Purpose)

#### Scenario: five-gates-pass-root-cause-fix

- **WHEN** a repair has a valid report, changed prevention paths, a proof that fails before and passes after, a green source signal and a reviewer verdict of root cause fixed
- **THEN** the verification record passes and names the other client as reviewer

#### Scenario: patch-is-rejected

- **WHEN** the proof passes on the observed revision, fails on the fix, the prevention path is unchanged, the source signal is unresolved, or the reviewer judges a patch only
- **THEN** the verification record fails, naming the failed gate

### Requirement: A recurrence proof that cannot fail does not count

The recurrence proof SHALL fail closed: when its harness files are missing, when the control is the fix itself, or when it cannot be executed, the gate fails.

Source: inferred by agent (copied unchanged from Project Meta's concern repair verifier in commit 73c0f43a2, 2026-11-16, retirement plan slice 3; spec Purpose)

#### Scenario: proof-fails-closed

- **WHEN** the declared harness path does not exist in the fix revision, or the proof also passes on the observed revision
- **THEN** the recurrence gate fails with the reason in its detail

### Requirement: The watch list is configuration and an invalid one is refused

The command SHALL read the subreddits to watch from `scripts/learning_loop/external_sources.yaml`. Each entry SHALL have a unique name, a non-empty reason, a listing (`top` or `new`), a window (`day`, `week`, `month` or `year`), a post limit from 1 to 100 and a minimum score of 0 or more. An invalid file SHALL make the command exit non-zero before any fetch.

Source: Brian, 2026-11-16: "i assume this should be configurable within aes" (https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/02bb545f4c56638428e12bdecc59f532ab99b478/openspec/changes/archive/2026-11-16-external-idea-intake/proposal.md)

#### Scenario: invalid-config-refused

- **WHEN** the configuration has an entry with an unknown listing, a missing reason or a duplicate name
- **THEN** the command exits non-zero, names the entry, and makes no fetch

### Requirement: The digest ranks new posts by score and age only

For each configured subreddit the command SHALL fetch one listing, drop posts already seen in an earlier run, drop posts below the minimum score or older than the window, and write a digest ranked by score and then age. It SHALL NOT judge relevance.

Source: inferred by agent (archived change 2026-11-16-external-idea-intake, proposal.md: relevance is prose meaning and needs a separate model stage; no words of Brian's recorded for this rule)

#### Scenario: digest-filters-and-ranks

- **WHEN** a listing holds a seen post, a low-score post, an old post and two eligible posts
- **THEN** the digest lists only the two eligible posts, higher score first, and a second run with the same listing lists none

### Requirement: Every run is traced and a repeated failure is reported as down

Each run SHALL append one record per step to the day's run log (config, each listing call with count or error, filter counts, digest path). A listing call that fails twice with the same error SHALL be reported as down, the other subreddits SHALL still be fetched, and the run SHALL exit non-zero.

Source: inferred by agent (archived change 2026-11-16-external-idea-intake, proposal.md, 2026-11-16; follows the workspace full-trace and fails-twice-is-down rules)

#### Scenario: repeated-failure-is-down

- **WHEN** one subreddit's fetch raises the same error twice
- **THEN** the log records it as down, the other subreddits appear in the digest, and the exit status is non-zero

### Requirement: Output stays outside the repository and the register is never written

Fetched posts, the digest, the seen list and the run log SHALL be written under an output folder outside the repository. The command SHALL NOT write to any learnings register.

Source: inferred by agent (archived change 2026-11-16-external-idea-intake, proposal.md, "Output and privacy", 2026-11-16)

#### Scenario: output-outside-repo

- **WHEN** the command runs with an output folder
- **THEN** every file it wrote is under that folder

### Requirement: A project profile makes the digest rank by usefulness to Brian's projects

When a project profile is given, the command SHALL ask a light model, once per subreddit, which of that subreddit's new posts could help which profiled project, and SHALL write a digest of only the posts judged useful, grouped by project with the model's one-line reason. The score-only digest SHALL still be written. A post named by the model that was not in the listing SHALL be ignored. A model failure SHALL be logged for that subreddit, the run SHALL exit non-zero, and that subreddit's posts SHALL NOT be marked seen.

Source: Brian, 2026-11-16: "i should be thinking about usefulness to my proejcts not just score" (https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/02bb545f4c56638428e12bdecc59f532ab99b478/openspec/changes/archive/2026-11-16-external-idea-relevance/proposal.md)

#### Scenario: useful-digest-groups-by-project

- **WHEN** the model marks one of three new posts useful to project "aes" and names a post id that was never fetched
- **THEN** the useful digest lists that one post under "aes" with its reason, the unknown id is ignored, and the score-only digest lists all three

#### Scenario: judge-failure-keeps-posts-unseen

- **WHEN** the model call raises for one subreddit
- **THEN** the log records the failure, the exit status is non-zero, and a later run offers those posts again

### Requirement: Posts already assessed into raw sources are never offered again

The command SHALL treat every Reddit post whose capture folder exists in `raw/sources/` (named `<date>-reddit-<id>-<slug>`) as already seen.

Source: Brian, 2026-11-16: "on 10a yes i approve" (Decision 10A, which includes marking already-assessed posts as seen; https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/02bb545f4c56638428e12bdecc59f532ab99b478/openspec/changes/archive/2026-11-16-external-idea-quality/proposal.md)

#### Scenario: already-assessed-dropped

- **WHEN** a listing holds a post whose id matches a `raw/sources` capture folder
- **THEN** it appears in neither digest

### Requirement: The usefulness judge reads more only when it asks to, and only what it asks for

For each post the judge SHALL return useful, not useful or need more (comments, linked pages or both). For need-more posts the command SHALL read exactly the requested material and the judge SHALL return a final verdict from it. The model SHALL be run with no tools and every post, comment and page text SHALL be marked to it as untrusted. Posts the judge gave no verdict for SHALL stay unseen so a later run offers them again (with no retry cap: a post the model keeps skipping is re-judged each run). The reader SHALL refuse non-http(s) links and hosts that resolve to non-public addresses, and SHALL re-check each redirect. The useful digest SHALL list each post once with its projects. Each useful post SHALL record what it was judged from.

Source: Brian, 2026-11-16: "the agent should be able to react dynamically i would think on how much to explore" (https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/02bb545f4c56638428e12bdecc59f532ab99b478/openspec/changes/archive/2026-11-16-external-idea-depth/proposal.md)

#### Scenario: depth-judge-reads-more-when-asked

- **WHEN** the model asks for the comments of one post and marks another useful from its title
- **THEN** only that post's comments are read, the final verdict for it uses them, and the other post is recorded as judged from its title

### Requirement: A daily timer runs the digest with the project profile

A systemd user timer SHALL run `external_ideas.py` with the project profile once a day, from the refreshed clone of AES `main`, writing its output under `~/projects/data/external-ideas/`. A failed run SHALL fail the unit.

Source: Brian, 2026-11-16: "i would think it should run every day" (https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/02bb545f4c56638428e12bdecc59f532ab99b478/openspec/changes/archive/2026-11-16-external-idea-timer/proposal.md)

#### Scenario: daily-timer-runs-intake

- **WHEN** the unit files are read
- **THEN** the timer fires daily, and the service runs `external_ideas.py` with `--profile` from the clone of `main` and sets the output folder outside the repository

### Requirement: The profile may list interests and the judge treats them like projects

The private profile MAY carry an `interests` list whose entries each need a name and a one-line goal. The judge SHALL list interests after
projects, SHALL accept an interest name as a useful post's target, and the useful digest SHALL print projects and interests on separate lines.
A profile without `interests` SHALL behave as before. An interest entry without a name or goal SHALL make the command refuse the profile.

Source: Brian, 2026-11-17: "i approve both recs" (build the interests side of the digest).

#### Scenario: interests-listed-and-named

- **WHEN** the profile lists one project and one interest and the model calls a post useful to the interest
- **THEN** the prompt contains an Interests section with that interest's goal, and the useful digest shows `Interests: <name>` for the post

#### Scenario: bad-interest-refused

- **WHEN** an interest entry has no goal
- **THEN** the profile is refused with a configuration error naming the entry

### Requirement: The loop runs without Project Meta

The feedback loop scripts that file concerns or send notices (`problems.py`, `label_items.py`, `fix_owner.py`, `policies.py`, `alert.py`, `notify.py`; `collect_feedback.py` for notices only) SHALL call only the concern adapter `scripts/concern_issue.py` and the push sender `scripts/learning_loop/notify.py` from this repository. They SHALL NOT call any script under a Project Meta checkout.

Source: inferred by agent (retirement plan slice 2, docs/planning/project-meta-retirement-plan.md; commit 0fb6cfe12, 2026-11-16; spec Purpose)

#### Scenario: no-project-meta-path

- **WHEN** the loop scripts are read
- **THEN** none of them builds a path to `project-meta/scripts`

### Requirement: A message counts as sent only on Telegram acceptance

`notify.py` SHALL send one Telegram `sendMessage` (plain text) and report it delivered only when Telegram answers HTTP 200 with `ok` true and a `message_id`. It SHALL NOT call `getUpdates` or `deleteWebhook`, because the bot's webhook belongs to another service. With the token or chat id missing, or on any network error or other answer, it SHALL report not delivered, exit non-zero and never raise. It SHALL NOT print the token or chat id.

Source: inferred by agent (Decision 17 A chose Telegram through the existing bot; the acceptance rule is the agent's; docs/planning/project-meta-retirement-plan.md row 2; commit 0fb6cfe12, 2026-11-16)

#### Scenario: attention-push-arrives

- **WHEN** Telegram answers 200 with `ok` true and a `message_id`
- **THEN** the result is delivered with the message id as evidence, only `sendMessage` was called, and the token and chat id do not appear in it

#### Scenario: failed-push-is-not-delivered

- **WHEN** the token or chat id is missing, the network fails, or Telegram answers without `ok` or a `message_id`
- **THEN** the result is not delivered and says why

### Requirement: Loop failures are concerns

When a loop script fails (weekly problems, nightly collector, fix owner) or the policy check finds unregistered rules, it SHALL open or update a keyed concern through `scripts/concern_issue.py` and SHALL NOT call a Project Meta script.

Source: inferred by agent (retirement plan row 2: failed runs become a keyed concern through scripts/learning_loop/alert.py, Decision 4 A; commit 0fb6cfe12, 2026-11-16)

#### Scenario: loop-failures-are-concerns

- **WHEN** `file_alert` is called with a key, source, title and body
- **THEN** it runs the AES concern adapter with `open` for the loop's rule repository, that key and source, and returns the adapter's exit code

### Requirement: A caller can turn off the link preview

`notify.py` `push()` SHALL accept `no_preview`; when it is true the `sendMessage` body SHALL carry
`disable_web_page_preview: true`, and when it is false (the default) the body SHALL be unchanged. A delivered result
SHALL also carry the `message_id`. An HTTP error result SHALL carry Telegram's `description` with the token removed.

Source: inferred by agent, from the AES consolidation plan row 11 (the waiting-issue push moves off Project Meta's
`deliver_telegram`, which sent the same flag).

#### Scenario: link-preview-off-on-request

- **WHEN** `push()` is called with `no_preview=True` and Telegram accepts the message
- **THEN** the body is the chat id, the text and `disable_web_page_preview: true`, and the result carries the message id
- **AND WHEN** Telegram answers an HTTP error with a description
- **THEN** the result is not delivered, carries the description and does not carry the token

### Requirement: Git inspection is inert

Read-only characterization and source-checkout producer identification SHALL disable repository Git hooks and fsmonitor commands. They SHALL preserve committed revision binding, accurate dirty state and static source facts without executing the inspected repository's integrations.

Source: inferred by agent from Brian's active Lockstep goal requiring structural inspection without executing inspected code, and the reproduced local fsmonitor command, 2026-11-08.

#### Scenario: Local monitor during characterization

- **GIVEN** a committed project whose local Git configuration names a monitor command
- **WHEN** its files are characterized
- **THEN** the monitor is not invoked and facts retain their actual revision and dirty state

#### Scenario: Local monitor during producer identity

- **GIVEN** a tracked source checkout whose local Git configuration names a monitor command
- **WHEN** the running producer's checkout revision is identified
- **THEN** the monitor is not invoked and the actual checkout identity is retained

### Requirement: Instruction quality findings are advisory

`scripts/audit_instruction_quality.py` SHALL report oversized, misplaced, duplicated and derivable content in the
instruction files of one repository (`--repo-root`) or of every repository in the project graph (`--all`), as text or
`--json`, and SHALL NOT rewrite any instruction file.

Source: Brian, 2026-11-06, approving the harness review's Context row ("i approve": a nightly check for stale or
contradicting rules); carried over unchanged from Project Meta `f6f0d6f91`.

#### Scenario: quality-findings-are-advisory

- **WHEN** a repository's instruction file is longer than the line budget
- **THEN** the audit reports an `oversized` finding and the file is unchanged

### Requirement: Freshness comes from git history

`scripts/scan_doc_freshness_ecosystem.py` SHALL date each active repository's root instruction file (AGENTS.md, else
legacy CLAUDE.md) and top-level `docs/*.md` by the last commit that touched it, and SHALL report the drift against the
repository's last code commit, never a self-declared date header.

Source: carried over unchanged from Project Meta `f6f0d6f91` (Brian, 2026-11-06, as above).

#### Scenario: freshness-comes-from-git-history

- **WHEN** a repository has an AGENTS.md committed in git
- **THEN** the scan names AGENTS.md as its primary document and dates it from git

### Requirement: The project graph comes from the settings

Both audits SHALL read the project graph named by `PROJECT_GRAPH`, else `~/code2/aes-config/PROJECT_GRAPH.json`, unless
a path is given on the command line; they SHALL NOT read a graph beside the script.

Source: inferred by agent, from the aes-config split (Brian, 2026-11-16, "i approve d20 and d21": the machinery is
public, his records are private).

#### Scenario: the-project-graph-comes-from-the-settings

- **WHEN** `PROJECT_GRAPH` is not set
- **THEN** the default graph is `~/code2/aes-config/PROJECT_GRAPH.json`, and when it is set, the named file

### Requirement: The collector reads the frozen copy and never writes to a register

The feedback collector SHALL read existing learnings only from the folder named by `LEARNINGS_REGISTER` (default `~/code2/learnings-archive/entries`). It SHALL NOT write to any learnings register: `file_item` SHALL fail, and `--legacy-register` SHALL be refused with a non-zero exit.

Source: Brian, 2026-11-16: "i approve A" (Decision 18: freeze the register; docs/planning/project-meta-retirement-plan.md row 2 and this spec's Purpose; commit 4e785b286)

#### Scenario: register-read-only

- **WHEN** the collector builds its repeat index and a caller tries `file_item` or `--legacy-register`
- **THEN** the index is built from the `LEARNINGS_REGISTER` folder, `file_item` raises, and `--legacy-register` exits non-zero before any work

### Requirement: Notices route by who must act

`scripts/operator_notify_router.py` SHALL record every notice in `notifications.jsonl` before any delivery and then
attempt the routes of its severity: `info` none, `agent` a keyed concern, `attention` and `urgent` an ntfy push checked
at the broker, `needs-human` a desktop toast, a Telegram message and a concern labelled with the waiting label. A
`needs-human` notice SHALL be refused unless its title and action pass the wording check, SHALL count as delivered only
when Telegram accepted it, and SHALL be sent once per state of its key until the key is resolved.

Source: Brian, 2026-10-06 ("these should go to an autonomous agent to fix unless my input is actually needed"; Project
Meta issue #1958), carried over unchanged from Project Meta `ee2957b1f`.

#### Scenario: routes-by-severity

- **WHEN** a `needs-human` notice with an allowed title and action is sent twice with the same state
- **THEN** the toast, Telegram and concern routes are attempted the first time only, and both notices are in the record

### Requirement: The concern repository comes from the settings

The router SHALL file concerns in the repository named by `OPERATOR_CONCERN_REPO`, else by `concern_repo:` under
`operator_notify:` in `graph-config.yaml` beside the project graph. With neither, the concern route SHALL fail with a
reason naming both, and SHALL NOT fall back to any built-in repository. The Telegram token, chat id and ntfy topic
SHALL NOT be read from that settings file.

Source: inferred by agent, from the AES consolidation plan row 11 and the aes-config split (Brian, 2026-11-16, "i approve
d20 and d21": the machinery is public, his settings are private).

#### Scenario: concern-repository-comes-from-the-settings

- **WHEN** the settings name `concern_repo` and a `needs-human` concern is filed
- **THEN** it is created in that repository with the configured waiting label
- **AND WHEN** no repository is named anywhere
- **THEN** the concern route reports not delivered with the reason and no `gh` call is made

### Requirement: An open legacy concern is not duplicated

While a repository listed in `legacy_concern_repos:` holds an open concern for a key (the `concern:feedback` label and
the hidden `concern-key` marker, as `concern_issue.find_existing` reads them), the router SHALL update or close that
concern there instead of using the concern repository. A closed or missing legacy concern SHALL NOT be reopened by the
router; the concern is filed in the concern repository.

Source: inferred by agent: Project Meta #2713 (key `usage-pace`, `waiting:brian`) was open when the router moved, and
moving it would change its `repo#number`, which the waiting-issue push treats as a new issue for Brian.

#### Scenario: an-open-legacy-concern-is-not-duplicated

- **WHEN** a legacy repository holds an open concern for the key and the router files or resolves that key
- **THEN** the legacy concern is commented on or closed and nothing is created in the concern repository

### Requirement: Required declared input coverage

The evidence and reconciliation library APIs SHALL accept an optional mapping from existing verification-subject ids to literal repository-relative required file or directory paths. Omitting the mapping SHALL preserve current behavior. When ordinary freshness is CURRENT but applicable required paths lack recorded declared coverage, the observation SHALL be UNKNOWN and SHALL NOT support or refute criterion standing. Its original record and assessments SHALL remain unchanged. Existing revision, target-entry, supersession and qualified-refutation rules SHALL remain authoritative.

Source: inferred by agent (archived change 2026-11-07-required-evidence-inputs, proposal.md: Brian's 2026-11-07 Lockstep completion goal authorizes narrow AES integration; no words of Brian's recorded)

#### Scenario: weak-history-cannot-mask-staleness

- **WHEN** a weak subprocess observation omits a required source directory, a correctly declared observation is later recorded, and that source changes again
- **THEN** the old weak observation is UNKNOWN, the correctly declared observation is STALE, and neither supplies current support

#### Scenario: refutation-is-retained

- **WHEN** a current refuting observation declares all required inputs
- **THEN** it remains CURRENT and its assessment still refutes the requirement

#### Scenario: legacy-route-inference

- **WHEN** a legacy observation names a criterion instead of a verification subject
- **THEN** applicable configured subjects are inferred through assessed evidence requirements and its recorded dependency paths supply the legacy coverage fallback

### Requirement: Literal repository path coverage

Required-input qualification SHALL normalize lexical path components, permit a declared directory to cover descendant inputs, and reject unsafe, absolute, traversal, wildcard and repository-escaping paths. A child file SHALL NOT cover its ancestor directory. For observations with a dependency basis, explicit declared dependencies SHALL supply coverage; discovered imports SHALL NOT substitute for required declarations. Legacy observations without a dependency basis SHALL use their recorded dependency paths.

Source: inferred by agent (archived change 2026-11-07-required-evidence-inputs, proposal.md: Brian's 2026-11-07 Lockstep completion goal authorizes narrow AES integration; no words of Brian's recorded)

#### Scenario: unsafe-paths-fail

- **WHEN** a required path is unsafe or escapes the repository through a symlink
- **THEN** qualification fails with an evidence error instead of accepting or silently ignoring it
