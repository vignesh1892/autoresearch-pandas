# Tasks

## 1. Setup
- [ ] 1.1 Read `GEMINI_API_KEY` from env; exit with a clear message if missing
- [ ] 1.2 Verify `data/input.csv` exists; tell user to run `python prepare.py` if not
- [ ] 1.3 CLI args: `--iterations`, `--repeats`, `--min-gain`, `--model`, `--publish`

## 2. Evaluation wrapper
- [ ] 2.1 Run `python evaluate.py` as a subprocess and parse Runtime/Correct/Rows
- [ ] 2.2 Repeat `--repeats` times, take median runtime, require all correct
- [ ] 2.3 Record a `BASELINE` row in `results.tsv` on first run

## 3. Agent iteration
- [ ] 3.1 Build prompt from `research.md`, current `program.py`, recent `results.tsv`
- [ ] 3.2 Call Gemini; extract hypothesis line and fenced python block
- [ ] 3.3 Validate: parses with `ast`, defines `run`, non-empty
- [ ] 3.4 Write candidate, evaluate, apply acceptance rule, revert on reject/error
- [ ] 3.5 Append result row to `results.tsv`

## 4. Publishing (optional `--publish`)
- [ ] 4.1 Create `autoresearch/experiment-<NNN>` from `main`
- [ ] 4.2 Commit only `program.py` with the required message
- [ ] 4.3 Push and open PR via `gh` with the required description sections
- [ ] 4.4 Return to `main` afterwards

## 5. Validation
- [ ] 5.1 Dry run with 1 iteration; confirm `program.py` restored on reject
- [ ] 5.2 Confirm `evaluate.py`, `prepare.py`, `research.md` unchanged after a run
- [ ] 5.3 `openspec validate add-research-agent --strict`
