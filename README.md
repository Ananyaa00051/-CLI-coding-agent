# CodePilot AI 🤖

![Python](https://img.shields.io/badge/Python-3.11%2B-blue?logo=python)
![Gemini](https://img.shields.io/badge/Powered%20by-Gemini%202.5%20Flash-4285F4?logo=google)
![License](https://img.shields.io/badge/License-MIT-green)

An autonomous coding agent that reads source code, executes it, diagnoses runtime errors from tracebacks, and iteratively edits files until a task is complete — without a human in the loop for every step.

Built as a lightweight, from-scratch implementation of the agentic loop powering tools like Cursor's Agent Mode and Google's Jules: **Think → Choose Tool → Execute → Observe → Continue**, running on top of the **Google Gemini API's** native function-calling support.

---

## Why this exists

Chat-based AI assistants can *suggest* a fix, but they can't open your files, run your code, see the traceback, and try again. CodePilot closes that loop. You give it a task and a project directory; it plans the work, then autonomously reads files, writes fixes, executes Python, reads stderr, and retries — up to a configurable iteration budget — before reporting back with a plain-English summary of what it did.

---

## Architecture

```
                 ┌─────────┐
   User Task ──▶ │ Planner │  (objective + subtasks, FR-5)
                 └────┬────┘
                      ▼
              ┌───────────────┐
              │  Agent Loop   │◀────────────┐
              │ (Think/Act/   │             │
              │  Observe)     │   Tool result /
              └───────┬───────┘   stderr fed back
                      ▼                     │
              ┌───────────────┐             │
              │  Tool Layer   │─────────────┘
              │ read_file     │
              │ write_file    │
              │ execute_python│
              └───────┬───────┘
                      ▼
                  Codebase
                      │
                      ▼
            Final response + memory log
```

The loop terminates when the model responds with plain text (no further tool calls), or when `MAX_ITERATIONS` is hit — whichever comes first. Every tool call and its result is appended to `Memory`, which is how the agent "remembers" what it already tried within a run (FR-6) and how FR-7 error recovery works: a failed `execute_python` call returns `stderr` straight back into the conversation, so the next reasoning step sees the real traceback.

---

## File structure

```
codepilot-ai/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── main.py                     # CLI entry point
├── config.py                   # Central configuration
├── agent/
│   ├── loop.py                 # Core agentic loop with retry logic (FR-4)
│   ├── planner.py              # Pre-execution task planning (FR-5)
│   ├── memory.py               # Action log / error history (FR-6)
│   └── prompts.py              # System prompts
├── tools/
│   ├── base.py                 # Tool ABC + registry (Gemini schema support)
│   ├── read_file.py            # FR-1
│   ├── write_file.py           # FR-2
│   ├── execute_python.py       # FR-3, FR-7 (cross-platform via sys.executable)
│   └── security.py             # Path sandboxing + static risk checks (NFR-Security)
├── examples/
│   └── buggy_project/
│       └── buggy_calculator.py # Intentionally broken script for demoing the agent
└── tests/
    └── test_tools.py           # Unit tests for tools + sandbox escape protection
```

---

## Setup

```bash
git clone https://github.com/YOUR_USERNAME/codepilot-ai.git
cd codepilot-ai
python -m venv venv && source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env   # then paste your GEMINI_API_KEY
```

Get a free Gemini API key at **[aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey)** — no billing required.

Your `.env` should look like:
```env
GEMINI_API_KEY=AIzaSy...
```

---

## Usage

```bash
python main.py \
  --workspace ./examples/buggy_project \
  --task "Run buggy_calculator.py, find the bug, and fix it so it runs without errors."
```

**What happens:**
1. **Planner** asks Gemini to turn the task into an objective + ordered subtasks.
2. **Agent loop** starts: Gemini reads `buggy_calculator.py`, calls `execute_python`, sees the traceback in stderr, reasons about the root cause, calls `write_file` with the fix, re-runs it to verify, then replies in plain text — which ends the loop.
3. A run summary (iterations used, errors seen, files touched) is printed and saved to `memory_log.json`.

**Example output:**
```
[1/2] Planning...
  Objective: Fix all runtime errors in buggy_calculator.py
  1. Read buggy_calculator.py
  2. Execute to surface traceback
  3. Fix ZeroDivisionError in divide()
  4. Re-run to verify fix

[2/2] Running agent loop...

Status: complete (4 iteration(s) used)

--- Final response ---
The bug was an unguarded divide-by-zero on line 28...

--- Run summary ---
  Total tool calls: 4
  Tool usage: {'read_file': 1, 'execute_python': 2, 'write_file': 1}
  Errors encountered: 1
```

> **Free-tier note:** Gemini's free tier allows 5 requests/min. The agent automatically retries with exponential backoff if it hits this limit — no manual intervention needed.

---

## Run the tests

The unit tests cover the tool layer directly without touching the Gemini API:

```bash
python -m pytest tests/ -v
```

---

## Requirement → Code mapping

| Requirement | Implementation |
|---|---|
| FR-1 Read File | `tools/read_file.py` |
| FR-2 Write File | `tools/write_file.py` |
| FR-3 Execute Python | `tools/execute_python.py` |
| FR-4 Agentic Loop | `agent/loop.py` |
| FR-5 Task Planning | `agent/planner.py` |
| FR-6 Memory | `agent/memory.py` |
| FR-7 Error Recovery | stderr round-trip in `agent/loop.py`, surfaced via `execute_python` |
| NFR Security | `tools/security.py` — sandboxes file paths to workspace, blocks risky patterns before execution, subprocess timeout |
| Rate-limit resilience | Exponential backoff retry in `agent/loop.py` and `agent/planner.py` |

---

## Security notes

This is a **portfolio-grade sandbox, not a production sandbox**. `tools/security.py` does two things:
- Resolves every file path against the workspace root and rejects anything that escapes it (blocks `../../etc/passwd`-style traversal).
- Runs a static substring scan on code before execution to flag dangerous patterns (`os.system`, `subprocess`, `shutil.rmtree`, network calls, `eval`/`exec`) and refuses to run flagged code.

It does **not** provide OS-level isolation. The honest next step for real use is running `execute_python` inside a Docker container — a clear Phase 2 improvement.

---

## Future scope

- **Phase 2:** Docker sandbox for execution, LangGraph multi-agent orchestration
- **Phase 3:** Git integration, automated test generation, code review agent
- **Phase 4:** Local repo indexing, RAG over codebase, MCP server support
- **Phase 5:** VS Code extension, web UI, autonomous PRs

---

## License

MIT — see [LICENSE](LICENSE).
