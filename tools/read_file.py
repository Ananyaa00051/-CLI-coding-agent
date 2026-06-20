"""FR-1: Read File — opens a file inside the workspace and returns its contents."""

import os
from tools.base import Tool
from tools import security


class ReadFileTool(Tool):
    name = "read_file"
    description = (
        "Read the full text contents of a file inside the project workspace. "
        "Use this before editing a file you haven't seen yet, or to inspect "
        "a traceback target."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path to the file, relative to the workspace root.",
            }
        },
        "required": ["file_path"],
    }

    def __init__(self, workspace_dir: str):
        self.workspace_dir = workspace_dir

    def run(self, file_path: str) -> dict:
        try:
            safe_path = security.resolve_safe_path(self.workspace_dir, file_path)
        except PermissionError as e:
            return {"success": False, "error": str(e)}

        if not os.path.isfile(safe_path):
            return {"success": False, "error": f"File not found: {file_path}"}

        try:
            with open(safe_path, "r", encoding="utf-8") as f:
                content = f.read()
            return {"success": True, "file_path": file_path, "content": content}
        except UnicodeDecodeError:
            return {"success": False, "error": f"'{file_path}' is not a text file."}
        except Exception as e:
            return {"success": False, "error": f"Unexpected error reading file: {e}"}
