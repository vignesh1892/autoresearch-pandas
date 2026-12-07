## ADDED Requirements

### Requirement: Research Agent CLI
The system SHALL provide `python research.py` that runs a configurable number
of research iterations (`--iterations`, default 1).

#### Scenario: Run three iterations
- **WHEN** the user runs `python research.py --iterations 3`
- **THEN** three experiments are attempted and each is recorded in `results.tsv`

#### Scenario: Missing credentials
- **WHEN** no Claude credentials are configured (no `ANTHROPIC_API_KEY` and no `ant auth login` profile)
- **THEN** the program exits with a non-zero code and a message suggesting `ant auth login` or `ANTHROPIC_API_KEY`

### Requirement: Baseline Measurement
At the start of every run, the agent SHALL evaluate the current
`program.py`, use it as the best runtime for that run, and record it as a `BASELINE` row.

#### Scenario: Start of a run
- **WHEN** `python research.py` starts
- **THEN** a `BASELINE` row is written with the current runtime

### Requirement: Candidate Generation
The agent SHALL send Claude (default model `claude-opus-5-5`) the contents of `research.md`, the current
`program.py`, and recent experiment history, and SHALL request one hypothesis
and a complete replacement `program.py`.

#### Scenario: Valid response
- **WHEN** Claude returns a hypothesis and one python code block defining `run`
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

#### Scenario: Experiment number already used
- **WHEN** a branch `autoresearch/experiment-<NNN>` already exists on `origin` or locally
- **THEN** the next unused number is chosen

#### Scenario: Publishing fails
- **WHEN** push or PR creation fails for an accepted experiment
- **THEN** the failure is reported, the run returns to the base branch and continues

#### Scenario: Cumulative PRs
- **WHEN** an experiment is accepted after an earlier accepted experiment in the same run
- **THEN** its PR contains both changes and its description says to merge only the latest PR

### Requirement: Automatic Setup Checks
Before measuring the baseline, the agent SHALL create the dataset if missing,
verify Claude credentials with a free API call, and with `--publish` verify the
`origin` remote, `gh` login, a clean working tree on the base branch, and pull
the latest base branch.

#### Scenario: Wrong branch
- **WHEN** `--publish` is given and the current branch is not the base branch
- **THEN** the program exits before any API request with a message naming the branch to check out

#### Scenario: Missing dataset
- **WHEN** `data/input.csv` does not exist
- **THEN** `prepare.py` is run automatically

### Requirement: Code Guardrails
Generated code SHALL be rejected before it runs unless it only imports
`pandas`, `numpy` or `pyarrow`, uses no blocked built-ins (`open`, `eval`,
`exec`, `compile`, `__import__`, ...), no dunder attributes, no file-writing
methods, and references its `input_path` argument inside `run`.

#### Scenario: Forbidden import
- **WHEN** the code imports `os` or `subprocess`
- **THEN** the iteration is recorded as `ERROR` and the code is never executed

#### Scenario: Hard-coded result
- **WHEN** `run` never uses its input path argument
- **THEN** the iteration is recorded as `ERROR`

### Requirement: Execution Isolation and Tamper Detection
The evaluator SHALL run without environment variables that look like secrets
(keys, tokens, passwords). After each experiment the agent SHALL verify that
`evaluate.py`, `prepare.py`, `research.md`, `research.py` and `data/input.csv`
are unchanged and that no new files were created.

#### Scenario: Protected file changed
- **WHEN** a protected file's hash differs after an experiment
- **THEN** `program.py` is restored and the whole run stops with an error

#### Scenario: New file created
- **WHEN** an experiment creates a new file in the project
- **THEN** the experiment is rejected
