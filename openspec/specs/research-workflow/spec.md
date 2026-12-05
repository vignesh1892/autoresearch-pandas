# research-workflow Specification

## Purpose
Define how a single research iteration is run, judged, recorded, and published,
as described in `research.md` and `architecture.txt`.

## Requirements

### Requirement: One Hypothesis Per Experiment
Each experiment SHALL test exactly one primary optimization hypothesis and
SHALL modify only `program.py`.

#### Scenario: Multi-file diff
- **WHEN** a candidate change modifies any file other than `program.py`
- **THEN** the experiment is rejected and reverted

### Requirement: Acceptance Rule
An experiment SHALL be accepted only if
`correct == True AND new_runtime < previous_best_runtime`; otherwise it SHALL
be rejected.

#### Scenario: Faster and correct
- **WHEN** the evaluator reports `Correct : True` and a runtime below the current best
- **THEN** the change is ACCEPTED and becomes the new best

#### Scenario: Correct but slower
- **WHEN** the evaluator reports `Correct : True` but runtime is not lower than the best
- **THEN** the change is REJECTED and `program.py` is reverted

#### Scenario: Faster but incorrect
- **WHEN** the evaluator reports `Correct : False`
- **THEN** the change is REJECTED regardless of runtime

### Requirement: Experiment Branch and Commit
For each accepted experiment the workflow SHALL create branch
`autoresearch/experiment-<NNN>` from the latest `main`, commit only
`program.py` with message `perf: optimize pandas processing - experiment <NNN>`,
and push the branch.

#### Scenario: Accepted experiment 1
- **WHEN** experiment 001 is accepted
- **THEN** branch `autoresearch/experiment-001` exists with one commit `perf: optimize pandas processing - experiment 001`

### Requirement: Pull Request
For each accepted experiment the workflow SHALL open a PR to `main` titled
`AutoResearch: Pandas optimization experiment <NNN>` whose description contains
the sections Objective, Change, Benchmark (previous runtime, new runtime,
improvement, correctness), Result, and Validation (command and output).

#### Scenario: Rejected experiment
- **WHEN** an experiment is rejected
- **THEN** no branch is pushed and no PR is created

### Requirement: Experiment History
Every experiment, accepted or rejected, SHALL be appended to `results.tsv`
so later iterations can see prior results. `results.tsv` is git-ignored.

#### Scenario: Next iteration reads history
- **WHEN** a new iteration begins
- **THEN** the agent is given the current best runtime and prior hypotheses from `results.tsv`

### Requirement: Secrets Hygiene
API keys SHALL be read from the environment and SHALL NOT be committed.

#### Scenario: Key in diff
- **WHEN** a diff contains an API key
- **THEN** the commit is not made
