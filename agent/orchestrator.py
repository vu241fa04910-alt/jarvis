import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from authentication.security import sanitize_user_prompt
from configuration.settings import get_settings
from database.models import TaskItem, User
from integrations.registry import get_integrations_status
from memory.service import MemoryService
from tools.registry import get_tool_registry
from workflows.service import WorkflowService


@dataclass
class AgentResponse:
    content: str
    plan: Dict[str, Any]
    tool_calls: List[Dict[str, Any]]
    approval_status: Optional[str] = None


class AgentOrchestrator:
    """
    Phase 1 structured agent orchestrator.

    Follows the 10-step agent pipeline (understand -> plan -> permission check ->
    safe execution -> verify -> report). Phase 2 replaces the deterministic
    intent router with full LangGraph + configurable LLM tool-calling.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.tools = get_tool_registry()

    async def process_instruction(
        self,
        db: AsyncSession,
        user: User,
        raw_instruction: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> AgentResponse:
        instruction = sanitize_user_prompt(raw_instruction)
        lowered = instruction.lower()

        # 1. Retrieve relevant long-term memory
        memories = await MemoryService.search_relevant(db, user.id, instruction, limit=4)
        memory_context = [
            {"key": m.key, "category": m.category, "content": m.content}
            for m in memories
        ]

        # 2. Check for sensitive external actions requiring explicit approval
        sensitive_keywords = ("send email", "email ", "delete file", "remove file", "publish ")
        if any(kw in lowered for kw in sensitive_keywords):
            plan = self._build_plan(
                goal="Prepare sensitive external action for explicit user approval",
                steps=[
                    "Parse requested sensitive action",
                    "Identify policy-protected tool",
                    "Pause execution and request user approval",
                ],
                selected_tools=["email.send" if "email" in lowered else "files.delete"],
                requires_approval=True,
                memory_hits=len(memory_context),
            )
            return AgentResponse(
                content=(
                    "This action affects external state or deletes data, so I have paused "
                    "execution and placed it in **awaiting approval** status.\n\n"
                    f"- **Instruction**: {instruction}\n"
                    "- **Policy**: Explicit user confirmation is required before sending emails, "
                    "deleting files, or triggering external side effects.\n"
                    "- **Status**: External integrations for Gmail and File Management will be "
                    "connected in Phase 4."
                ),
                plan=plan,
                tool_calls=[],
                approval_status="awaiting_approval",
            )

        # 3. Intent: Remember information
        remember_match = re.match(
            r"^(?:please\s+)?remember\s+(?:that\s+)?(.+)$", instruction, re.IGNORECASE
        )
        if remember_match:
            fact = remember_match.group(1).strip()
            key = fact[:48].rstrip(".")
            entry = await MemoryService.create_memory(
                db,
                user_id=user.id,
                category="user_note",
                key=key,
                content=fact,
                source="assistant_chat",
                is_approved=True,
            )
            plan = self._build_plan(
                goal="Store user-approved long-term memory",
                steps=[
                    "Extract fact from instruction",
                    "Validate content safety",
                    "Persist to long-term memory store",
                    "Verify stored record",
                ],
                selected_tools=["memory.store"],
                requires_approval=False,
                memory_hits=len(memory_context),
            )
            return AgentResponse(
                content=f"Saved to your long-term memory under **{entry.key}**:\n> {entry.content}",
                plan=plan,
                tool_calls=[
                    {
                        "tool": "memory.store",
                        "status": "completed",
                        "result": {"id": entry.id, "key": entry.key},
                    }
                ],
                approval_status="approved",
            )

        # 4. Intent: Create task / reminder
        task_match = re.match(
            r"^(?:create|add|new)\s+(?:a\s+)?task\s*[:\-]?\s*(.+)$|^remind\s+me\s+to\s+(.+)$",
            instruction,
            re.IGNORECASE,
        )
        if task_match:
            title = (task_match.group(1) or task_match.group(2) or "").strip()
            if title:
                task = TaskItem(
                    user_id=user.id,
                    title=title[:200],
                    description="Created from AI Assistant command",
                    status="pending",
                    priority="medium",
                )
                db.add(task)
                await db.commit()
                await db.refresh(task)
                plan = self._build_plan(
                    goal=f"Create task '{task.title}'",
                    steps=[
                        "Extract task title from instruction",
                        "Execute tasks.create tool",
                        "Verify task persistence in database",
                    ],
                    selected_tools=["tasks.create"],
                    requires_approval=False,
                    memory_hits=len(memory_context),
                )
                return AgentResponse(
                    content=(
                        f"Created task **{task.title}** (status: `{task.status}`, "
                        f"priority: `{task.priority}`). You can manage it in **Tasks & Reminders**."
                    ),
                    plan=plan,
                    tool_calls=[
                        {
                            "tool": "tasks.create",
                            "status": "completed",
                            "result": {"id": task.id, "title": task.title},
                        }
                    ],
                    approval_status="approved",
                )

        # 5. Intent: List tasks
        if any(phrase in lowered for phrase in ("list tasks", "show tasks", "my tasks", "pending tasks")):
            result = await db.execute(
                select(TaskItem)
                .where(TaskItem.user_id == user.id)
                .order_by(TaskItem.created_at.desc())
                .limit(10)
            )
            tasks = list(result.scalars().all())
            plan = self._build_plan(
                goal="Retrieve user tasks",
                steps=["Query task table", "Format execution report"],
                selected_tools=["tasks.list"],
                requires_approval=False,
                memory_hits=len(memory_context),
            )
            if not tasks:
                summary = "You currently have no tasks recorded."
            else:
                lines = [f"- **{t.title}** (`{t.status}`, `{t.priority}`)" for t in tasks]
                summary = "Here are your latest tasks:\n" + "\n".join(lines)
            return AgentResponse(
                content=summary,
                plan=plan,
                tool_calls=[
                    {
                        "tool": "tasks.list",
                        "status": "completed",
                        "result": {"count": len(tasks)},
                    }
                ],
                approval_status="approved",
            )

        # 6. Intent: List workflows
        if any(phrase in lowered for phrase in ("list workflows", "show workflows", "my automations")):
            workflows = await WorkflowService.list_workflows(db, user.id)
            plan = self._build_plan(
                goal="Inspect registered automation workflows",
                steps=["Query workflows table", "Return active/disabled status"],
                selected_tools=["workflows.list"],
                requires_approval=False,
                memory_hits=len(memory_context),
            )
            if not workflows:
                summary = "No automation workflows are configured yet. Create one in **Automation Center** or **Workflows**."
            else:
                lines = [
                    f"- **{w.name}** (`{'enabled' if w.is_enabled else 'disabled'}`, trigger: `{w.trigger_type}`)"
                    for w in workflows
                ]
                summary = "Registered workflows:\n" + "\n".join(lines)
            return AgentResponse(
                content=summary,
                plan=plan,
                tool_calls=[
                    {
                        "tool": "workflows.list",
                        "status": "completed",
                        "result": {"count": len(workflows)},
                    }
                ],
                approval_status="approved",
            )

        # 7. Intent: System / integration status
        if any(phrase in lowered for phrase in ("status", "integrations", "health", "connections")):
            statuses = await get_integrations_status()
            plan = self._build_plan(
                goal="Check live system and integration health",
                steps=["Probe database and configured services", "Compile status report"],
                selected_tools=["system.integrations"],
                requires_approval=False,
                memory_hits=len(memory_context),
            )
            lines = [f"- **{s.name}**: `{s.status_label}` — {s.details}" for s in statuses]
            return AgentResponse(
                content="Live system & integration status:\n" + "\n".join(lines),
                plan=plan,
                tool_calls=[
                    {
                        "tool": "system.integrations",
                        "status": "completed",
                        "result": {"checked": len(statuses)},
                    }
                ],
                approval_status="approved",
            )

        # 8. General instruction: build plan & explain current Phase 1 capabilities honestly
        available_tools = [t.name for t in self.tools.list_tools()]
        plan = self._build_plan(
            goal=f"Analyze instruction: {instruction[:120]}",
            steps=[
                "Receive and sanitize user instruction",
                "Retrieve relevant long-term memory context",
                "Evaluate available Phase 1 internal tools",
                "Formulate response (Phase 2 enables full LangGraph + LLM reasoning)",
            ],
            selected_tools=[],
            requires_approval=False,
            memory_hits=len(memory_context),
        )

        memory_note = ""
        if memory_context:
            memory_lines = [f"- **{m['key']}**: {m['content']}" for m in memory_context]
            memory_note = "\n\nRelevant memory context retrieved:\n" + "\n".join(memory_lines)

        llm_note = (
            f"LLM provider `{self.settings.LLM_PROVIDER}` is configured (`{self.settings.LLM_MODEL}`); "
            "full LangGraph multi-step tool calling will be wired in **Phase 2**."
            if self.settings.llm_configured
            else "No external LLM API key is configured yet (`LLM_PROVIDER=none`), so I am running with the Phase 1 deterministic planner."
        )

        response_text = (
            f"I received your instruction: **\"{instruction}\"**\n\n"
            f"{llm_note}\n\n"
            "Try these live Phase 1 commands right now:\n"
            "- `create task Prepare Q1 automation review`\n"
            "- `list tasks`\n"
            "- `remember that my preferred report format is concise bullet points`\n"
            "- `list workflows`\n"
            "- `check system status`\n\n"
            f"Registered safe tools ({len(available_tools)}): `{'`, `'.join(available_tools)}`"
            f"{memory_note}"
        )
        return AgentResponse(
            content=response_text,
            plan=plan,
            tool_calls=[],
            approval_status="approved",
        )

    @staticmethod
    def _build_plan(
        *,
        goal: str,
        steps: List[str],
        selected_tools: List[str],
        requires_approval: bool,
        memory_hits: int,
    ) -> Dict[str, Any]:
        return {
            "goal": goal,
            "steps": [{"step": idx + 1, "description": s} for idx, s in enumerate(steps)],
            "selected_tools": selected_tools,
            "requires_approval": requires_approval,
            "memory_hits": memory_hits,
        }
