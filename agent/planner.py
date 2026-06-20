"""FR-5: Task Planning. Runs once before the agent loop starts, turning a
free-text task into an objective + ordered subtasks the agent loop can
reference in its conversation."""

import json
import time
import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted
from agent.prompts import PLANNER_SYSTEM_PROMPT


class Planner:
    def __init__(self, api_key: str, model: str):
        genai.configure(api_key=api_key)
        self._model = genai.GenerativeModel(
            model_name=model,
            system_instruction=PLANNER_SYSTEM_PROMPT,
        )

    def create_plan(self, task: str, project_files: list[str]) -> dict:
        file_list = "\n".join(f"- {f}" for f in project_files) or "(no files found)"
        user_content = f"Task: {task}\n\nProject files:\n{file_list}"

        # Retry on free-tier quota hits (429).
        for attempt in range(6):
            try:
                response = self._model.generate_content(user_content)
                break
            except ResourceExhausted:
                if attempt == 5:
                    raise
                wait = 10 * (2 ** attempt)
                print(f"  [rate-limit] planning quota hit — waiting {wait}s...")
                time.sleep(wait)

        text = response.text.strip()
        text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()

        try:
            plan = json.loads(text)
        except json.JSONDecodeError:
            # Fall back to a minimal valid plan rather than crashing the run.
            plan = {
                "objective": task,
                "subtasks": [task],
                "relevant_files": project_files,
            }

        return plan
