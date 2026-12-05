# Tasks

## 1. Setup
- [x] 1.1 Create `anthropic.Anthropic()`; on `AuthenticationError` exit with a message suggesting `ant auth login` or `ANTHROPIC_API_KEY`
- [x] 1.2 Verify `data/input.csv` exists; tell user to run `python prepare.py` if not
- [x] 1.3 CLI args: `--iterations`, `--repeats`, `--min-gain`, `--model`, `--publish`

## 2. Evaluation wrapper
- [x] 2.1 Run `python evaluate.py` as a subprocess and parse Runtime/Correct/Rows
- [x] 2.2 Repeat `--repeats` times, take median runtime, require all correct
- [x] 2.3 Measure the baseline and record a `BASELINE` row at the start of each run

## 3. Agent iteration
- [x] 3.1 Build prompt from `research.md`, current `program.py`, recent `results.tsv`
- [x] 3.2 Call Claude (`claude-opus-5-5`, streaming); check `stop_reason`; extract hypothesis line and fenced python block
- [x] 3.3 Validate: parses with `ast`, defines `run`, non-empty
- [x] 3.4 Write candidate, evaluate, apply acceptance rule, revert on reject/error
- [x] 3.5 Append result row to `results.tsv`

## 4. Publishing (optional `--publish`)
- [x] 4.1 Create `autoresearch/experiment-<NNN>` from `main`
- [x] 4.2 Commit only `program.py` with the required message
- [x] 4.3 Push and open PR via `gh` with the required description sections
- [x] 4.4 Return to `main` afterwards

## 5. Validation
- [ ] 5.1 Dry run with 1 iteration; confirm `program.py` restored on reject
- [ ] 5.2 Confirm `evaluate.py`, `prepare.py`, `research.md` unchanged after a run
- [ ] 5.3 `openspec validate add-research-agent --strict`
