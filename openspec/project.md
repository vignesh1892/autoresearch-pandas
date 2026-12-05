# Project Context

## Purpose
`autoresearch-pandas` is a Data Engineering experiment based on the Karpathy
AutoResearch pattern. An LLM agent (Claude) repeatedly proposes a single
optimization to a Pandas pipeline, a fixed evaluator checks correctness and
measures runtime, and the change is kept only if it is both correct and faster
than the current best. The goal is to discover a measurably faster
implementation without changing business logic or output.

## Tech Stack
- Python 3.10+
- pandas 2.2.3, numpy 1.26.4 (pinned in `requirement.txt`)
- `anthropic` Python SDK for the Claude research agent (default model `claude-opus-5-5`)
- Git + GitHub (one branch / PR per accepted experiment)

## Components
| File | Role | Mutable by agent? |
|------|------|-------------------|
| `research.md` | Agent instructions, constraints, acceptance rule | No |
| `prepare.py` | Generates the deterministic 5M-row dataset `data/input.csv` | No |
| `program.py` | The pipeline under optimization: `run(input_path) -> DataFrame` | **Yes (only file)** |
| `evaluate.py` | Reference implementation, correctness check, timing | No |
| `research.py` | Research agent loop (currently empty, see `changes/add-research-agent`) | No |
| `results.tsv` | Experiment history (git-ignored) | Appended by loop |
| `architecture.txt` | ASCII flow diagram of the loop | No |

## Business Requirement
Given the input CSV with columns `id, city, status, amount`: keep rows where
`status == "ACTIVE"`, then return the sum of `amount` per `city` as a
DataFrame with columns `["city", "amount"]`.

## Project Conventions

### Code Style
- Plain, readable Python; module-level constants in UPPER_CASE.
- `program.py` must expose `run(input_path)` with an unchanged signature.

### Architecture Patterns
- Single mutable file under test; everything else is fixed harness.
- One hypothesis per experiment (e.g. `usecols`, dtypes, `category`, engine choice).

### Testing Strategy
- `python evaluate.py` is the only test. It must print `Correct : True`.
- Runtime is wall-clock (`time.perf_counter`) around `run()` only.

### Git Workflow
- Branch: `autoresearch/experiment-<NNN>` from latest `main`.
- Commit: `perf: optimize pandas processing - experiment <NNN>`.
- PR title: `AutoResearch: Pandas optimization experiment <NNN>`.
- Rejected experiments are reverted and never pushed.

## Important Constraints
- Never modify `evaluate.py`, `research.md`, `prepare.py`, or `data/input.csv`.
- Never hard-code results, skip required processing, or change output semantics.
- Never commit credentials or API keys (Claude credentials come from `ant auth login` or the `ANTHROPIC_API_KEY` environment variable).
- Correctness uses `DataFrame.equals`, which is exact: float summation order
  changes can make an otherwise valid optimization fail.

## External Dependencies
- Anthropic Claude API (via `anthropic`), authenticated with `ant auth login` or `ANTHROPIC_API_KEY`.
- GitHub (`gh` CLI) for pushing branches and opening PRs.
