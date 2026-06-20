"""
Lightweight guardrails for the tool layer.

This is intentionally simple — a portfolio-grade tripwire, not a production
sandbox. Two protections:

1. resolve_safe_path() — every file path is resolved against the workspace
   root and rejected if it escapes that root (blocks `../../etc/passwd`
   style traversal, and absolute paths pointing outside the workspace).

2. basic_static_check() — a substring scan run on any code before execution,
   to flag patterns that could delete files, shell out, or hit the network.
   It is deliberately conservative and easy to bypass on purpose; the honest
   next step for real use is OS-level isolation (Docker / nsjail / firejail).
"""

import os

BLOCKED_PATTERNS = [
    "rm -rf",
    "shutil.rmtree",
    "os.remove",
    "os.unlink",
    "os.rmdir",
    "os.system",
    "subprocess.Popen",
    "subprocess.call",
    "subprocess.run",
    "subprocess.check_output",
    "socket.socket",
    "urllib.request",
    "requests.get",
    "requests.post",
    "eval(",
    "exec(",
    "__import__",
]


def resolve_safe_path(workspace_dir: str, file_path: str) -> str:
    """Resolve file_path relative to workspace_dir and ensure it cannot
    escape the workspace. Raises PermissionError if it does."""
    workspace_abs = os.path.realpath(workspace_dir)
    candidate = file_path if os.path.isabs(file_path) else os.path.join(workspace_dir, file_path)
    target_abs = os.path.realpath(candidate)

    if target_abs != workspace_abs and not target_abs.startswith(workspace_abs + os.sep):
        raise PermissionError(
            f"Access denied: '{file_path}' resolves outside the workspace ({workspace_abs})."
        )
    return target_abs


def basic_static_check(code: str) -> list[str]:
    """Return a list of blocked patterns found in the code, empty if clean."""
    return [pattern for pattern in BLOCKED_PATTERNS if pattern in code]
