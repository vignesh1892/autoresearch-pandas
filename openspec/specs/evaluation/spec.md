# evaluation Specification

## Purpose
Provide a fixed, trusted harness (`evaluate.py`) that decides whether a
candidate `program.py` is correct and how fast it is.

## Requirements

### Requirement: Reference Result
The evaluator SHALL compute the expected output with its own unmodified
reference implementation (filter ACTIVE, group by `city`, sum `amount`, sort by
`city`, reset index).

#### Scenario: Reference independent of candidate
- **WHEN** `program.py` is changed
- **THEN** the expected result is still produced by `reference_result` in `evaluate.py`

### Requirement: Timed Candidate Run
The evaluator SHALL measure wall-clock time of the `run()` call only, using
`time.perf_counter()`. Reference computation and post-sorting SHALL be
excluded from the timing.

#### Scenario: Runtime measurement
- **WHEN** `python evaluate.py` is executed
- **THEN** the reported runtime covers only `run(INPUT_FILE)`

### Requirement: Correctness Check
The evaluator SHALL sort the candidate result by `city`, reset its index, and
mark it correct only if column names, row count, and `DataFrame.equals` all
match the reference.

#### Scenario: Correct candidate
- **WHEN** the candidate output matches the reference
- **THEN** the evaluator prints `Correct : True`

#### Scenario: Wrong column name
- **WHEN** the candidate returns columns `["city", "total"]`
- **THEN** the evaluator prints `Correct : False`

### Requirement: Report Format
The evaluator SHALL print three lines:

```text
Runtime : <seconds, 4 decimals> seconds
Correct : <True|False>
Rows    : <row count>
```

#### Scenario: Machine-readable output
- **WHEN** the research loop parses evaluator stdout
- **THEN** it can extract runtime, correctness, and rows from these lines

### Requirement: Immutable Harness
`evaluate.py` SHALL NOT be modified by the research agent.

#### Scenario: Agent edits evaluator
- **WHEN** an experiment diff touches `evaluate.py`
- **THEN** the experiment is rejected
