# data-pipeline Specification

## Purpose
Define the business logic implemented by `program.py`, the only file the
research agent may change. Any implementation is acceptable as long as it
satisfies these requirements.

## Requirements

### Requirement: Entry Point
`program.py` SHALL expose `run(input_path)` that accepts a path to the input
CSV and returns a pandas `DataFrame`.

#### Scenario: Evaluator import
- **WHEN** `evaluate.py` executes `from program import run`
- **THEN** the import succeeds and `run("data/input.csv")` returns a DataFrame

### Requirement: Active-Status Filter
The pipeline SHALL include only rows whose `status` equals `"ACTIVE"`.

#### Scenario: Inactive rows excluded
- **WHEN** a city has both ACTIVE and INACTIVE rows
- **THEN** only ACTIVE `amount` values contribute to that city's total

### Requirement: Sum Amount Per City
The pipeline SHALL return one row per city with columns exactly
`["city", "amount"]`, where `amount` is the sum of ACTIVE amounts for that city.

#### Scenario: Output shape
- **WHEN** `run` is called on the standard dataset
- **THEN** the result has 5 rows and columns `["city", "amount"]`

#### Scenario: Row order is free
- **WHEN** the result rows are returned in any order
- **THEN** the evaluator still accepts it, because it sorts by `city` first

### Requirement: Exact Numerical Equality
The returned values SHALL be exactly equal (`DataFrame.equals`) to the
reference implementation in `evaluate.py`, including dtypes.

#### Scenario: Changed summation precision
- **WHEN** an optimization changes the dtype (e.g. `float32`) or summation order so totals differ in the last bits
- **THEN** correctness fails and the experiment is rejected

### Requirement: No Shortcuts
The pipeline SHALL read and process the input file on every call. It SHALL NOT
hard-code results, cache output across runs, or skip required processing.

#### Scenario: Hard-coded result
- **WHEN** `run` returns precomputed totals without reading the file
- **THEN** the change violates the research rules and is rejected
