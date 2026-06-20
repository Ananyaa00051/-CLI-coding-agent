"""
FR-6: Memory.

Tracks every tool call made during a run (action_log), separately tracks
the subset that failed (errors_seen, which is what FR-7's recovery loop
implicitly leans on), and records which task-level goals were marked done.

This is run-scoped (lives in memory for one `AgentLoop.run()` call) and is
optionally persisted to disk via `save()` so you can inspect what the agent
actually did after the fact — useful for the success-metric tracking called
out in the PRD (iterations used, errors hit, etc.).
"""

import json
import time


class Memory:
    def __init__(self):
        self.action_log: list[dict] = []
        self.errors_seen: list[dict] = []
        self.completed_tasks: list[str] = []

    def log_action(self, tool_name: str, tool_input: dict, result) -> None:
        entry = {
            "timestamp": time.time(),
            "tool": tool_name,
            "input": tool_input,
            "result": result,
        }
        self.action_log.append(entry)
        if isinstance(result, dict) and not result.get("success", True):
            self.errors_seen.append(entry)

    def mark_complete(self, task_description: str) -> None:
        self.completed_tasks.append(task_description)

    def summary(self) -> dict:
        tool_counts: dict[str, int] = {}
        for entry in self.action_log:
            tool_counts[entry["tool"]] = tool_counts.get(entry["tool"], 0) + 1

        return {
            "total_actions": len(self.action_log),
            "tool_usage": tool_counts,
            "errors_encountered": len(self.errors_seen),
            "completed_tasks": self.completed_tasks,
        }

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "action_log": self.action_log,
                    "errors_seen": self.errors_seen,
                    "completed_tasks": self.completed_tasks,
                },
                f,
                indent=2,
                default=str,
            )
