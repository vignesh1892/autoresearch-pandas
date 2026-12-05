# Change: Add Gemini research agent loop (`research.py`)

## Why
`research.md` and `architecture.txt` describe an automated loop where a Gemini
agent proposes optimizations to `program.py`, but `research.py` is empty. Today
every iteration must be run by hand. This change implements the loop so
experiments run unattended and are judged consistently.

## What Changes
- Implement `research.py` as a CLI that runs N research iterations.
- Each iteration: build a prompt from `research.md`, current `program.py`, and
  `results.tsv`; ask Gemini for one hypothesis plus a full replacement
  `program.py`; run `evaluate.py`; accept or revert per the acceptance rule.
- Establish a baseline runtime on first run.
- Append every iteration to `results.tsv` (defined schema).
- Optional `--publish` flag to create the branch, commit, push, and open a PR
  for accepted experiments using `git` and `gh`.
- Guardrails: reject responses that are not valid Python, that lack
  `def run(`, or that would touch any file other than `program.py`.

## Impact
- Affected specs: new `research-agent` capability; relies on `evaluation`,
  `data-pipeline`, and `research-workflow`.
- Affected code: `research.py` (new logic); `requirement.txt` unchanged
  (`google-genai` already listed).
- Requires `GEMINI_API_KEY` in the environment; `gh` authenticated for `--publish`.
