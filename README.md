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

The project uses [uv](https://docs.astral.sh/uv/). Python and package versions
come from `.python-version`, `pyproject.toml` and `uv.lock`.

```bash
# 0. Install uv once per machine (Windows; see the uv docs for macOS / Linux)
winget install --id=astral-sh.uv -e

# 1. Create .venv and install the locked dependencies (downloads Python 3.12 if needed)
uv sync

# 2. Generate the benchmark dataset (~5M rows, written to data/input.csv)
uv run python prepare.py

# 3. Measure the current implementation
uv run python evaluate.py
```

`uv run` uses `.venv` automatically, so there is nothing to activate.
If uv fails with `invalid peer certificate: UnknownIssuer` (a network that
inspects HTTPS), have it use the Windows certificate store:
`[Environment]::SetEnvironmentVariable("UV_SYSTEM_CERTS", "true", "User")`.

`requirement.txt` is kept for anyone using plain pip (`pip install -r requirement.txt`).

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
3. Run `uv run python evaluate.py`.
4. **Accept** if `Correct : True` and the runtime is below the current best. Otherwise **revert**.

### Automated with Claude
`research.py` runs the loop with Claude through the Anthropic API
(`anthropic` Python SDK, default model `claude-opus-5-5`). Design:
[openspec/changes/add-research-agent](openspec/changes/add-research-agent/proposal.md).

**One-time setup per machine**

```powershell
uv sync
[Environment]::SetEnvironmentVariable("ANTHROPIC_API_KEY", "sk-ant-...", "User")  # or: ant auth login
gh auth login
gh auth setup-git
```

**Fully automatic run, through to the pull requests**

```powershell
git checkout main
uv run python research.py --iterations 5 --publish
```

Without `--publish`, the run only changes `program.py` locally. Nothing is committed or pushed.

| Option | Default | Meaning |
|--------|---------|---------|
| `--iterations` | 1 | Number of experiments to run |
| `--repeats` | 3 | Evaluator runs per candidate; the median runtime is used |
| `--min-gain` | 0 | Minimum improvement (%) required to accept |
| `--model` | `claude-opus-5-5` | Claude model to use |
| `--publish` | off | For each accepted experiment: branch, commit, push, open a PR |
| `--base` | `main` | Branch that experiment branches start from |

**What a run does**

```text
setup checks ─▶ baseline ─▶ experiment 1..N ─▶ summary (best time, PR links)
```

1. **Setup checks.** Creates `data/input.csv` if it's missing, and checks the Claude credentials with a free API call. With `--publish`, it also checks for a clean `main`, `gh` login and the `origin` remote, then runs `git pull`.
2. **Baseline.** Times the current `program.py`.
3. **Each experiment.**
   1. Claude gets `research.md`, the best `program.py` so far and recent history. It replies with one hypothesis and a complete new `program.py`.
   2. The guardrails check the code (see below).
   3. `evaluate.py` runs `--repeats` times. The change is kept if every run is correct and the median is faster. Otherwise `program.py` is restored.
   4. The result is appended to `results.tsv`.
   5. With `--publish`, an accepted experiment gets branch `autoresearch/experiment-NNN`, a commit, a push and a PR, and the run returns to `main`. Numbers already used on GitHub or on this machine are skipped. If publishing fails, the run logs it and continues.
4. **Summary.** Prints the baseline, the best time and the PR links. With `--publish`, `main` is left clean.

**PRs are cumulative.** Each experiment builds on the previous accepted ones, so each PR contains all improvements made so far in that run. Merge the latest PR and close the earlier ones, then run `git pull` before the next run.

**Guardrails.** The generated code runs on your machine, so the script:

- allows only `pandas`, `numpy` and `pyarrow` imports;
- blocks `open`, `eval`, `exec` and `__import__`, attribute names starting with `__`, and file writers such as `to_csv`, `np.save` and `write_*`;
- rejects code that never uses `input_path`, since that suggests a hard-coded result;
- runs `evaluate.py` without API keys, tokens or passwords in its environment;
- stops the whole run if `evaluate.py`, `prepare.py`, `research.md`, `research.py` or `data/input.csv` change;
- rejects an experiment that creates new files.

If Claude declines a request, the API retries it on a fallback model
(`fallbacks: "default"`). Each experiment is one paid API request.

### Run in GitHub Actions (no API key)

[.github/workflows/autoresearch.yml](.github/workflows/autoresearch.yml) runs
`research.py` on demand only: Actions → AutoResearch → **Run workflow**, where you
choose the number of iterations and whether to publish PRs. There is no schedule. It signs in
to Claude with **Workload Identity Federation (WIF)**: GitHub proves the run comes
from this repo's `main` branch, and Anthropic issues a short-lived token. No API key is
stored in GitHub or anywhere else.

**One-time setup**

1. **Claude Console** (needs an organization admin): open
   [Workload identity](https://platform.claude.com/keys/workload-identity), click
   **Connect workload**, and choose **GitHub Actions**. The wizard creates the issuer,
   the service account and the federation rule. Use:
   - Subject: `repo:vignesh1892/autoresearch-pandas:ref:refs/heads/main`. Exact match, so other branches, pull requests and forks can't use it.
   - Audience: `https://api.anthropic.com`
   - Scope: `workspace:inference`. That's enough for calling Claude.
   - Note the **rule ID** (`fdrl_...`) and your **organization ID**.
2. **GitHub repo → Settings → Secrets and variables → Actions → Variables**: add
   `ANTHROPIC_FEDERATION_RULE_ID` and `ANTHROPIC_ORGANIZATION_ID`. These are
   variables, not secrets, because they aren't sensitive. Add `ANTHROPIC_WORKSPACE_ID` only
   if the rule covers more than one workspace.
3. **GitHub repo → Settings → Actions → General → Workflow permissions**: turn on
   **Allow GitHub Actions to create and approve pull requests**.
4. **Do not** add an `ANTHROPIC_API_KEY` secret. If it's set, it overrides WIF.

**First run:** go to **Actions → AutoResearch → Run workflow**, set iterations to 1, and
turn publish off. The Console wizard waits 15 minutes for a first successful
sign-in, so start this run soon after step 1.

**How it works inside the job**

- The job requests a GitHub ID token for `https://api.anthropic.com` and writes it to a
  file. The SDK swaps it for an Anthropic token automatically.
- GitHub tokens last about 5 minutes and can be used only once, so a background loop writes a
  fresh one every 2 minutes for the whole run.
- `data/input.csv` and `results.tsv` are cached between runs, so Claude keeps its
  history. `results.tsv` is also uploaded as a run artifact.
- The guardrails also apply here: the evaluator doesn't get the ID token or the
  GitHub token, and PRs are opened with the workflow's own `GITHUB_TOKEN`.

Timing on GitHub's shared runners is noisier than on a PC. If small "wins"
turn out to be noise, add `--min-gain 2` or `--repeats 5` in the workflow.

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

- [uv](https://docs.astral.sh/uv/) (installs Python 3.12 for you)
- Python 3.10–3.12 (numpy 1.26.4 has no wheels for 3.13+)
- pandas 2.2.3, numpy 1.26.4, anthropic (Claude API SDK)
- ~250 MB free disk space for `data/input.csv`
