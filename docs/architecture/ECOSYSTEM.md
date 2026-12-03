---
description: Adopted ecosystem consolidation direction, first legacy-source review, evidence limits and next reading sequence
status: current
doc_role: supporting_context
last_checked: 2026-11-14
---

# Ecosystem capabilities and predecessor review

Tracking: [AES #856](https://github.com/BrianMills2718/agentic-engineering-system-canonical/issues/856).

## Outcome and authority

A person or agent should find an existing capability, its provider, exact input
and output contracts, consumers and evidence from one discovery route. Each
project can consume existing capabilities and contribute new reusable work.
Source: Brian's 2026-11-13 explanation and approval recorded in
[Decision 0014](../decisions/0014-ecosystem-consolidation-and-legacy-review.md).

AES owns this consolidation and review. Implementations, provider metadata,
schemas, dataset custody and observations retain their native owners. This page
owns the first-pass review and design discussion; accepted choices belong in
Decision 0014, and unresolved work in the existing [question ledger](../planning/open-questions.json)
(Q36–Q42). Proposed donor dispositions below are judgments, not completed
migration or authorization to restart old machinery.

## A concrete discovery journey

A project needs documents turned into claims. From one entry point, it should
find the semantic job, compare provider options, inspect a versioned output
schema, see which consumers accept it, and open evidence for a particular
provider/consumer connection. A dataset catalogue may locate its input files;
a runtime tool registry may make the chosen callable available to an agent.
These are connected capabilities with distinct responsibilities.

The same journey must work for other jobs: model access, file conversion,
planning, approval, scheduling or retrieval. Claim extraction is an example,
not the definition of the catalogue's domain.

## Current mismatch

The accepted AES [Decision 0012](../decisions/0012-capability-reuse-enforced-at-plan-adoption.md)
selects ACA's two-file catalogue. The later workspace [Decision 0004][workspace-list]
selects a workspace jobs/tools list. Project Meta's [registry architecture][pm-architecture]
locates its semantic catalogue in Project Meta. These concern partially distinct
levels, but repeat discovery and ownership decisions without a common update path.

Company Planning's [bounded-design instructions][planning-reuse] still require
ACA catalogue reuse and say reused code outside it does not count. ACA's inspected
files contain four package groups and three reuse candidates; Project Meta has
60 semantic catalogue entries and 24 ownership entries. Its 60 capability records
all link to one of ten ownership families, so differing IDs here are intentional
levels, not evidence of 60 broken joins.

The ecosystem-ops implementation already describes itself as a derived view;
Decision 0012's statement about competing self-described authorities is historical
context, not an accurate description of that current module's stated role.
It still reads the old sources. Its [loaders][merged-view] return empty results
for absent/unreadable/invalid inputs, and its output omits catalogue-only entries.
It can therefore obscure both known capabilities and source failure. These are
source-inspected failure paths, not observed production incidents.

The earlier local comparison found 31 of 64 distinct Project Meta boundary
bindings in the 36-contract runtime snapshot updated November 5. This is dated
snapshot coverage, not proof that 33 providers are absent or broken. Private
runtime data is not copied into this public review; reproduce against an explicit
local snapshot if this comparison is needed for migration.

## Target division of facts

| Fact | Authoritative home | What the discovery view shows |
| --- | --- | --- |
| Semantic job and cross-project selection/disposition | AES-owned integration decision, linked catalogue identity; final storage/provider is Q36 | Stable ID, aliases, purpose, alternatives and decisions |
| Callable/API/package identity and description | Provider source or native manifest | Owner, exact revision/version, invocation route, inputs/outputs |
| Payload schema and semantic checks | Natural contract owner, including data-contracts where appropriate | Versioned schema references and explicit compatibility/adaptation claims |
| Dataset and snapshot custody | Dataset manifest and data_library's native sources | Input asset references and resolution/verification states |
| Consumer relationship | Consumer dependency/configuration plus separate runtime evidence | Declared, source-inspected and observed use as distinct states |
| Strategic owner versus operating custody | Owning decision versus native operational records | Who maintains it versus who can operate/recover it |
| Availability, compatibility and effectiveness | Revision-bound observations | What was checked, when, where, limitations and stale/unknown/error |

One discovery route does not require one universal runtime or one file. Names
alone cannot establish schema compatibility, provider suitability or invocation
readiness. Import-dependent tool registration is one source of metadata; it must
not hide packages that were not imported, external services or non-callable jobs.

## First reading: what is worth carrying forward?

This is a bounded review of the cited documents and implementation seams at the
pinned source revisions. It is not a complete review of any donor repository.
Current use establishes dependencies; proposed dispositions assess value and fit.

| Source | Best idea or information to preserve | Concern and proposed disposition |
| --- | --- | --- |
| [Project Meta registry architecture][pm-architecture] | Separate capability, implementation/tool, action, schema, ownership, custody and views; use stable identities to connect them. | **Adapt** distinctions into AES. Reconcile its old global-authority claim; do not clone every layer as a new service. |
| [Project Meta semantic catalogue][pm-catalog] | Capability/family IDs, explicit provider bindings, evidence and source pointers. | **Adapt** unique entries with aliases and provenance. Recheck readiness instead of copying status. |
| [Ownership registry][pm-ownership] | Current host versus intended owner; provisional decisions, migration gates and blocking uncertainties. | **Adapt** strategic decisions separately from observed consumer use. A known-consumer label is not fresh execution proof. |
| [ecosystem-ops merged view][merged-view] | Joins tool and contract facts and exposes expectation gaps. | **Reuse/adapt candidate** as a view, not selected yet. Fix error-to-empty collapse, omitted catalogue-only records and bare-name joins before relying on it. |
| [ACA package registry][aca-registry] and [manifest catalogue tool][aca-tool] | Versioned package metadata, invariant notes and real source-target resolution. | **Keep native metadata; adapt exporter** as one source. AST target resolution does not establish installation, typed compatibility or successful invocation. |
| [ACA reuse candidates][aca-candidates] | Candidate versus observed evidence; limitations, rejected promotion and uncertainty preserved explicitly. | **Preserve** these distinctions. An implementation selected for future confirmation is a candidate, not ready software. |
| [data-contracts architecture][contracts-model] | Shared schemas and pure validation stay separate from discovery and execution. Minimal graph records required contracts and producer outputs. | **Keep contract ownership; consider minimal graph** for a plan view. Rich action/composition machinery remains optional until a consumer needs it. |
| [Source-claim locators][claim-locators] | Exact source hash and span, optional transcript placement, explicit withheld/set-aside records. | **Keep domain seam; adapt evidence pattern** where useful. A locator establishes source identity, not truth or readiness. |
| [data_library resolver][dataset-resolver] and [prompt discovery][dataset-readme] | Portable snapshot identity, remote versus materialized state, exact source revision and discovery without copying source authority. | **Keep dataset owner; adapt source-owned revision-bound discovery pattern.** A schema-reference string does not prove compatible consumption. |
| [llm_client tool metadata][tool-metadata] | Registration beside implementation, input/output type information and duplicate-name checks. | **Keep runtime owner; adapt metadata export.** Session activation and keyword search are not a complete ecosystem catalogue or suitability test. |
| [Project Meta policy system][policy-system] | One discoverable system map, native owners, coverage boundaries and explicit gaps. | **Salvage information needs.** Its old global entrypoint must eventually route to AES; do not import outdated claim/mailbox authority. |
| [Enforced Planning operating model][ep-model] | Outcome-first slices, uncertainty-sensitive planning, candidate/canonical evidence and consumer-boundary acceptance. | **Compare with Company Planning before adding.** Many principles already exist in AES; preserve rationale without a duplicate planning hierarchy. |
| [Project Meta policy registry][policy-registry] | Intent, scope, source, honest enforcement status, feedback route and maintenance triggers. | **Adapt selectively.** Do not activate legacy rows by importing them or treat a disposition hash as semantic/enforcement proof. |
| [Concern lifecycle decision][concern-lifecycle] | Stable concern identity, verifier-owned closure on a landed revision, recurrence reopening and feedback machinery checking itself. | **Adapt principles; integration unresolved.** A real attempted repair was rejected because the recurrence proof also passed on the broken revision. |
| [Earlier AES predecessor harvest][old-harvest] | Non-success states, recovery, legitimate counter-cases and parent verification. | **Preserve already adopted clauses; review residuals.** Do not resume the old supervisor, adapters or Plan 16 from historical next steps. |

## Concerns and recommendations

1. **Identity:** qualify provider/tool/action names and versions. The current merged
   view indexes some metadata by bare name; collisions can overwrite unrelated facts.
   Preserve legacy IDs through aliases and an explicit migration mapping.
2. **Coverage:** distinguish a known job, candidate provider, source-resolved target,
   runnable provider, adopted consumer and fit for this requirement. Preserve missing,
   unknown, unavailable, stale and error states rather than returning an empty success.
3. **Update path:** generate provider descriptions/contracts from owning sources.
   Author cross-project fit decisions once. A central hand-maintained copy would
   reproduce the fragmentation even if it were stored in AES.
4. **Reuse:** judge a donor against the ecosystem outcome and its guarantees, not
   popularity, historical investment or mere current use. Keep context and rejected
   fits so a later project can reuse knowledge as well as implementation.
5. **Governance:** Enforced Planning's old claim-first instructions conflict with
   current native worktrees and ship. Keep useful planning semantics; flag and route
   stale entrypoints before another agent treats them as current authority.
6. **Controls:** keep policy intent separate from configured, delivered, executed and
   effective machinery. Exceptions, legitimate passes, recovery and retry must survive
   consolidation. Existing AES feedback/policy concerns remain open.

## Second reading: concern identity, repair and recurrence

This source review covers Project Meta's accepted 2026-09-14 concern-lifecycle
decision, `feedback/concern-repair.yaml`, and the observer/verifier at the pinned
Project Meta revision [f1e27c9][concern-code]. It also reads AES's
`scripts/learning_loop/fix_owner.py`, `effects.py` and the relevant effects stage
in `problems.py` at AES revision [268d58e][aes-review-revision]. This is code and
design inspection, not a new live run.

| Concern | What the sources establish | Limit or recommendation |
| --- | --- | --- |
| Identity and evidence | Project Meta's decision chooses GitHub Issues as the shared concern register, with a stable key in the issue body; native stores keep evidence. AES separately derives problem IDs from its feedback members and looks up closed issues by a `concern-key` body marker. | Preserve the stable-key plus native-evidence split. Do not assume these IDs are already the same namespace or that two issue systems are one register. Define key ownership and cross-links before composing them. |
| Closure | Project Meta's concern-repair verifier says it checks the report, changed prevention paths, a recurrence proof that fails on the observed revision and passes on the fix, a green source signal, and an independent root-cause review. After landing it checks for a passing record tied to the exact tree and rechecks the source signal. | This is a stronger closure contract than issue state or receipt presence. The decision itself records a real attempted repair rejected because its recurrence proof also passed on the broken revision. That is direct counterevidence that a verifier-shaped workflow can still have a weak proof. |
| Live evidence | The same decision records one live repair attempt rejected at that recurrence gate; it also says that a repair passing every gate, landed closure, and a Codex run had not yet been observed at that decision's date. | Treat those as dated observations, not present-day deployment status. The reviewed source revision describes intended gates; this review did not query current timers, run a repair, or establish a successful end-to-end cycle. |
| AES receipt check | AES accepts an issue receipt when its comment contains parseable JSON with a timezone-aware `enforced_at`, a nonempty revision and verification reference, and the comment was created at or after that time. Fix-owner also checks the disposition and issue close reason. | These are structural checks on the comment and issue fields; this code does not open the referenced revision or execute the referenced verification. A valid receipt marker is therefore not equivalent to independent verifier evidence. |
| Recurrence | AES effects separates records around the receipt timestamp, ignores later restatements linked to an earlier incident, counts later sightings, revokes a licence and can reopen a concern in file mode. | This is a valuable feedback pattern. It depends on the effects job running and on the input reports being sufficiently complete; the current AES state says effects/fix-owner jobs are disabled. No absence-of-recurrence claim follows from a zero count. |
| Composition | Project Meta's concern lifecycle decision names GitHub Issues for concern state and Plan 273 for execution; AES has native Feedback records, issue markers and its own effects database. | Do not create a third concern register. Q42 remains open until the key namespace, register owner, evidence links and closure authority are mapped across actual consumers and a current successful landed path is observed. |

**Recommendation:** carry the design principles into AES: one durable concern identity,
native evidence ownership, explicit disposition, verifier-owned closure on the landed
revision, and recurrence reopening. Adapt the exact integration only after tracing
current producers/readers and proving a successful, revision-bound closure path. Keep
the negative-control failure as a required design lesson: a proof must fail on the
known-broken revision as well as pass on the fix. Do not count issue closure, a receipt
string, or a configured registration as proof of repair or ongoing operation.

## Third reading: catalogue records, readers and one discovery route

Measured on 2026-11-14 against Project Meta f1e27c9, ACA 8b1d846, ecosystem-ops
484f1c1 and code2-workspace cb9cdf0 (local checkouts, read-only).

| Source | What is in it | Who reads it (code, not prose) |
| --- | --- | --- |
| Project Meta semantic catalogue | 60 capability entries, 10 families, 76 bindings (56 boundary-only, 12 tool-only, 8 both) across 10 projects; 64 distinct boundary names, no duplicates | ecosystem-ops merged view; `check_capability_catalog.py`; `audit_governed_repo.py`; an initiative dashboard source type |
| Project Meta ownership registry | 24 entries: 10 are exactly the catalogue's family IDs, 14 exist only here; 16 adopted, 8 provisional | `check_capability_consumption.py` (compares `known_consumers` with imports), `check_capability_catalog.py`, `check_capability_custody_registry.py` |
| ACA registry and reuse candidates | 4 packages providing 15 identifiers; 3 reuse candidates (2 candidate, 1 observed) | Company Planning's `method_conformance` reuse check |
| Workspace jobs list | about 70 job rows (72 table lines), keyed by job, written for humans | Agents are told to read it first; no code reads it (the one scripted mention is a docstring in `process_tracing`) |
| ecosystem-ops merged view | Derived join of tool registry, contract registry and the Project Meta catalogue | Operators and agents via its CLI |

**Record comparison.** The ACA identifiers and the Project Meta capability IDs do
not overlap at all (0 shared of 15 and 60), and the workspace list names none of
the 60 catalogue IDs. So there is no existing alias table: each source describes a
different level (job, package, semantic capability, owning project) and the
"same" capability cannot be joined by name. Alias mapping must be authored once
(Q37), not inferred.

**The existing merged view, run for real.** Its JSON output has 55 rows carrying
39 distinct capability IDs. Of the catalogue's 60 IDs, 33 appear and 27 do not
(for example `digimon_benchmark_run`, `onto_canon6_digimon_export`). Negative
control: pointing it at an absent catalogue file, or one with invalid YAML, still
exits 0 with 55 rows, every row relabelled `uncatalogued`, and no error naming the
failed source. So an unreadable source is visible only as a sudden change of
labels, which a reader cannot tell from "nothing is catalogued"; this confirms
the source-inspected failure path in the first reading with an observation.
This is one run at one revision, not an incident history.

**Recommended route (one entry point, not one file).**

1. The workspace jobs list stays the human entry, because it is the page agents
   are already told to open. Give each row a stable capability ID and a link to its
   native source records. Do not add a fourth hand-maintained catalogue.
2. Generate the machine-readable discovery view by adapting the ecosystem-ops
   merged view, reading the Project Meta catalogue, the ACA files and tool/contract
   registries as native sources. Fix three defects before relying on it: report a
   missing or invalid source as an error state; include catalogue-only entries
   (the 27 absent above); join on provider-qualified names, not bare names.
3. Author the alias table (job ID to catalogue ID to ACA identifier) once, in AES
   next to the Decision 0014 record, and use it as the only place the levels are
   tied together.

This beats the alternatives on the evidence: reading only Project Meta would drop
the ACA packages and the human jobs; ACA's two files cover 4 packages and the workspace list does
not reference them; a new AES store would add the fragmentation Q36
is meant to remove. The recommendation is not demonstrated: no provider-to-schema-
to-consumer journey has been built (sequence step 3). Confidence: moderate.

## Fourth reading: concern-key ownership and one landed repair

Concern identity is a hidden `<!-- concern-key: KEY -->` marker in a GitHub issue
body under the `concern:feedback` label. The marker is written by five separate
code paths and the key text has no shared format.

| Writer | Key shape | Reads and closes through |
| --- | --- | --- |
| workspace `concern_issue.py` (reference adapter) | caller-supplied | open, comment, reopen on recurrence, close with evidence |
| ecosystem-ops `concern_sync.py` and `feedback_loop.py` | `concern_key` field, hashed into action file names | same marker search |
| Project Meta `sync_friction_concerns.py` | `policy-friction-cluster:<id>` | `concern_repair_feedback.py`; its closure check is registered only for this prefix |
| personal-vps `concern_alert.py`, never-absolute-brain `alerts.py` | `APP/unit/UNIT` or free text | own throttle, same marker |
| AES `problems.py` | `feedback-rule-<problem id>-<hash>` and issue-created slugs | `concern_enforcement(key)`: closed issue, receipt comment |

So the namespace is shared only by convention, the register is per repository
(Project Meta and AES each hold their own `concern:feedback` issues), and closure
authority differs by writer: the Project Meta five-gate verifier (friction keys
only), automatic "verified green" closes from the failed-unit watcher, and AES
fix-owner disposition plus receipt. This is the mapping Q42 asked for; choosing the
single owner is still a decision to author, not something the code already did.

**Current evidence of a successful repair.** AES concern 783
(`headless-lane-no-tracker-unclosable`) was opened 2026-10-13 22:07 UTC and closed
as completed 23:22 UTC with a receipt naming revision `add1dd5` and Project Meta
PR 2563. Checked here directly:

| Check | Result |
| --- | --- |
| Receipt revision exists and is the PR 2563 merge, an ancestor of Project Meta main | yes |
| Regression test `tests/test_session_resume_missing_tracker.py` at the landed revision `add1dd5` | 1 passed, exit 0 |
| Same test file at the pre-fix first parent `1708b51` (negative control) | 1 failed with "cross-session resume requires one existing exact session tracker", exit 1 |
| Same test at current Project Meta revision `f1e27c9` | 1 passed, exit 0 |
| AES `concern_enforcement` on this key, and on an invented key | returns the receipt; returns None |

This is the pattern the concern-lifecycle decision requires: a proof that fails on
the broken revision and passes on the fix, still passing now. Limits: I ran the
single test myself; the receipt's verification field is a PR link, which AES code
does not open or execute; the repair came from the fix-owner path, not the Project
Meta five-gate verifier, which has still not been observed to pass in live use;
no recurrence check ran, because the effects and fix-owner timers are disabled
(only the collector, labels and router timers are scheduled); the concern has no
later comments, which is absence of reopening, not proof of no recurrence.

## Fifth reading: instruction delivery (selected policies)

Policies read: `instruction-surface-sync` (partially enforced, 8 listed gaps) and
`instruction-payload-size` (advisory, one gap: nothing invokes it). Observed:

- AES `AGENTS.md` (9,163 bytes) is a generated copy of `CLAUDE.md` (10,841 bytes)
  made by `scripts/meta/render_agents_md.py` from `scripts/relationships.yaml`; its
  sync check passes (exit 0). A Project Meta mechanism therefore still decides what
  Codex reads in AES (Q40; retired in the eighth reading).
- Project Meta's subtree-instruction checker exits with an error for AES: its
  registry path `enforced-planning/scripts/subtree_instruction_registry.yaml`
  does not exist, so classification is skipped. The quality audit reports 1 file,
  10,841 bytes, 0 findings.
- The payload check observes 167 files against a 32,768-byte per-file cap with
  the Codex root (`core.md`, 17,888 bytes) counted; 3 are newly over the cap
  (`hermes-agent` 75,191, Mock-Call-Agent 53,243, ecosystem-ops 41,896) and none
  is AES. It is not wired into any hook or timer, so those 3 are visible only when
  someone runs it.
- Delivery differs from parity: in this session the host injected instruction
  files when a shell command touched a path, in addition to the ones loaded at
  start. Parity of files does not show what a given client loads; the policy's own
  last gap says so.

Recommendation: source each rule once (core rules in the workspace file, repo
rules in the repo), retire the CLAUDE-to-AGENTS generator route for AES only after
Codex's native read of the repository file is confirmed, and wire the payload
check into the existing nightly job. Not done here; the policy families beyond
these two (inventory of 263, 169 advisory) remain unreviewed.

## Sixth reading: alias table and the first discovery journeys

Measured 2026-11-14 on ecosystem-ops 23d961d (the merged view after PRs 201 and 202),
the Project Meta catalogue at f1e27c9 and the local contract registry and
observability database (read-only). Receipt:
discovery-journey-20261114.json (`evidence/runs/discovery-journey-20261114.json`, git `b9c9c714c`),
produced by `scripts/discovery_journey.py` (retired at `239604540`; `git show 239604540~1:scripts/discovery_journey.py`); no model call.

**Alias table.** [0014-capability-aliases.yaml](../decisions/0014-capability-aliases.yaml)
has 16 rows covering all 10 catalogue families, 4 ACA packages and 3 ACA candidates
exactly once. 6 rows tie a workspace job to a catalogue family because both
name the same provider; one ties the documents-to-claims job to an ACA candidate
by job only (no shared provider); the rest are one-sided and say so. The checker
exits 1 on an unknown or duplicated reference and 2 when a source cannot be read.
No ID was matched by similarity.

**Fixes to the existing view (merged upstream).** A missing, invalid or unavailable
source is now returned as a named state (the command prints it and exits 3, and rows
become `unknown`, not `uncatalogued`); catalogue entries with no registered tool or
contract are listed as `catalogue_only`; tool joins use project plus tool name;
rows carry the contract version. Before: 55 rows, 33 of 60 catalogue IDs. After:
82 rows (55 registered, 27 catalogue-only), all 60 IDs present.

| Journey | Provider and schema | Declared consumers | Observed callers (boundary aggregates) |
| --- | --- | --- | --- |
| `llm_structured` | `llm_client.call_llm_structured` v1.0.0; output schema present, input schema absent | research_v3, onto-canon6, grounded-research, open_web_retrieval | 91 projects; only onto-canon6 is both declared and observed; 3 declared consumers have no observed calls; 90 observed callers are undeclared |
| `web_search` | `open_web_retrieval.search` v0.1.0; input schema present, output absent; 4 further tool providers in the catalogue | research_v3, onto-canon6, osint_tools | 3 projects (ecosystem-ops 662 events, open_web_retrieval 72, one other); none is declared |

Reading: the declared consumer list is not a consumer index. In both journeys it
disagrees with what the logs observed, so discovery must show declared and
observed as separate states (Q38) and must not present the contract's list as who
uses a capability. Limits: names are compared as strings; a logged call is not
proof of fit; no provider-to-consumer schema compatibility was tested; schemas for
the second capability are partial.

**Failure exercises (on copies of the real sources).** Catalogue missing: failed
source `capability_catalog` named `missing`, 55 rows all `unknown`, 0 catalogue-only rows.
Catalogue invalid YAML: named `invalid`, same result. Contract registry invalid:
named `invalid`; the other sources still produce 71 rows. Provider schema version
changed in the source (1.0.0 to 9.9.9): the view shows the new version on the next
read, because it stores no copy. The stored receipt recorded a digest per source and
`scripts/discovery_journey.py --check-receipt` (retired at `239604540`) named each source as fresh, stale, missing or
unrecorded (exits 1 unless all are fresh). Exercised on a copy: unchanged is fresh, a revised
source is stale, a deleted source is missing, a receipt without digests is unrecorded; the
real receipt checked fresh against the real sources when written. The observability database
is compared by size and modification time, not content (10 GB).

## Seventh reading: the concern register, the verifier live, and recurrence

Measured 2026-11-14 on Project Meta f1e27c9, code2-workspace cb9cdf0 and AES 62dbd41.
Receipt: concern-lifecycle-live-20261114.json (`evidence/runs/concern-lifecycle-live-20261114.json`, git `b9c9c714c`); no model call.

**Single register and closure owner (recommendation, inferred by agent; working default
until Brian says yes).** The register is the GitHub issue under the `concern:feedback`
label, identified by the hidden `concern-key` marker, written through the one helper
`scripts/concern_issue.py` in code2-workspace. It is the only writer that creates,
retitles, reopens on recurrence and closes by key, and the other five writers (fourth
reading) already file through the same marker. The closure owner is the Project Meta
five-gate verifier, because it is the only closure check that runs the repair's control
on the observed revision and on the fix. Its one limit: `source_signal_green` supports
only the `policy-friction-cluster:` key prefix, so a concern such as 783 (key
`headless-lane-no-tracker-unclosable`) cannot pass the full verifier today. Widening
that gate is the smallest change that makes the owner cover all keys; it is not made here.
AES keeps only rule licences (`concern_enforcement`), not a second register.

**Verifier observed live (all five gates).** First `recurrence_proof` alone on the real landed
repair of concern 783 (observed 1708b51, fix add1dd5, Project Meta PR 2563): the regression
test exits 1 before and 0 after; swapped revisions and a missing harness file fail it.
Then `verify_repair` end to end in a scratch clone (never pushed): observed 1708b51, fix =
the landed code and test change of that PR plus one scratch commit holding the repair report
and a synthetic friction cluster, because `source_signal_green` accepts only the
`policy-friction-cluster:` key prefix. Result: report contract, prevention-in-diff,
recurrence proof, source signal and the independent review (a real model call, verdict
`root_cause_fixed`) all passed. **Negative result:** the first run, on the whole landed PR
diff (about 1,700 lines of plan receipts beyond the code), failed: the verifier truncates the
diff at 60,000 characters, so the reviewer never saw the code and returned
`insufficient_evidence`. Limits: synthetic concern key and cluster; the report and binding
were written by this session, not by the repair executor; the fixed tree is a scratch commit;
the review is one model call (cost not measured) and may vary between runs.
`tests/test_concern_repair.py` passes (30 tests).

**Executor-written repair: five refusals, then a pass that landed.** The Project Meta repair
executor was run on the real open concern #1883 (documentation-health) in a scratch clone. The
first five attempts each passed the four mechanical gates and were refused by the independent
review as `patch_only` (a test that never exercised the hook, a repair that only registered the
reported paths, a hook check that failed open when its baseline was missing). Two defects were
fixed in Project Meta (PR 2797: the custody step needed a claim although claims are retired, and
the Codex reviewer crashed in a blank temp directory) and the executor was changed to give the
reviewer's earlier reasons to the next attempt (PR 2798). The sixth run, in the unmodified flow,
passed all five gates (recurrence proof exit 1 on 7e4dccc, 0 on the fix; Codex verdict
`root_cause_fixed`), was merged as Project Meta PR 2799 (7ec507f), and `verify_canonical` on the
landed tree returned a pass, while the same check on the pre-fix tree returned no record.
Limits: binding and observation were written by this session in a scratch state root; landed on
focused tests only; the issue's closure at the next daily audit is not observed; one concern, six
attempts, one reviewer model. Records: the `executor_written_repair_passed` and
`executor_written_repairs` sections of the receipt.

**Recurrence reopening.** Run for real against a throwaway issue (#866 in this repository,
deleted afterwards): created, closed, then `open_concern` reopened it with the comment
"Recurred after closure." An open issue only receives a comment (stand-in `gh`, negative
control). Not observed: AES `effects.py` reopening in file mode.

**Timers.** `feedback-effects.timer` and `feedback-fix-owner.timer` are disabled and
inactive. They are not enabled here; enabling them is Brian's decision.

## Eighth reading: exception, recovery and closure policy families; what Codex loads

Policy registry at Project Meta f1e27c9, rows read in full for seven policies; not a
263-policy audit.

| Policy | Status | Reading and legitimate counter-case |
| --- | --- | --- |
| `fail-loud` | enforced | Core rule. Gap: no project-wide blocking gate; relies on prose and optional ruff. Counter-case: a probe that may legitimately return "not available" must say so as a named state, as the merged view now does (sixth reading), never an empty result. |
| `recoverable-git-publication-authority` | partially enforced | Allows recoverable git actions only with recorded Brian ownership; no preflight yet, so it is schema visibility only. Counter-case: workspace core.md lets merges proceed after a passing local check, a looser route than this row records. |
| `archive-to-home-archive` | advisory | Enforcement blocks only the supported archive command; shell moves bypass it. Counter-case: AES retirement used `git rm` with a commit that keeps the files (docs/retired/2026-11-12.md), which core.md lists as a deletion exception. |
| `policy-lifecycle-first-pass-feedback` | checked | Friction goes to policy_friction.md. The agent still decides what qualifies. |
| `concerns-to-issues-immediately` | advisory | Names ISSUES.md, while the live register is GitHub issues with a concern key (seventh reading): the row is stale against the register. |
| `stage-aware-verification-lanes` | partially enforced | Boundary, increment and terminal lanes. Counter-case: core.md moves full suites to a nightly job. No plan linter exists. |
| `situation-declared-checklists` | partially enforced | Domain-local; no shared situation registry. |

Pattern: all three families are mostly advisory or partly enforced, and the two
closure-related rows (`concerns-to-issues-immediately`, `policy-lifecycle-first-pass-feedback`)
name a different place from the register chosen above. Proposed disposition: update the
`concerns-to-issues-immediately` row to name the issue register; do nothing else here.

**What Codex loads (observed).** `codex exec -s read-only` (codex-cli 0.169.0) in an AES
worktree, asked to list instruction sources from its context only, named three:
`~/code2/workspace/agents/core.md`, `~/code2/AGENTS.md` and the AES `AGENTS.md`
(heading "Agentic Engineering System — Canonical governance"). It did not list `CLAUDE.md`
(the config fallback to `CLAUDE.md` applies only when `AGENTS.md` is absent). The loaded
AES file is the generated 9,163-byte projection of the 10,841-byte `CLAUDE.md`; the
projection says omitted rules are read from `CLAUDE.md` directly, which Codex does not
do. One run; self-report by the model, 27,855 tokens.

**Generator route (Q40): retired for AES (2026-11-14).** Evidence, one run each: with
`CLAUDE.md` reduced to the single line `@AGENTS.md` and `AGENTS.md` holding the full
hand-maintained text, `claude -p` in an AES worktree reported the governance heading as loaded
from `AGENTS.md` through the import, and `codex exec` listed the AES `AGENTS.md` and found no
`GENERATED FILE` text. Codex now gets the whole file instead of the 9,163-byte projection, which
is under the 32,768-byte payload cap. Removed: the renderer, the sync check, the rendering
library and its test, and the `make check` step (`docs/retired/2026-11-14.md` (git `b9c9c714c`)).
Not checked: other repositories that may read `scripts/relationships.yaml` or `meta-process/`
(left in place), and the Project Meta subtree checker, which already errored for AES.

## Ninth reading: earlier AES designs and retained evidence

Read: `docs/retired/2026-11-12.md` (what was removed, restore command at b0d4cbd) and
the 2026-09-26 harvest of the archived Inside Success AES at 37dc876cc3 (25 ideas, 13
stall lessons), plus the donor re-entry rule. Not read: the code and traces behind
individual harvested items. Nothing is reinstated.

Ideas that still bind current open work (each has a stated trigger in the harvest):

- Item 8, BLOCK then bounded recovery then ALLOW, and a check may block only with an
  executable observer and a negative control: the same standard the live verifier
  run above applies, and the reason the full verifier's missing gates are named.
- Item 13, a rule and its exceptions are one object, every rule has a counter-case: the
  eighth reading found counter-cases only by hand, because the registry has no
  field for them.
- Item 15, lesson-to-check promotion with red, green and legitimate-case observations:
  the shape of the 783 repair.
- Item 14, instruction surface generated with an equality check: the generator route
  under review in Q40.
- Stall lessons 4, 6 and 9 (implemented reported as operating; receipts never read;
  a promoted check is not a changed behaviour): the reason this review binds each claim
  to a revision and lists what was not observed.

Disposition: keep as rationale and counter-evidence; no mechanism is adopted.

## Bounded consolidation sequence

| Step | Visible result and evidence | Status |
| --- | --- | --- |
| 1. Read and reconcile direction | This review, accepted Decision 0014, linked Q36–Q42 and pinned source map | Initial bounded pass recorded; no exhaustive review claim |
| 2. Compare records and choose publication provider | Unique facts/aliases/readers/writers accounted for; one proposed source-to-view mapping; compare existing exporter/view with sufficient catalogue products | Done: records compared, route recommended, alias table authored and checked (third and sixth readings); provider selection is a working default awaiting Brian's veto (Q36–Q38) |
| 3. Deliver one discovery journey | Real provider → versioned schema → real consumer → observed receipt, plus a second different capability; a reader finds and compares both | Receipt for two capabilities (sixth reading). Partial: schema compatibility untested, consumer lists disagree with observation, no cross-project discovery page yet |
| 4. Exercise freshness and failure | Change a provider description or schema; view refreshes or reports stale; unavailable input cannot look empty/complete | Exercised on copies: missing and invalid sources named, schema change visible on next read, catalogue-only entries listed (sixth reading); stale stored receipt detected by digest (stale, missing, unrecorded states) |
| 5. Reconcile upstream routes | Workspace, ACA, Project Meta and Company Planning point at the demonstrated route; preserve old IDs and recovery references before retirement | Not implemented |

Each implemented discovery/refresh run must retain inputs, source revisions,
processing steps, tool arguments/results and output for inspection. Any model
step must use the existing harness/llm_client path with complete available trace
and a measured or worked cost basis; this documentation review introduces no
new runtime model call or estimated price.

## Continue reading the older system

Continue in this order, updating this page and the existing question ledger rather
than creating parallel trackers. A source counts as reviewed only for named
sections and a pinned revision, with proposed disposition and unresolved material.

1. **Catalogue writers and readers:** compared in the third reading (records,
   readers, a measured run of the merged view). Remaining: author the alias table
   and build one provider-to-consumer journey (Q36, Q37).
2. **Concern/repair lifecycle:** key-ownership map, a landed repair (fourth reading),
   register and closure owner chosen, `verify_repair` (five gates) and a real reopen
   observed live (seventh reading). Remaining: a repair written by the executor, the
   verifier's key-prefix and diff-truncation limits, and the timers decision (Q42).
3. **Policy families and exceptions:** instruction-delivery families (fifth reading)
   and seven exception, recovery and closure rows (eighth reading). No full
   263-policy audit has happened.
4. **Instruction delivery:** generation route, subtree checker, payload check (fifth
   reading); Codex and Claude loads observed and the AES generator retired (eighth
   reading). Remaining: agent-skills sync and other repositories' readers of
   `scripts/relationships.yaml` (Q40).
5. **Earlier AES designs and evidence:** retirement record and harvest read (ninth
   reading). Remaining: the code and complete traces behind a selected harvested item.

## Workspace into AES split

Folded from the retired proposal `docs/planning/workspace-into-aes-split.md` (`git show e7eb4acd5:docs/planning/workspace-into-aes-split.md`; Q45). Nothing in `code2-workspace` has moved; this summarizes the approved Option A direction (Brian, 2026-11-14: portable core in public AES, personal rules and identity as configuration in a private profile repository, machine templates in AES with values in the profile).

| Folder or file (`code2-workspace`, 1,055 tracked files on 2026-11-14) | Files | Proposal | Reason |
| --- | ---: | --- | --- |
| `agents/core.md`, `agents/index.md`, `AGENTS.md`, `agents/code-folder*.md` | 5 | split | Generic rules to core using "the user"; personal hard lines, quotes, dates, and accessibility rules to the private profile |
| `agents/topics/*.md` | 16 | split per file | Generic method to core; `project-rules.md`, `glossary.md`, and `shared-state.md` to the private profile whole |
| `agents/rule-sources.md` | 1 | profile | Personal quotes and incident history |
| `hooks/` (`base.yml`, markdownlint, `outward_send_log.py`) | 3 | core | Shared commit checks; user name parameterized |
| `scripts/` | 85 | split per file | Generic tools (`ship.py`, `lane_sweep.py`, `repo_format.py`, `doc_reachability.py`, `archive_dir.py`, `batch.py`) to core; personal/machine scripts to machine layer |
| `systemd/`, `windows/`, `launchd/` | 129 | machine | Templates in AES, values in the private profile |
| `config/`, `proposals/` | 262 | profile | Safety-net/allowlists/secret names and personal review history |
| `.claude/`, `.agents/`, `harness/` | 20 | read first | Classify per file when the split runs |
| `openspec/`, `tests/`, `docs/`, `wiki/` | 517 | follow the item | Move alongside the file each describes |

This begins the continuing review Brian requested. The completed portion is the
first source pass and consolidation direction; the queue remains explicit.

[workspace-list]: https://github.com/BrianMills2718/code2-workspace/blob/e430021149b5f24dac1fd082f48dd93071899f8a/docs/decisions/0004-one-capabilities-list.md
[pm-architecture]: https://github.com/BrianMills2718/project-meta/blob/f1e27c906f6c78a6d544bf62a878367640f7d186/docs/ops/CAPABILITY_REGISTRY_ARCHITECTURE_V0.md
[pm-catalog]: https://github.com/BrianMills2718/project-meta/blob/f1e27c906f6c78a6d544bf62a878367640f7d186/scripts/capability_catalog.yaml
[pm-ownership]: https://github.com/BrianMills2718/project-meta/blob/f1e27c906f6c78a6d544bf62a878367640f7d186/scripts/capability_ownership_registry.yaml
[merged-view]: https://github.com/BrianMills2718/ecosystem-ops/blob/484f1c1fc51cabe26e507f3f1b46378cc90c4f01/capability_registry.py
[aca-registry]: https://github.com/BrianMills2718/agentic-capability-architecture-canonical/blob/8b1d8460b968166e7020fdc55b8068561ea48199/capability_registry.yml
[aca-candidates]: https://github.com/BrianMills2718/agentic-capability-architecture-canonical/blob/8b1d8460b968166e7020fdc55b8068561ea48199/reuse_candidates.yml
[aca-tool]: https://github.com/BrianMills2718/agentic-capability-architecture-canonical/blob/8b1d8460b968166e7020fdc55b8068561ea48199/tools/capability_catalog.py
[planning-reuse]: https://github.com/BrianMills2718/company-planning/blob/497405299c68de0da8c3ac92e4c265d4d6c3403e/plugins/company-planning/skills/bounded-design/SKILL.md#capability-reuse-default
[contracts-model]: https://github.com/BrianMills2718/data-contracts/blob/ff6f13bc32252ab3b687a16f68191c6a7ebc5329/wiki/system-model.md
[claim-locators]: https://github.com/BrianMills2718/data-contracts/blob/ff6f13bc32252ab3b687a16f68191c6a7ebc5329/src/data_contracts/source_claims.py#L189
[dataset-resolver]: https://github.com/BrianMills2718/data_library/blob/035a3e32fff14dfe880a9909d4e04e855c7398f2/src/data_library/resolver.py
[dataset-readme]: https://github.com/BrianMills2718/data_library/blob/035a3e32fff14dfe880a9909d4e04e855c7398f2/README.md#prompt-discovery
[tool-metadata]: https://github.com/BrianMills2718/llm_client/blob/4ee0cf800587598672dfacfed99ea2954c2e01e6/llm_client/tools/decorator.py
[policy-system]: https://github.com/BrianMills2718/project-meta/blob/f1e27c906f6c78a6d544bf62a878367640f7d186/docs/ops/POLICY_SYSTEM.md
[policy-registry]: https://github.com/BrianMills2718/project-meta/blob/f1e27c906f6c78a6d544bf62a878367640f7d186/policy/registry.yaml
[ep-model]: https://github.com/BrianMills2718/enforced-planning/blob/faf7d9e/PLANNING_OPERATING_MODEL.md
[concern-lifecycle]: https://github.com/BrianMills2718/project-meta/blob/f1e27c906f6c78a6d544bf62a878367640f7d186/docs/ops/ADR-2026-09-14-one-feedback-concern-lifecycle.md
[concern-code]: https://github.com/BrianMills2718/project-meta/tree/f1e27c906f6c78a6d544bf62a878367640f7d186/scripts/concern_repair_feedback.py
[aes-review-revision]: https://github.com/BrianMills2718/agentic-engineering-system-canonical/tree/268d58e6c1a6e8ecf697396752635ee7d5b1c639
[old-harvest]: https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/37dc876cc3dd7f88ece46873f17a0015228af123/research/synthesis/2026-09-26-inside-success-aes-harvest.md
