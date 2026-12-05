## ADDED Requirements

### Requirement: Research Agent CLI
The system SHALL provide `python research.py` that runs a configurable number
of research iterations (`--iterations`, default 1).

#### Scenario: Run three iterations
- **WHEN** the user runs `python research.py --iterations 3`
- **THEN** three experiments are attempted and each is recorded in `results.tsv`

#### Scenario: Missing API key
- **WHEN** `GEMINI_API_KEY` is not set
- **THEN** the program exits with a non-zero code and a message naming the variable

### Requirement: Baseline Measurement
Before the first experiment, the agent SHALL evaluate the current
`program.py` and record it as the best runtime if no prior best exists.

#### Scenario: Empty history
- **WHEN** `results.tsv` does not exist
- **THEN** a `BASELINE` row is written with the current runtime

### Requirement: Candidate Generation
The agent SHALL send Gemini the contents of `research.md`, the current
`program.py`, and recent experiment history, and SHALL request one hypothesis
and a complete replacement `program.py`.

#### Scenario: Valid response
- **WHEN** Gemini returns a hypothesis and one python code block defining `run`
- **THEN** the code block is written to `program.py` for evaluation

#### Scenario: Invalid response
- **WHEN** the response has no code block, fails to parse, or lacks `def run(`
- **THEN** the iteration is recorded as `ERROR` and `program.py` is left unchanged

### Requirement: Noise-Resistant Judging
The agent SHALL evaluate each candidate `--repeats` times, use the median
runtime, and accept only if every run is correct and the median is lower than
the best runtime by at least `--min-gain` percent.

#### Scenario: One incorrect repeat
- **WHEN** any repeat reports `Correct : False`
- **THEN** the candidate is rejected

### Requirement: Automatic Revert
On reject or error the agent SHALL restore `program.py` to the last accepted
version.

#### Scenario: Slower candidate
- **WHEN** a correct candidate is slower than the best
- **THEN** `program.py` is restored byte-for-byte to the previous best

### Requirement: History Logging
The agent SHALL append one tab-separated row per iteration to `results.tsv`
with columns `experiment, timestamp, hypothesis, runtime, best_runtime, correct, decision`.

#### Scenario: Header creation
- **WHEN** `results.tsv` is created for the first time
- **THEN** the header row is written before any data rows

### Requirement: Optional Publishing
When `--publish` is given, the agent SHALL perform the branch, commit, push,
and pull request steps defined by the `research-workflow` capability for each
accepted experiment.

#### Scenario: Publish disabled
- **WHEN** `--publish` is not given
- **THEN** no git branches, commits, or PRs are created
