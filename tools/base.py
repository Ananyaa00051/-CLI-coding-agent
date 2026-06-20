"""
Tool abstraction layer.

Every tool the agent can call implements the Tool interface and exposes
an Anthropic-compatible JSON schema. The ToolRegistry is what gets handed
to the `tools=` parameter of messages.create() and is also used to dispatch
tool_use blocks back to the right Python function.
"""

from abc import ABC, abstractmethod


class Tool(ABC):
    name: str
    description: str
    input_schema: dict

    @abstractmethod
    def run(self, **kwargs) -> dict:
        """Execute the tool and return a JSON-serializable dict result.
        Every result should include a `success: bool` key so the agent loop
        can flag tool_result blocks as errors when relevant."""
        raise NotImplementedError

    def to_anthropic_schema(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }

    def to_gemini_schema(self) -> dict:
        """Return a Gemini-compatible function declaration dict.
        Gemini uses `parameters` (JSON Schema) instead of `input_schema`."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.input_schema,
        }


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def schemas(self) -> list[dict]:
        """Anthropic-style schemas (kept for backwards compatibility)."""
        return [t.to_anthropic_schema() for t in self._tools.values()]

    def gemini_tool_config(self) -> list[dict]:
        """Gemini-style tool config: a list with one dict containing all
        function_declarations, which is the format the SDK expects."""
        return [
            {"function_declarations": [t.to_gemini_schema() for t in self._tools.values()]}
        ]

    def names(self) -> list[str]:
        return list(self._tools.keys())
