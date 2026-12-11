from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Workflow, WorkflowExecution


class WorkflowService:
    """Workflow management and execution metrics service."""

    @staticmethod
    async def list_workflows(db: AsyncSession, user_id: str) -> List[Workflow]:
        result = await db.execute(
            select(Workflow)
            .where(Workflow.user_id == user_id)
            .order_by(Workflow.created_at.desc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def create_workflow(
        db: AsyncSession,
        *,
        user_id: str,
        name: str,
        description: str = "",
        trigger_type: str = "manual",
        schedule_cron: Optional[str] = None,
        n8n_workflow_id: Optional[str] = None,
        is_enabled: bool = True,
    ) -> Workflow:
        workflow = Workflow(
            user_id=user_id,
            name=name,
            description=description,
            trigger_type=trigger_type,
            schedule_cron=schedule_cron,
            n8n_workflow_id=n8n_workflow_id,
            is_enabled=is_enabled,
        )
        db.add(workflow)
        await db.commit()
        await db.refresh(workflow)
        return workflow

    @staticmethod
    async def get_execution_stats(db: AsyncSession, user_id: str) -> dict:
        total_workflows = await db.scalar(
            select(func.count(Workflow.id)).where(Workflow.user_id == user_id)
        )
        active_workflows = await db.scalar(
            select(func.count(Workflow.id)).where(
                Workflow.user_id == user_id, Workflow.is_enabled.is_(True)
            )
        )
        successful_executions = await db.scalar(
            select(func.count(WorkflowExecution.id)).where(
                WorkflowExecution.user_id == user_id,
                WorkflowExecution.status == "success",
            )
        )
        failed_executions = await db.scalar(
            select(func.count(WorkflowExecution.id)).where(
                WorkflowExecution.user_id == user_id,
                WorkflowExecution.status == "failed",
            )
        )
        return {
            "total_automations": total_workflows or 0,
            "active_workflows": active_workflows or 0,
            "successful_executions": successful_executions or 0,
            "failed_executions": failed_executions or 0,
        }
