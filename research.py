"""AutoResearch loop: Claude proposes optimizations to program.py.

Each iteration:
  1. Send research.md, the current program.py and recent history to Claude.
  2. Claude replies with ONE hypothesis and a full replacement program.py.
  3. Run evaluate.py (several times) and take the median runtime.
  4. ACCEPT if correct and faster than the best, otherwise restore program.py.
  5. Append the result to results.tsv (and optionally open a PR).

Credentials: run `ant auth login`, or set ANTHROPIC_API_KEY. Never hard-code a key.

Usage:
  python research.py --iterations 5
  python research.py --iterations 5 --publish
"""

import argparse
import ast
import csv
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

DEFAULT_MODEL = "claude-opus-5-5"
HISTORY_ROWS = 20
RESULT_COLUMNS = [
    "experiment",
    "timestamp",
    "hypothesis",
    "runtime",
    "best_runtime",
    "correct",
    "decision",
]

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

The code must define `run(input_path)` and return a DataFrame with columns
["city", "amount"] whose values match the reference exactly (DataFrame.equals),
including the float64 dtype. Do not reuse a hypothesis that history shows was
already tried and rejected unless you change it meaningfully.
"""


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------

def run_evaluator():
    """Run evaluate.py in a fresh process and parse its three output lines."""
    proc = subprocess.run(
        [sys.executable, "evaluate.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=900,
    )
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


def next_experiment_number(history):
    numbers = [int(r["experiment"]) for r in history if r["experiment"].isdigit()]
    return max(numbers, default=0) + 1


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
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise ValueError(f"code does not parse: {e.msg} (line {e.lineno})")

    has_run = any(
        isinstance(node, ast.FunctionDef) and node.name == "run"
        for node in tree.body
    )
    if not has_run:
        raise ValueError("code does not define run(input_path)")

    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    if "evaluate" in imported:
        raise ValueError("code imports evaluate.py (not allowed)")


# ---------------------------------------------------------------------------
# Git publishing (optional)
# ---------------------------------------------------------------------------

def git(*args):
    subprocess.run(["git", *args], cwd=ROOT, check=True)


def publish(number, hypothesis, previous, new):
    tag = f"{number:03d}"
    branch = f"autoresearch/experiment-{tag}"
    best_source = PROGRAM_FILE.read_text(encoding="utf-8")
    improvement = (previous - new) / previous * 100

    body = f"""### Objective
{hypothesis}

### Change
Updated `program.py` to test the hypothesis above.

### Benchmark
```text
Previous runtime: {previous:.4f} seconds
New runtime:      {new:.4f} seconds
Improvement:      {improvement:.2f}%
Correctness:      True
```

### Result
Improved the current best result.

### Validation
```bash
python evaluate.py
```
Median runtime {new:.4f} seconds, `Correct : True`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
"""

    git("checkout", "-b", branch, "main")
    git("add", "program.py")
    git("commit", "-m", f"perf: optimize pandas processing - experiment {tag}")
    git("push", "-u", "origin", branch)
    subprocess.run(
        ["gh", "pr", "create", "--base", "main", "--head", branch,
         "--title", f"AutoResearch: Pandas optimization experiment {tag}",
         "--body", body],
        cwd=ROOT,
        check=True,
    )
    git("checkout", "main")
    # Keep building on the best version even though main has not merged it yet.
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
                        help="branch, commit, push and open a PR for accepted experiments")
    args = parser.parse_args()

    if not INPUT_FILE.exists():
        sys.exit("data/input.csv not found. Run: python prepare.py")

    client = anthropic.Anthropic()

    print("Measuring baseline ...")
    best_runtime, correct, error = measure(args.repeats)
    if best_runtime is None or not correct:
        sys.exit(f"Current program.py fails evaluation: {error}")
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

    for _ in range(args.iterations):
        history = read_history()
        number = next_experiment_number(history)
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
            sys.exit("Claude authentication failed. Run `ant auth login` "
                     "or set ANTHROPIC_API_KEY.")
        except (anthropic.APIError, ValueError) as e:
            row["hypothesis"] = f"invalid response: {e}"
            append_history(row)
            print(f"ERROR: {e}")
            continue

        row["hypothesis"] = hypothesis
        print(f"Hypothesis: {hypothesis}")

        PROGRAM_FILE.write_text(code, encoding="utf-8")
        runtime, correct, error = measure(args.repeats)
        row["correct"] = correct
        row["runtime"] = f"{runtime:.4f}" if runtime is not None else ""

        target = best_runtime * (1 - args.min_gain / 100)
        if runtime is not None and correct and runtime < target:
            previous = best_runtime
            best_runtime, best_source = runtime, code
            row["decision"] = "ACCEPT"
            print(f"ACCEPT: {previous:.4f} s -> {runtime:.4f} s")
            append_history(row)
            if args.publish:
                publish(number, hypothesis, previous, runtime)
        else:
            PROGRAM_FILE.write_text(best_source, encoding="utf-8")
            row["decision"] = "REJECT" if runtime is not None else "ERROR"
            reason = error or f"{runtime:.4f} s is not faster than {target:.4f} s"
            print(f"{row['decision']}: {reason}")
            append_history(row)

    print(f"\nBest runtime: {best_runtime:.4f} s")


if __name__ == "__main__":
    main()
