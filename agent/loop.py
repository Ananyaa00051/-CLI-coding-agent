"""
FR-4: Agentic Loop.

Implements Think -> Choose Tool -> Execute -> Observe -> Continue using
Gemini's native function-calling support via a chat session. Each iteration
is one model turn: the model either calls a tool (which we execute and feed
back as a function_response) or returns plain text, which ends the run.

FR-7 (Error Recovery) falls naturally out of this loop: when execute_python
returns success=False, the result (including stderr) is sent back as a
function_response, so the model's next turn sees the real traceback and
can act on it.
"""

import time
import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted
from agent.prompts import AGENT_SYSTEM_PROMPT
from agent.memory import Memory
from tools.base import ToolRegistry


class AgentLoop:
    def __init__(
        self,
        api_key: str,
        model: str,
        tool_registry: ToolRegistry,
        max_iterations: int = 8,
        max_tokens: int = 4096,
    ):
        genai.configure(api_key=api_key)
        self.model_name = model
        self.tool_registry = tool_registry
        self.max_iterations = max_iterations
        self.max_tokens = max_tokens
        self.memory = Memory()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _send_with_retry(chat, message, max_retries: int = 6, base_wait: float = 10.0):
        """Send a message and automatically retry on 429 quota errors.
        Free-tier Gemini allows only 5 req/min; each retry doubles the wait
        up to a cap so the run still completes without manual intervention."""
        for attempt in range(max_retries):
            try:
                return chat.send_message(message)
            except ResourceExhausted as e:
                if attempt == max_retries - 1:
                    raise
                wait = base_wait * (2 ** attempt)   # 10s, 20s, 40s ...
                print(f"  [rate-limit] quota hit — waiting {wait:.0f}s before retry "
                      f"(attempt {attempt + 1}/{max_retries})...")
                time.sleep(wait)

    def run(self, task: str, plan: dict) -> dict:
        # Build a Gemini model instance with all tools registered and
        # a capped output token budget.
        gemini_model = genai.GenerativeModel(
            model_name=self.model_name,
            tools=self.tool_registry.gemini_tool_config(),
            system_instruction=AGENT_SYSTEM_PROMPT,
            generation_config=genai.types.GenerationConfig(
                max_output_tokens=self.max_tokens,
            ),
        )

        # A chat session keeps the full conversation history automatically,
        # which is how the agent "remembers" what it has already tried
        # within a run (FR-6 / error recovery FR-7).
        chat = gemini_model.start_chat()

        initial_message = (
            f"Task: {task}\n\n"
            f"Plan objective: {plan.get('objective')}\n"
            f"Subtasks: {plan.get('subtasks')}\n"
            f"Relevant files: {plan.get('relevant_files')}\n\n"
            "Work through the subtasks using the available tools. When the task is "
            "fully complete and verified by execution, respond with plain text only."
        )

        # Kick off the conversation with the task description.
        response = self._send_with_retry(chat, initial_message)

        for iteration in range(1, self.max_iterations + 1):
            # Collect any function-call parts from this response.
            function_calls = [
                part
                for part in response.parts
                if hasattr(part, "function_call") and part.function_call.name
            ]

            # No tool calls → the model replied in plain text → task complete.
            if not function_calls:
                try:
                    final_text = response.text
                except Exception:
                    final_text = ""
                self.memory.mark_complete(task)
                return {
                    "status": "complete",
                    "iterations": iteration,
                    "final_response": final_text,
                    "memory": self.memory.summary(),
                }

            # Execute every requested tool and build the response parts list.
            tool_response_parts = []
            for part in function_calls:
                call = part.function_call
                tool = self.tool_registry.get(call.name)

                if tool is None:
                    result = {"success": False, "error": f"Unknown tool requested: {call.name}"}
                else:
                    try:
                        result = tool.run(**dict(call.args))
                    except Exception as e:
                        # A tool crashing must never crash the agent (NFR-Reliability).
                        result = {"success": False, "error": f"Tool '{call.name}' raised: {e}"}

                self.memory.log_action(call.name, dict(call.args), result)

                # Gemini expects function results as protos.Part objects.
                tool_response_parts.append(
                    genai.protos.Part(
                        function_response=genai.protos.FunctionResponse(
                            name=call.name,
                            # The response dict is sent back verbatim so the
                            # model sees stdout/stderr/returncode on its next turn.
                            response={"result": str(result)},
                        )
                    )
                )

            # Feed all tool results back in a single turn so the model can
            # reason about them together on its next step.
            response = self._send_with_retry(chat, tool_response_parts)

        return {
            "status": "max_iterations_reached",
            "iterations": self.max_iterations,
            "final_response": (
                f"Stopped after {self.max_iterations} iterations without a verified completion. "
                "See memory_log.json for the full action history."
            ),
            "memory": self.memory.summary(),
        }
