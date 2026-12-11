from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from authentication.dependencies import get_current_user
from backend.schemas import (
    AuditLogResponse,
    DashboardSummaryResponse,
    TaskResponse,
    WorkflowResponse,
)
from database.models import AuditLog, Conversation, MemoryEntry, TaskItem, User, Workflow
from database.session import get_db
from integrations.registry import get_integrations_status
from workflows.service import WorkflowService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DashboardSummaryResponse:
    wf_stats = await WorkflowService.get_execution_stats(db, current_user.id)

    pending_tasks = (
        await db.scalar(
            select(func.count(TaskItem.id)).where(
                TaskItem.user_id == current_user.id,
                TaskItem.status.in_(["pending", "in_progress"]),
            )
        )
        or 0
    )
    completed_tasks = (
        await db.scalar(
            select(func.count(TaskItem.id)).where(
                TaskItem.user_id == current_user.id,
                TaskItem.status == "completed",
            )
        )
        or 0
    )
    total_memories = (
        await db.scalar(
            select(func.count(MemoryEntry.id)).where(MemoryEntry.user_id == current_user.id)
        )
        or 0
    )
    total_conversations = (
        await db.scalar(
            select(func.count(Conversation.id)).where(Conversation.user_id == current_user.id)
        )
        or 0
    )

    recent_logs_res = await db.execute(
        select(AuditLog)
        .where(AuditLog.user_id == current_user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(8)
    )
    active_wf_res = await db.execute(
        select(Workflow)
        .where(Workflow.user_id == current_user.id, Workflow.is_enabled.is_(True))
        .order_by(Workflow.updated_at.desc())
        .limit(5)
    )
    pending_task_res = await db.execute(
        select(TaskItem)
        .where(
            TaskItem.user_id == current_user.id,
            TaskItem.status.in_(["pending", "in_progress"]),
        )
        .order_by(TaskItem.created_at.desc())
        .limit(6)
    )

    integrations = [item.to_dict() for item in await get_integrations_status()]

    return DashboardSummaryResponse(
        total_automations=wf_stats["total_automations"],
        active_workflows=wf_stats["active_workflows"],
        successful_executions=wf_stats["successful_executions"],
        failed_executions=wf_stats["failed_executions"],
        pending_tasks=pending_tasks,
        completed_tasks=completed_tasks,
        total_memories=total_memories,
        total_conversations=total_conversations,
        recent_activity=[
            AuditLogResponse.model_validate(log) for log in recent_logs_res.scalars().all()
        ],
        active_workflow_items=[
            WorkflowResponse.model_validate(w) for w in active_wf_res.scalars().all()
        ],
        pending_task_items=[
            TaskResponse.model_validate(t) for t in pending_task_res.scalars().all()
        ],
        integrations=integrations,
    )
