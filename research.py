"""AutoResearch loop: Claude proposes optimizations to program.py.

Fully automatic run:
  1. Setup checks: dataset (created if missing), Claude credentials and,
     with --publish, a clean `main`, `gh` login and the `origin` remote.
  2. Baseline: time the current program.py.
  3. For each experiment:
       a. Claude replies with ONE hypothesis and a full replacement program.py.
       b. Guardrails check the code (allowed imports, no file/system access).
       c. evaluate.py runs several times without secrets in its environment.
       d. ACCEPT if correct and faster than the best, otherwise restore program.py.
       e. Protected files are checked for tampering.
       f. The result is appended to results.tsv.
       g. With --publish: branch, commit, push and open a PR for each ACCEPT.
  4. Summary of accepted experiments and PR links.

Credentials: set ANTHROPIC_API_KEY (or run `ant auth login`). Never hard-code a key.

Usage:
  python research.py --iterations 5
  python research.py --iterations 5 --publish
"""

import argparse
import ast
import csv
import hashlib
import os
import re
import statistics
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import anthropic


ROOT = Path(__file__).resolve().parent
PROGRAM_FILE = ROOT / "program.py"
RESEARCH_FILE = ROOT / "research.md"
INPUT_FILE = ROOT / "data" / "input.csv"
RESULTS_FILE = ROOT / "results.tsv"

# Files the experiment must never change (checked after every experiment).
PROTECTED_FILES = [
    ROOT / "evaluate.py",
    ROOT / "prepare.py",
    ROOT / "research.md",
    ROOT / "research.py",
    INPUT_FILE,
]

DEFAULT_MODEL = "claude-opus-5-5"
HISTORY_ROWS = 20
BRANCH_PREFIX = "autoresearch/experiment-"
RESULT_COLUMNS = [
    "experiment",
    "timestamp",
    "hypothesis",
    "runtime",
    "best_runtime",
    "correct",
    "decision",
]

# --- Guardrail rules for generated code -----------------------------------
ALLOWED_IMPORTS = {"pandas", "numpy", "pyarrow", "typing", "__future__"}
BLOCKED_NAMES = {
    "open", "eval", "exec", "compile", "__import__", "input", "breakpoint",
    "globals", "locals", "vars", "memoryview",
}
BLOCKED_ATTRIBUTES = {
    # pandas writers
    "to_csv", "to_pickle", "to_parquet", "to_feather", "to_hdf", "to_sql",
    "to_json", "to_excel", "to_html", "to_xml", "to_stata", "to_orc",
    "to_clipboard", "to_latex", "to_markdown",
    # numpy writers / raw file access
    "save", "savez", "savez_compressed", "savetxt", "tofile", "memmap",
    # pyarrow file systems
    "fs",
}
# Environment variables that the evaluator (and so generated code) must not see.
SECRET_ENV_PATTERN = re.compile(
    r"(KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL|^ANTHROPIC_|^GH_|^GITHUB_|^AWS_|^AZURE_|^GOOGLE_)",
    re.IGNORECASE,
)
# Folders ignored when checking whether the experiment created new files.
IGNORED_DIRS = {".git", "__pycache__", ".venv", "venv", "openspec"}

OUTPUT_RULES = """
## How to answer in this session

You cannot run commands or edit files here. A script runs `evaluate.py`, applies
the acceptance rule, reverts rejected changes and handles git for you. Your only
job is to propose the next experiment.

Reply in exactly this format and nothing else:

HYPOTHESIS: <one line describing the single optimization being tested>

```python
<the complete new contents of program.py>
```

Rules for the code:
- It must define `run(input_path)` and read the data from `input_path`.
- It must return a DataFrame with columns ["city", "amount"] whose values match
  the reference exactly (DataFrame.equals), including the float64 dtype.
- Only import pandas, numpy or pyarrow. Do not use open(), os, subprocess,
  eval/exec, or write any file. Code that does is rejected automatically.
- Do not reuse a hypothesis that history shows was already tried and rejected
  unless you change it meaningfully.
"""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def git(*args, capture=False):
    result = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    )
    return result.stdout.strip() if capture else None


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def protected_hashes():
    return {p: sha256(p) for p in PROTECTED_FILES}


def project_files():
    files = set()
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS]
        for name in filenames:
            files.add(Path(dirpath, name).relative_to(ROOT).as_posix())
    return files


def safe_env():
    """A copy of the environment without API keys, tokens or passwords."""
    return {k: v for k, v in os.environ.items() if not SECRET_ENV_PATTERN.search(k)}


# ---------------------------------------------------------------------------
# Setup checks
# ---------------------------------------------------------------------------

def ensure_dataset():
    if INPUT_FILE.exists():
        return
    print("data/input.csv not found, creating it with prepare.py ...")
    subprocess.run([sys.executable, "prepare.py"], cwd=ROOT, check=True)


def check_claude(client, model):
    try:
        client.models.retrieve(model)  # free call: checks credentials and model id
    except anthropic.AuthenticationError:
        sys.exit("Claude authentication failed. Set ANTHROPIC_API_KEY "
                 "(or run `ant auth login`).")
    except anthropic.NotFoundError:
        sys.exit(f"Model '{model}' not found. Check --model.")
    except anthropic.APIConnectionError:
        sys.exit("Cannot reach the Claude API. Check your internet connection.")


def check_publish_ready(base):
    try:
        git("remote", "get-url", "origin", capture=True)
    except subprocess.CalledProcessError:
        sys.exit("--publish needs a git remote named 'origin'.")

    gh = subprocess.run(["gh", "auth", "status"], cwd=ROOT, capture_output=True)
    if gh.returncode != 0:
        sys.exit("--publish needs the GitHub CLI logged in. Run: gh auth login")

    branch = git("rev-parse", "--abbrev-ref", "HEAD", capture=True)
    if branch != base:
        sys.exit(f"--publish must start on '{base}' (currently on '{branch}'). "
                 f"Run: git checkout {base}")

    if git("status", "--porcelain", "--untracked-files=no", capture=True):
        sys.exit("--publish needs a clean working tree. "
                 "Commit or stash your changes first.")

    print(f"Pulling latest '{base}' ...")
    git("pull", "--ff-only", "origin", base)


def used_experiment_numbers():
    """Experiment numbers already used by branches on GitHub or on this machine."""
    output = ""
    for args in (("ls-remote", "--heads", "origin", f"{BRANCH_PREFIX}*"),
                 ("branch", "--list", f"{BRANCH_PREFIX}*")):
        try:
            output += git(*args, capture=True) + "\n"
        except subprocess.CalledProcessError:
            pass
    return {int(n) for n in re.findall(re.escape(BRANCH_PREFIX) + r"(\d+)", output)}


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------

def run_evaluator():
    """Run evaluate.py in a fresh process without secrets; parse its output."""
    try:
        proc = subprocess.run(
            [sys.executable, "evaluate.py"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=900,
            env=safe_env(),
        )
    except subprocess.TimeoutExpired:
        return None, False, "evaluate.py timed out after 900 seconds"

    runtime = re.search(r"Runtime\s*:\s*([\d.]+)", proc.stdout)
    correct = re.search(r"Correct\s*:\s*(True|False)", proc.stdout)

    if proc.returncode != 0 or not runtime or not correct:
        error = (proc.stderr or proc.stdout).strip().splitlines()
        return None, False, error[-1] if error else "evaluate.py failed"

    return float(runtime.group(1)), correct.group(1) == "True", ""


def measure(repeats):
    """Return (median runtime, all runs correct, error message)."""
    runtimes = []
    for _ in range(repeats):
        runtime, correct, error = run_evaluator()
        if runtime is None:
            return None, False, error
        if not correct:
            return runtime, False, "Correct : False"
        runtimes.append(runtime)
    return statistics.median(runtimes), True, ""


# ---------------------------------------------------------------------------
# History (results.tsv)
# ---------------------------------------------------------------------------

def read_history():
    if not RESULTS_FILE.exists():
        return []
    with RESULTS_FILE.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def append_history(row):
    new_file = not RESULTS_FILE.exists()
    with RESULTS_FILE.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=RESULT_COLUMNS, delimiter="\t")
        if new_file:
            writer.writeheader()
        writer.writerow(row)


def next_experiment_number(history, taken):
    numbers = {int(r["experiment"]) for r in history if r["experiment"].isdigit()}
    return max(numbers | taken, default=0) + 1


def format_history(history):
    rows = [r for r in history if r["decision"] != "BASELINE"][-HISTORY_ROWS:]
    if not rows:
        return "No experiments yet."
    lines = ["experiment | decision | runtime | correct | hypothesis"]
    for r in rows:
        lines.append(
            f"{r['experiment']} | {r['decision']} | {r['runtime']} | "
            f"{r['correct']} | {r['hypothesis']}"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Claude
# ---------------------------------------------------------------------------

def ask_claude(client, model, program_source, best_runtime, history):
    """Return (hypothesis, code) or raise ValueError with a reason."""
    system = RESEARCH_FILE.read_text(encoding="utf-8") + "\n" + OUTPUT_RULES
    prompt = (
        f"Current best runtime: {best_runtime:.4f} seconds\n\n"
        f"Previous experiments:\n{format_history(history)}\n\n"
        f"Current program.py:\n```python\n{program_source}\n```\n\n"
        "Propose the next experiment."
    )

    with client.beta.messages.stream(
        model=model,
        max_tokens=64000,
        thinking={"type": "adaptive"},
        output_config={"effort": "high"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # retry on a fallback model if this one declines
        system=system,
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        message = stream.get_final_message()

    if message.stop_reason == "refusal":
        raise ValueError("model declined the request")
    if message.stop_reason == "max_tokens":
        raise ValueError("response was cut off (max_tokens)")

    text = "".join(b.text for b in message.content if b.type == "text")
    return parse_response(text)


def parse_response(text):
    hypothesis = re.search(r"HYPOTHESIS:\s*(.+)", text)
    blocks = re.findall(r"```python\s*\n(.*?)```", text, re.DOTALL)

    if not blocks:
        raise ValueError("no ```python block in response")
    if len(blocks) > 1:
        raise ValueError("more than one code block in response")

    code = blocks[0].strip() + "\n"
    validate_code(code)

    summary = hypothesis.group(1).strip() if hypothesis else "(no hypothesis given)"
    return summary.replace("\t", " "), code


def validate_code(code):
    """Guardrails: raise ValueError if the generated code is not allowed."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise ValueError(f"code does not parse: {e.msg} (line {e.lineno})")

    # Must define run(input_path) and actually use the input path.
    run_func = next(
        (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run"),
        None,
    )
    if run_func is None or not run_func.args.args:
        raise ValueError("code does not define run(input_path)")
    path_arg = run_func.args.args[0].arg
    uses_path = any(
        isinstance(n, ast.Name) and n.id == path_arg for n in ast.walk(run_func)
    )
    if not uses_path:
        raise ValueError(f"run() never uses '{path_arg}' (hard-coded result?)")

    for node in ast.walk(tree):
        # Only allowed imports.
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [node.module or ""]
        else:
            modules = []
        for module in modules:
            if module.split(".")[0] not in ALLOWED_IMPORTS:
                raise ValueError(f"import of '{module}' is not allowed")

        # No dangerous built-ins or dunder tricks.
        if isinstance(node, ast.Name):
            if node.id in BLOCKED_NAMES or (
                node.id.startswith("__") and node.id != "__name__"
            ):
                raise ValueError(f"use of '{node.id}' is not allowed")

        # No file writing or dunder attribute access.
        if isinstance(node, ast.Attribute):
            if node.attr in BLOCKED_ATTRIBUTES or node.attr.startswith("write"):
                raise ValueError(f"use of '.{node.attr}' is not allowed")
            if node.attr.startswith("__"):
                raise ValueError(f"use of '.{node.attr}' is not allowed")


# ---------------------------------------------------------------------------
# Git publishing
# ---------------------------------------------------------------------------

def publish(number, hypothesis, previous, new, baseline, base, model):
    """Branch, commit, push and open a PR. Return the PR URL or raise."""
    tag = f"{number:03d}"
    branch = f"{BRANCH_PREFIX}{tag}"
    improvement = (previous - new) / previous * 100
    total = (baseline - new) / baseline * 100

    body = f"""### Objective
{hypothesis}

### Change
Updated `program.py` to test the hypothesis above.

> This branch builds on all earlier accepted experiments from this run.
> If earlier experiment PRs are still open, merge only the latest one and
> close the others: it already contains their changes.

### Benchmark
```text
Previous runtime: {previous:.4f} seconds
New runtime:      {new:.4f} seconds
Improvement:      {improvement:.2f}%   (vs. run baseline {baseline:.4f} s: {total:.2f}%)
Correctness:      True
```

### Result
Improved the current best result.

### Validation
```bash
python evaluate.py
```
Median of repeated runs: {new:.4f} seconds, `Correct : True`.

---
Generated automatically by `research.py` using Claude (`{model}`).
"""

    best_source = PROGRAM_FILE.read_text(encoding="utf-8")
    try:
        git("checkout", "-b", branch, base)
        git("add", "program.py")
        git("commit", "-m", f"perf: optimize pandas processing - experiment {tag}")
        git("push", "-u", "origin", branch)
        pr = subprocess.run(
            ["gh", "pr", "create", "--base", base, "--head", branch,
             "--title", f"AutoResearch: Pandas optimization experiment {tag}",
             "--body", body],
            cwd=ROOT, check=True, capture_output=True, text=True,
        )
        return pr.stdout.strip().splitlines()[-1]
    finally:
        # Always return to the base branch and keep building on the best code.
        subprocess.run(["git", "checkout", "-f", base], cwd=ROOT, capture_output=True)
        PROGRAM_FILE.write_text(best_source, encoding="utf-8")


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Claude AutoResearch loop")
    parser.add_argument("--iterations", type=int, default=1)
    parser.add_argument("--repeats", type=int, default=3,
                        help="evaluator runs per candidate (median is used)")
    parser.add_argument("--min-gain", type=float, default=0.0,
                        help="minimum improvement in percent to accept")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--publish", action="store_true",
                        help="branch, commit, push and open a PR for each accepted experiment")
    parser.add_argument("--base", default="main",
                        help="branch that experiment branches start from (default: main)")
    args = parser.parse_args()

    # ---- 1. Setup checks ----
    ensure_dataset()
    client = anthropic.Anthropic()
    check_claude(client, args.model)
    taken_numbers = set()
    if args.publish:
        check_publish_ready(args.base)
        taken_numbers = used_experiment_numbers()

    original_hashes = protected_hashes()

    # ---- 2. Baseline ----
    print("Measuring baseline ...")
    best_runtime, correct, error = measure(args.repeats)
    if best_runtime is None or not correct:
        sys.exit(f"Current program.py fails evaluation: {error}")
    baseline = best_runtime
    best_source = PROGRAM_FILE.read_text(encoding="utf-8")
    append_history({
        "experiment": "-",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "hypothesis": "baseline",
        "runtime": f"{best_runtime:.4f}",
        "best_runtime": f"{best_runtime:.4f}",
        "correct": True,
        "decision": "BASELINE",
    })
    print(f"Baseline: {best_runtime:.4f} s")

    accepted, pr_links = [], []

    # ---- 3. Experiments ----
    for _ in range(args.iterations):
        history = read_history()
        number = next_experiment_number(history, taken_numbers)
        taken_numbers.add(number)
        print(f"\n=== Experiment {number:03d} ===")

        row = {
            "experiment": f"{number:03d}",
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "hypothesis": "",
            "runtime": "",
            "best_runtime": f"{best_runtime:.4f}",
            "correct": False,
            "decision": "ERROR",
        }

        try:
            hypothesis, code = ask_claude(
                client, args.model, best_source, best_runtime, history
            )
        except anthropic.AuthenticationError:
            sys.exit("Claude authentication failed. Set ANTHROPIC_API_KEY "
                     "(or run `ant auth login`).")
        except (anthropic.APIError, ValueError) as e:
            row["hypothesis"] = f"rejected before running: {e}"
            append_history(row)
            print(f"ERROR: {e}")
            continue

        row["hypothesis"] = hypothesis
        print(f"Hypothesis: {hypothesis}")

        files_before = project_files()
        PROGRAM_FILE.write_text(code, encoding="utf-8")
        runtime, correct, error = measure(args.repeats)

        # Tamper checks.
        if protected_hashes() != original_hashes:
            PROGRAM_FILE.write_text(best_source, encoding="utf-8")
            row["decision"] = "ERROR"
            row["hypothesis"] += " [protected file changed]"
            append_history(row)
            sys.exit("STOPPED: a protected file (evaluate.py, prepare.py, research.md, "
                     "research.py or data/input.csv) changed during the experiment. "
                     "Check it with `git diff` and regenerate the data if needed.")
        new_files = project_files() - files_before
        if new_files:
            correct = False
            error = f"experiment created files: {', '.join(sorted(new_files))}"

        row["correct"] = correct
        row["runtime"] = f"{runtime:.4f}" if runtime is not None else ""

        target = best_runtime * (1 - args.min_gain / 100)
        if runtime is not None and correct and runtime < target:
            previous = best_runtime
            best_runtime, best_source = runtime, code
            row["decision"] = "ACCEPT"
            append_history(row)
            accepted.append(number)
            print(f"ACCEPT: {previous:.4f} s -> {runtime:.4f} s")
            if args.publish:
                try:
                    url = publish(number, hypothesis, previous, runtime,
                                  baseline, args.base, args.model)
                    pr_links.append(url)
                    print(f"PR opened: {url}")
                except subprocess.CalledProcessError as e:
                    detail = (e.stderr or "").strip().splitlines()
                    print(f"PUBLISH FAILED (experiment kept locally): "
                          f"{detail[-1] if detail else e}")
        else:
            PROGRAM_FILE.write_text(best_source, encoding="utf-8")
            row["decision"] = "REJECT" if runtime is not None else "ERROR"
            reason = error or f"{runtime:.4f} s is not faster than {target:.4f} s"
            print(f"{row['decision']}: {reason}")
            append_history(row)

    # ---- 4. Summary ----
    print("\n=== Summary ===")
    print(f"Baseline: {baseline:.4f} s   Best: {best_runtime:.4f} s   "
          f"Accepted: {len(accepted)} of {args.iterations}")
    for url in pr_links:
        print(f"  PR: {url}")

    if args.publish:
        # Leave the base branch clean; the improvements live in the PRs.
        git("checkout", "--", "program.py")
        if pr_links:
            print("Merge the latest PR, then run `git pull` before the next run.")
    elif accepted:
        print("program.py now holds the best version (not committed).")


if __name__ == "__main__":
    main()
