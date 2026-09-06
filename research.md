# AutoResearch Data Engineering Experiment

You are working on a Data Engineering AutoResearch experiment based on the Karpathy AutoResearch pattern.

## Repository

This repository contains a Pandas-based performance optimization experiment.

The objective is to automatically discover faster implementations while maintaining exactly the same business logic and output.

## Important Files

* `research.md` — research objective and constraints
* `program.py` — the ONLY implementation file you are allowed to modify
* `evaluate.py` — fixed evaluation and correctness logic
* `prepare.py` — dataset generation
* `data/input.csv` — fixed input dataset
* `results.tsv` — experiment history

## Your Task

For each research iteration:

1. Read `research.md`.
2. Inspect the current `program.py`.
3. Inspect previous experiment results if available.
4. Identify ONE meaningful optimization opportunity.
5. Modify ONLY `program.py`.
6. Do not modify `evaluate.py`.
7. Do not modify `research.md`.
8. Do not modify `prepare.py`.
9. Do not modify `data/input.csv`.
10. Run the evaluator:

```bash
python evaluate.py
```

11. Verify that correctness passes.
12. Measure the execution time.
13. Compare the result with the current best result.
14. Keep the change only if the result is correct AND faster.
15. Revert the change if it is not better.
16. Run the final tests again after accepting the change.

## Git Workflow

For every accepted experiment:

1. Create a new branch from the latest main branch.

Branch naming convention:

```text
autoresearch/experiment-<number>
```

Example:

```text
autoresearch/experiment-001
```

2. Make the required change to `program.py`.

3. Run:

```bash
python evaluate.py
```

4. Confirm:

```text
Correct : True
```

5. Compare the runtime against the previous best.

6. If the candidate is faster and correct:

   * keep the change
   * commit the change
   * push the branch
   * create a Pull Request to `main`

7. If the candidate is slower or incorrect:

   * revert the change
   * do NOT create a Pull Request.

## Commit Message

Use:

```text
perf: optimize pandas processing - experiment <number>
```

Example:

```text
perf: optimize pandas processing - experiment 001
```

## Pull Request

The PR title must be:

```text
AutoResearch: Pandas optimization experiment <number>
```

The PR description must contain:

### Objective

What optimization was attempted.

### Change

What was changed in `program.py`.

### Benchmark

Include:

```text
Previous runtime:
New runtime:
Improvement:
Correctness:
```

### Result

Clearly state whether the experiment improved the current best result.

### Validation

Include the command executed:

```bash
python evaluate.py
```

and the result.

## Strict Restrictions

DO NOT:

* modify `evaluate.py`
* modify `research.md`
* modify `prepare.py`
* modify the input CSV
* modify the benchmark logic
* modify the correctness logic
* hard-code the expected result
* remove required processing
* skip processing to artificially improve runtime
* change the business requirement
* change output semantics
* commit credentials or API keys

## Research Philosophy

Do not make arbitrary code changes.

Each experiment should test a specific hypothesis.

Examples:

* reduce unnecessary columns while reading CSV
* improve filtering efficiency
* optimize data types
* optimize groupby operations
* reduce intermediate DataFrames
* reduce memory usage
* evaluate an alternative Pandas implementation

Only ONE primary optimization should be tested per experiment.

## Acceptance Rule

The experiment is successful only if:

```text
correctness == True
AND
new_runtime < previous_best_runtime
```

If either condition fails:

```text
REJECT
```

If both conditions pass:

```text
ACCEPT
```

The goal is not to produce code that merely looks better.

The goal is to experimentally discover a measurably faster and correct Data Engineering implementation.
