# Tasks

## 1. Setup
- [x] 1.1 Create `anthropic.Anthropic()`; on `AuthenticationError` exit with a message suggesting `ant auth login` or `ANTHROPIC_API_KEY`
- [x] 1.2 Create `data/input.csv` automatically with `prepare.py` if missing
- [x] 1.3 CLI args: `--iterations`, `--repeats`, `--min-gain`, `--model`, `--publish`, `--base`
- [x] 1.4 Free credentials check (`models.retrieve`) before the baseline
- [x] 1.5 With `--publish`: check `origin`, `gh auth status`, clean tree on base branch, `git pull --ff-only`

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
- [x] 4.4 Return to `main` afterwards (also on failure), leave `main` clean at the end
- [x] 4.5 Skip experiment numbers already used by remote or local branches
- [x] 4.6 Report publish failures and continue; cumulative-PR note in PR body

## 5. Guardrails
- [x] 5.1 Import allow-list, blocked built-ins, dunder and file-writer attributes
- [x] 5.2 Reject `run` that never uses its input path
- [x] 5.3 Evaluator runs with secrets removed from its environment
- [x] 5.4 Hash protected files; stop the run if any change
- [x] 5.5 Reject experiments that create new files

## 6. Validation
- [x] 6.1 Offline guardrail tests (allowed and blocked code samples)
- [x] 6.2 Local run with stubbed Claude: ACCEPT, REJECT (wrong), ERROR (blocked), REJECT (slower)
- [x] 6.3 Publish precheck refuses a non-base branch
- [ ] 6.4 First real run with Claude (`--iterations 1`)
- [ ] 6.5 First real `--publish` run from `main`
- [ ] 6.6 `openspec validate add-research-agent --strict`

## 7. GitHub Actions with Workload Identity Federation
- [x] 7.1 Workflow `.github/workflows/autoresearch.yml`: manual run only (no schedule), `--publish` on `main` only
- [x] 7.2 WIF sign-in: GitHub ID token (audience `https://api.anthropic.com`) written to `ANTHROPIC_IDENTITY_TOKEN_FILE`, refreshed every 2 minutes
- [x] 7.3 Cache `data/input.csv` and `results.tsv` between runs; upload `results.tsv` as an artifact
- [ ] 7.4 Console: create the GitHub Actions federation rule (exact subject `repo:vignesh1892/autoresearch-pandas:ref:refs/heads/main`, scope `workspace:inference`)
- [ ] 7.5 Repo: add variables, allow Actions to create PRs, run once with 1 iteration and publish off
