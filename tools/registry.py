from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    category: str
    requires_approval: bool
    phase: int


class ToolRegistry:
    """Central registry of safe, policy-governed agent tools."""

    def __init__(self) -> None:
        self._tools: Dict[str, ToolDefinition] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        defaults = [
            ToolDefinition(
                name="tasks.list",
                description="List user tasks and reminders filtered by status.",
                category="tasks",
                requires_approval=False,
                phase=1,
            ),
            ToolDefinition(
                name="tasks.create",
                description="Create a new tracked task or reminder.",
                category="tasks",
                requires_approval=False,
                phase=1,
            ),
            ToolDefinition(
                name="memory.search",
                description="Search approved long-term user memory entries.",
                category="memory",
                requires_approval=False,
                phase=1,
            ),
            ToolDefinition(
                name="workflows.list",
                description="List configured automation workflows and their status.",
                category="automation",
                requires_approval=False,
                phase=1,
            ),
            ToolDefinition(
                name="workflows.trigger",
                description="Trigger an external n8n automation workflow.",
                category="automation",
                requires_approval=True,
                phase=3,
            ),
            ToolDefinition(
                name="email.send",
                description="Send an email via connected Gmail OAuth account.",
                category="email",
                requires_approval=True,
                phase=4,
            ),
            ToolDefinition(
                name="files.delete",
                description="Delete an uploaded workspace document.",
                category="files",
                requires_approval=True,
                phase=4,
            ),
        ]
        for tool in defaults:
            self._tools[tool.name] = tool

    def list_tools(self) -> List[ToolDefinition]:
        return list(self._tools.values())

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)


_registry = ToolRegistry()


def get_tool_registry() -> ToolRegistry:
    return _registry
