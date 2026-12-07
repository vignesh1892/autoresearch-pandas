# Three ways to run AutoResearch

All three share the same idea: change **one file**, measure it, **keep it if it's better, undo it if not**, repeat.
The difference is **who runs the loop** and **who decides keep or undo**.

| | 1. Karpathy | 2. Ours (current) | 3. Hybrid (proposed) |
|---|---|---|---|
| Who runs the loop | The agent | `research.py` | `research.py` |
| Who writes the code | The agent | Claude (one reply) | Claude (with a few tries) |
| Who decides keep / undo | The agent | The script | The script |
| Can Claude see errors and fix them | Yes | No | Yes (up to ~5 tries) |
| Claude's access | Shell, files, git | None (text only) | 2–3 safe tools only |
| Runs | Forever, until stopped | `--iterations N` | `--iterations N` |
| Cost per experiment | Many requests | 1 request | A few requests |

---

## 1. Karpathy's setup: the agent runs everything

Source: https://github.com/karpathy/autoresearch

You open a coding agent (Claude Code or Codex) in the repo and say:
*"Have a look at program.md and let's kick off a new experiment."*

```text
                 program.md  (rules, written by the human)
                      │
                      ▼
        ┌──────── Coding agent ────────┐
        │  LOOP FOREVER:               │
        │   1. edit train.py           │
        │   2. git commit              │
        │   3. run training (5 min)    │
        │   4. read val_bpb            │
        │   5. log to results.tsv      │
        │   6. better? keep commit     │
        │      worse?  git reset       │
        └──────────────────────────────┘
```

- **Files:** `program.md` (instructions), `train.py` (the only file the agent edits), `prepare.py` (fixed data and scoring).
- **Metric:** `val_bpb`, lower is better. Every run gets the same 5 minutes.
- **Good:** smart. It debugs its own crashes and can investigate.
- **Watch out:** the agent grades its own work and has full shell access.

---

## 2. Our current setup: the script runs everything

You run:

```powershell
python research.py --iterations 3
```

```text
   research.py  (in charge)
        │
        ├─ baseline: run evaluate.py → best_runtime
        │
        └─ for each experiment:
              ├─ ① ask Claude ──▶ Claude replies: HYPOTHESIS + new program.py
              ├─ ② check the code (parses? defines run()? no "import evaluate"?)
              ├─ ③ write program.py, run evaluate.py ×3
              ├─ ④ correct AND faster?  ACCEPT : restore old code
              └─ ⑤ log to results.tsv
```

- **Claude's role:** writes one idea and one version of the code, and nothing else.
- **Good:** safe and cheap. The rules are enforced by code, so they can't be bypassed.
- **Watch out:** one shot. If the code fails, Claude only sees "REJECT" next time.

---

## 3. Proposed hybrid: Claude experiments, the script judges

You run the same command:

```powershell
python research.py --iterations 3
```

```text
   research.py  (in charge: baseline, final decision, git, results.tsv)
        │
        └─ for each experiment:
              │
              ├─ Claude works with limited tools (up to ~5 tries):
              │     ├─ test_candidate(code) → runtime / correct / error message
              │     ├─ read_history()       → results.tsv
              │     └─ submit(code, hypothesis)
              │
              ├─ script re-tests the submitted code ×3
              ├─ correct AND faster?  ACCEPT : restore old code
              └─ log to results.tsv
```

Example inside one experiment:

```text
Claude: test_candidate(float32 version)   → Correct: False (precision)
Claude: test_candidate(float64 + usecols) → Correct: True, 1.84 s
Claude: submit(float64 + usecols)
Script: re-test ×3 → 1.85 s < 2.31 s → ACCEPT
```

- **Good:** Claude learns from its own errors within the same experiment, the way Karpathy's agent does.
- **Good:** Claude still has no shell, no git and no file access, and the script makes the final decision.
- **Watch out:** a few requests per experiment instead of one, so cap the tries.

---

## Which to use

| Goal | Pick |
|---|---|
| Copy Karpathy closely, for a demo | 1. Karpathy (Claude Code + `research.md`) |
| Simplest, cheapest, strict rules | 2. Ours (current) |
| Smart and still safe | **3. Hybrid (recommended)** |

**Safety note for all three:** the generated `program.py` runs on your machine. Protect `evaluate.py`,
keep API keys out of the evaluator's environment, and limit imports to pandas and numpy.
