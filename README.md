# autoresearch-pandas

An **AutoResearch** experiment for Data Engineering, based on Andrej Karpathy's
AutoResearch pattern. An LLM agent (Claude) repeatedly tries to make a Pandas
pipeline faster. A fixed evaluator checks that the output is still exactly
correct and measures the runtime. A change is kept only if it is **correct AND
faster**.

## How it works

```text
research.md ──instructions──▶ Claude Agent ──modifies──▶ program.py
                                                            │ execute
                                                            ▼
                                                       evaluate.py
                                                   (correctness + runtime)
                                                            │
                                                            ▼
                                                       results.tsv
                                                            │
                                                            ▼
                                                  KEEP / REVERT → next run
```

### The business logic
From `data/input.csv` (`id, city, status, amount`, 5M rows): keep rows with
`status == "ACTIVE"` and sum `amount` per `city`. The result is a DataFrame with
columns `["city", "amount"]`.

## Project layout

| File | Purpose | Agent may edit? |
|------|---------|-----------------|
| [research.md](research.md) | Instructions, rules, and acceptance criteria for the agent | No |
| [program.py](program.py) | The pipeline being optimized: `run(input_path)` | **Yes (only this file)** |
| [evaluate.py](evaluate.py) | Reference result, correctness check, timing | No |
| [prepare.py](prepare.py) | Generates a seeded 5M-row dataset | No |
| [research.py](research.py) | Claude agent loop (Anthropic API) | No |
| [architecture.txt](architecture.txt) | Flow diagram | No |
| [openspec/](openspec/) | Specifications and proposed changes | No |
| `data/input.csv`, `results.tsv` | Generated data and history (git-ignored) | No |

## Quick start

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

# 2. Install dependencies
pip install -r requirement.txt

# 3. Generate the benchmark dataset (~5M rows, written to data/input.csv)
python prepare.py

# 4. Measure the current implementation
python evaluate.py
```

Expected output:

```text
Runtime : 2.3101 seconds
Correct : True
Rows    : 5
```

(The runtime shown is only an example. It depends on your machine.)

## Running an experiment

### By hand or with a coding agent
Follow the steps in [research.md](research.md):

1. Pick **one** hypothesis (e.g. `usecols`, dtypes, `category` for `city`/`status`, the `pyarrow` engine).
2. Edit only `program.py`.
3. Run `python evaluate.py`.
4. **Accept** if `Correct : True` and the runtime is below the current best. Otherwise **revert**.

### Automated with Claude
`research.py` runs the loop with Claude through the Anthropic API
(`anthropic` Python SDK, default model `claude-opus-5-5`). Design:
[openspec/changes/add-research-agent](openspec/changes/add-research-agent/proposal.md).

```bash
ant auth login                    # or: set ANTHROPIC_API_KEY=your-key (export on macOS/Linux)
python research.py --iterations 5
python research.py --iterations 5 --publish   # also branch, commit, push, open PR
```

| Option | Default | Meaning |
|--------|---------|---------|
| `--iterations` | 1 | Number of experiments to run |
| `--repeats` | 3 | Evaluator runs per candidate; the median runtime is used |
| `--min-gain` | 0 | Minimum improvement (%) required to accept |
| `--model` | `claude-opus-5-5` | Claude model to use |
| `--publish` | off | For each accepted experiment: branch, commit, push, open a PR |

Each run first measures the current `program.py` as the baseline. Each experiment then:

1. Sends `research.md`, the current best `program.py` and recent history to Claude.
2. Claude replies with one hypothesis and a complete new `program.py`.
3. The reply is checked: it must parse, define `run`, and not import `evaluate`.
4. `evaluate.py` runs `--repeats` times. The change is kept if every run is correct and the median is faster. Otherwise `program.py` is restored.
5. The result is appended to `results.tsv`: experiment, timestamp, hypothesis, runtime, best_runtime, correct, decision.

If Claude declines a request, the API retries it on a fallback model
(`fallbacks: "default"`). Each request costs API tokens.

## Acceptance rule

```text
ACCEPT  if  correct == True  AND  new_runtime < previous_best_runtime
REJECT  otherwise
```

> **Note:** correctness uses `DataFrame.equals`, which requires an exact match.
> Changing float dtypes (e.g. `float32`) or the summation order can change the
> last digits and fail the check, even when the logic is the same.

## Git workflow for accepted experiments

| Item | Format |
|------|--------|
| Branch | `autoresearch/experiment-<NNN>` (from latest `main`) |
| Commit | `perf: optimize pandas processing - experiment <NNN>` |
| PR title | `AutoResearch: Pandas optimization experiment <NNN>` |
| PR body | Objective, Change, Benchmark (previous/new runtime, improvement, correctness), Result, Validation |

Rejected experiments are reverted and never pushed.

## Rules

Do **not**: modify `evaluate.py`, `research.md`, `prepare.py`, or the input CSV;
hard-code results; skip processing; change the output; or commit API keys.

## Specifications (OpenSpec)

The project uses [OpenSpec](https://github.com/Fission-AI/OpenSpec) for
spec-driven development:

```text
openspec/
├── project.md                         # project context and conventions
├── specs/                             # current behaviour
│   ├── dataset-generation/spec.md
│   ├── data-pipeline/spec.md
│   ├── evaluation/spec.md
│   └── research-workflow/spec.md
└── changes/
    └── add-research-agent/            # proposal: implement research.py
        ├── proposal.md
        ├── design.md
        ├── tasks.md
        └── specs/research-agent/spec.md
```

With the OpenSpec CLI installed (`npm install -g @fission-ai/openspec`):

```bash
openspec list                      # active changes
openspec show add-research-agent
openspec validate --strict
```

## Requirements

- Python 3.10+
- pandas 2.2.3, numpy 1.26.4, anthropic (Claude API SDK)
- ~250 MB free disk space for `data/input.csv`
