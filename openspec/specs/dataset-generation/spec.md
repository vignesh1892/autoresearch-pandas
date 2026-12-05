# dataset-generation Specification

## Purpose
Produce a fixed, reproducible benchmark dataset so that every experiment is
measured against identical input.

## Requirements

### Requirement: Deterministic Dataset
`prepare.py` SHALL generate `data/input.csv` using a seeded random generator
(`numpy.random.default_rng(42)`) so that repeated runs produce identical files.

#### Scenario: Regenerating the dataset
- **WHEN** `python prepare.py` is run twice
- **THEN** both runs produce byte-identical `data/input.csv` files

### Requirement: Dataset Schema
The dataset SHALL contain exactly 5,000,000 rows with columns
`id, city, status, amount` in that order.

- `id`: integers 1..5,000,000
- `city`: one of `Chennai, Bangalore, Mumbai, Delhi, Hyderabad`
- `status`: `ACTIVE` (p=0.7) or `INACTIVE` (p=0.3)
- `amount`: uniform float in [10, 1000), rounded to 2 decimals

#### Scenario: Schema check
- **WHEN** the generated CSV is loaded
- **THEN** it has 5,000,000 rows, the four columns above, and no index column

### Requirement: Output Location
The generator SHALL create the `data/` directory if missing and SHALL print the
output path, row count, and file size in MB.

#### Scenario: Fresh checkout
- **WHEN** `data/` does not exist and `python prepare.py` is run
- **THEN** `data/` is created and `data/input.csv` is written

### Requirement: Dataset Is Not Versioned
The generated CSV SHALL be git-ignored and SHALL NOT be modified by the
research agent.

#### Scenario: Agent attempts to edit input
- **WHEN** an experiment diff touches `data/input.csv`
- **THEN** the experiment is rejected
