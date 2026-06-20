"""
Unit tests for the tool layer. These don't call the Anthropic API at all —
they test read_file / write_file / execute_python and the sandbox path
protection directly, since that logic is deterministic and worth covering
on its own.

Run with: python -m pytest tests/ -v
"""

import os
import shutil
import tempfile
import unittest

from tools.read_file import ReadFileTool
from tools.write_file import WriteFileTool
from tools.execute_python import ExecutePythonTool


class ToolTestCase(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.mkdtemp(prefix="codepilot_test_")

    def tearDown(self):
        shutil.rmtree(self.workspace, ignore_errors=True)


class TestReadFile(ToolTestCase):
    def test_reads_existing_file(self):
        path = os.path.join(self.workspace, "hello.txt")
        with open(path, "w") as f:
            f.write("hello world")

        tool = ReadFileTool(self.workspace)
        result = tool.run("hello.txt")
        self.assertTrue(result["success"])
        self.assertEqual(result["content"], "hello world")

    def test_missing_file_returns_error_not_exception(self):
        tool = ReadFileTool(self.workspace)
        result = tool.run("does_not_exist.txt")
        self.assertFalse(result["success"])
        self.assertIn("not found", result["error"])

    def test_path_traversal_blocked(self):
        tool = ReadFileTool(self.workspace)
        result = tool.run("../../../etc/passwd")
        self.assertFalse(result["success"])
        self.assertIn("Access denied", result["error"])


class TestWriteFile(ToolTestCase):
    def test_creates_new_file(self):
        tool = WriteFileTool(self.workspace)
        result = tool.run("new_file.py", "print('hi')")
        self.assertTrue(result["success"])
        with open(os.path.join(self.workspace, "new_file.py")) as f:
            self.assertEqual(f.read(), "print('hi')")

    def test_creates_nested_directories(self):
        tool = WriteFileTool(self.workspace)
        result = tool.run("sub/dir/file.py", "x = 1")
        self.assertTrue(result["success"])
        self.assertTrue(os.path.isfile(os.path.join(self.workspace, "sub/dir/file.py")))

    def test_path_traversal_blocked(self):
        tool = WriteFileTool(self.workspace)
        result = tool.run("../escape.py", "malicious = True")
        self.assertFalse(result["success"])
        self.assertIn("Access denied", result["error"])


class TestExecutePython(ToolTestCase):
    def test_runs_successful_script(self):
        path = os.path.join(self.workspace, "ok.py")
        with open(path, "w") as f:
            f.write("print('it works')")

        tool = ExecutePythonTool(self.workspace, timeout=5)
        result = tool.run("ok.py")
        self.assertTrue(result["success"])
        self.assertIn("it works", result["stdout"])
        self.assertEqual(result["returncode"], 0)

    def test_captures_stderr_on_failure(self):
        path = os.path.join(self.workspace, "broken.py")
        with open(path, "w") as f:
            f.write("1 / 0")

        tool = ExecutePythonTool(self.workspace, timeout=5)
        result = tool.run("broken.py")
        self.assertFalse(result["success"])
        self.assertIn("ZeroDivisionError", result["stderr"])

    def test_blocks_risky_pattern(self):
        path = os.path.join(self.workspace, "dangerous.py")
        with open(path, "w") as f:
            f.write("import os\nos.system('echo hi')")

        tool = ExecutePythonTool(self.workspace, timeout=5)
        result = tool.run("dangerous.py")
        self.assertFalse(result["success"])
        self.assertIn("safety check", result["error"])

    def test_timeout_on_infinite_loop(self):
        path = os.path.join(self.workspace, "infinite.py")
        with open(path, "w") as f:
            f.write("while True:\n    pass")

        tool = ExecutePythonTool(self.workspace, timeout=2)
        result = tool.run("infinite.py")
        self.assertFalse(result["success"])
        self.assertIn("timed out", result["error"])


if __name__ == "__main__":
    unittest.main()
