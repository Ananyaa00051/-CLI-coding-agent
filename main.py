"""
CodePilot AI — CLI entry point.

Usage:
    python main.py --workspace ./examples/buggy_project \\
        --task "Run buggy_calculator.py, find the bug, and fix it so it runs without errors."
"""

import argparse
import os
import sys

from config import Config
from agent.planner import Planner
from agent.loop import AgentLoop
from tools.base import ToolRegistry
from tools.read_file import ReadFileTool
from tools.write_file import WriteFileTool
from tools.execute_python import ExecutePythonTool


def list_project_files(workspace_dir: str) -> list[str]:
    """Walk the workspace and return relative file paths, skipping junk dirs."""
    skip_dirs = {".git", "__pycache__", "venv", ".venv", "node_modules"}
    files = []
    for root, dirs, filenames in os.walk(workspace_dir):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for name in filenames:
            full = os.path.join(root, name)
            files.append(os.path.relpath(full, workspace_dir))
    return sorted(files)


def build_registry(workspace_dir: str) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(ReadFileTool(workspace_dir))
    registry.register(WriteFileTool(workspace_dir))
    registry.register(ExecutePythonTool(workspace_dir, timeout=Config.EXECUTION_TIMEOUT))
    return registry


def main():
    parser = argparse.ArgumentParser(description="CodePilot AI — autonomous coding agent")
    parser.add_argument("--workspace", required=True, help="Path to the project directory")
    parser.add_argument("--task", required=True, help="Natural-language description of the task")
    parser.add_argument(
        "--memory-out",
        default="memory_log.json",
        help="Where to save the run's memory log (default: memory_log.json)",
    )
    args = parser.parse_args()

    try:
        Config.validate()
    except EnvironmentError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    workspace_dir = os.path.abspath(args.workspace)
    if not os.path.isdir(workspace_dir):
        print(f"Error: workspace directory not found: {workspace_dir}", file=sys.stderr)
        sys.exit(1)

    registry = build_registry(workspace_dir)
    project_files = list_project_files(workspace_dir)

    print(f"Workspace: {workspace_dir}")
    print(f"Task: {args.task}\n")

    print("[1/2] Planning...")
    planner = Planner(api_key=Config.API_KEY, model=Config.MODEL)
    plan = planner.create_plan(args.task, project_files)
    print(f"  Objective: {plan.get('objective')}")
    for i, subtask in enumerate(plan.get("subtasks", []), 1):
        print(f"  {i}. {subtask}")
    print()

    print("[2/2] Running agent loop...")
    agent = AgentLoop(
        api_key=Config.API_KEY,
        model=Config.MODEL,
        tool_registry=registry,
        max_iterations=Config.MAX_ITERATIONS,
        max_tokens=Config.MAX_TOKENS,
    )
    result = agent.run(args.task, plan)

    print(f"\nStatus: {result['status']} ({result['iterations']} iteration(s) used)")
    print("\n--- Final response ---")
    print(result.get("final_response", "(no response)"))

    print("\n--- Run summary ---")
    summary = result["memory"]
    print(f"  Total tool calls: {summary['total_actions']}")
    print(f"  Tool usage: {summary['tool_usage']}")
    print(f"  Errors encountered: {summary['errors_encountered']}")

    agent.memory.save(args.memory_out)
    print(f"\nFull memory log saved to: {args.memory_out}")


if __name__ == "__main__":
    main()
