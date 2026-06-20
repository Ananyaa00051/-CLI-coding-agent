"""
FR-3: Execute Python — runs a python file in the workspace and captures
stdout/stderr. This is also the backbone of FR-7 (Error Recovery): the
raw stderr/traceback is returned to the agent loop so the model can
reason about the root cause on its next turn.
"""

import subprocess
import sys
from tools.base import Tool
from tools import security


class ExecutePythonTool(Tool):
    name = "execute_python"
    description = (
        "Execute a Python file inside the project workspace and capture its "
        "stdout, stderr, and exit code. Use this to verify a fix actually works, "
        "or to surface a traceback you can then debug."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path to the .py file to execute, relative to the workspace root.",
            }
        },
        "required": ["file_path"],
    }

    def __init__(self, workspace_dir: str, timeout: int = 10):
        self.workspace_dir = workspace_dir
        self.timeout = timeout

    def run(self, file_path: str) -> dict:
        try:
            safe_path = security.resolve_safe_path(self.workspace_dir, file_path)
        except PermissionError as e:
            return {"success": False, "error": str(e)}

        try:
            with open(safe_path, "r", encoding="utf-8") as f:
                code = f.read()
        except FileNotFoundError:
            return {"success": False, "error": f"File not found: {file_path}"}

        risky_patterns = security.basic_static_check(code)
        if risky_patterns:
            return {
                "success": False,
                "error": (
                    "Execution blocked by the safety check before running. "
                    f"Risky patterns found: {risky_patterns}. "
                    "Remove these before this file can be executed."
                ),
            }

        try:
            result = subprocess.run(
                [sys.executable, safe_path],
                capture_output=True,
                text=True,
                timeout=self.timeout,
                cwd=self.workspace_dir,
            )
            return {
                "success": result.returncode == 0,
                "file_path": file_path,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "returncode": result.returncode,
            }
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error": f"Execution timed out after {self.timeout}s (possible infinite loop).",
            }
        except Exception as e:
            return {"success": False, "error": f"Unexpected error during execution: {e}"}
