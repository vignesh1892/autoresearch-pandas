# Design: research agent loop

## Context
The harness (`prepare.py`, `evaluate.py`) is fixed and trusted. The agent must
only ever produce a new `program.py`. Runtime on a 5M-row CSV is noisy, so a
single timing can produce false "improvements".

## Goals / Non-Goals
- Goals: unattended iterations, consistent accept/reject decisions, full history.
- Non-Goals: multi-file changes, parallel experiments, changing the evaluator.

## Decisions
- **Run the evaluator as a subprocess** (`python evaluate.py`) and parse its
  stdout, rather than importing it. This avoids module caching of `program.py`
  between iterations and keeps the evaluator a black box.
- **Repeat timing**: run the evaluator `--repeats` times (default 3) and use
  the median runtime. A candidate is correct only if every run is correct.
- **Minimum improvement margin**: `--min-gain` (default 0%) lets users require,
  for example, a 2% gain before accepting, to filter out noise.
- **Whole-file replacement**: Claude returns the complete `program.py` inside a
  single ```python fenced block. Simpler and safer than applying diffs.
- **Revert via backup**: keep the last accepted `program.py` content in memory
  and restore it on reject (no reliance on `git checkout`).
- **Model**: Claude via the `anthropic` Python SDK and the Messages API (one request per iteration, so no agent framework is needed). Configurable `--model`, default `claude-opus-5-5`, with adaptive thinking and `output_config.effort` set explicitly (`high`) because this model defaults to `medium`. Use streaming with `get_final_message()` since the reply contains a whole file. Check `stop_reason`: treat `refusal` or `max_tokens` as `ERROR`.
- **Credentials**: `anthropic.Anthropic()` with no arguments, which picks up `ANTHROPIC_API_KEY` or an `ant auth login` profile. Never hard-code a key.

## results.tsv schema
Tab-separated, header row, one line per iteration:

| column | example |
|---|---|
| `experiment` | `003` |
| `timestamp` | `2026-12-05T21:40:12` |
| `hypothesis` | `read only city,status,amount via usecols` |
| `runtime` | `1.8423` |
| `best_runtime` | `2.3101` |
| `correct` | `True` |
| `decision` | `ACCEPT` / `REJECT` / `ERROR` / `BASELINE` |

## Risks / Trade-offs
- Float-exact correctness may reject valid optimizations → surface the failure
  reason in history so the agent learns to preserve dtypes and order.
- LLM may return invalid code → recorded as `ERROR`, file restored.

## Open Questions
- Should accepted experiments auto-merge locally to `main` when `--publish` is off?
