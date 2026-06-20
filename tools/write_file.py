"""FR-2: Write File — creates, edits, or overwrites a file inside the workspace."""

import os
from tools.base import Tool
from tools import security


class WriteFileTool(Tool):
    name = "write_file"
    description = (
        "Create a new file or overwrite an existing one inside the project "
        "workspace with the given content. Always write the FULL file contents, "
        "not a diff or partial snippet — this overwrites the whole file."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path to the file, relative to the workspace root.",
            },
            "content": {
                "type": "string",
                "description": "The complete new content of the file.",
            },
        },
        "required": ["file_path", "content"],
    }

    def __init__(self, workspace_dir: str):
        self.workspace_dir = workspace_dir

    def run(self, file_path: str, content: str) -> dict:
        try:
            safe_path = security.resolve_safe_path(self.workspace_dir, file_path)
        except PermissionError as e:
            return {"success": False, "error": str(e)}

        try:
            os.makedirs(os.path.dirname(safe_path), exist_ok=True)
            with open(safe_path, "w", encoding="utf-8") as f:
                f.write(content)
            return {
                "success": True,
                "file_path": file_path,
                "bytes_written": len(content.encode("utf-8")),
            }
        except Exception as e:
            return {"success": False, "error": f"Unexpected error writing file: {e}"}
