from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from authentication.dependencies import get_current_user, record_audit_log
from backend.schemas import (
    WorkflowCreateRequest,
    WorkflowExecutionResponse,
    WorkflowResponse,
)
from database.models import User, Workflow, WorkflowExecution
from database.session import get_db
from workflows.service import WorkflowService

router = APIRouter(prefix="/workflows", tags=["Workflows"])


@router.get("", response_model=List[WorkflowResponse])
async def list_workflows(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[WorkflowResponse]:
    items = await WorkflowService.list_workflows(db, current_user.id)
    return [WorkflowResponse.model_validate(w) for w in items]


@router.post("", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    payload: WorkflowCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    wf = await WorkflowService.create_workflow(
        db,
        user_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        trigger_type=payload.trigger_type,
        schedule_cron=payload.schedule_cron,
        n8n_workflow_id=payload.n8n_workflow_id,
        is_enabled=payload.is_enabled,
    )
    await record_audit_log(
        db,
        action="workflow.create",
        resource_type="workflow",
        user_id=current_user.id,
        resource_id=wf.id,
        details={"name": wf.name},
        request=request,
    )
    return WorkflowResponse.model_validate(wf)


@router.patch("/{workflow_id}/toggle", response_model=WorkflowResponse)
async def toggle_workflow(
    workflow_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    res = await db.execute(
        select(Workflow).where(
            Workflow.id == workflow_id, Workflow.user_id == current_user.id
        )
    )
    wf = res.scalar_one_or_none()
    if wf is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found."
        )
    wf.is_enabled = not wf.is_enabled
    await db.commit()
    await db.refresh(wf)
    await record_audit_log(
        db,
        action="workflow.toggle",
        resource_type="workflow",
        user_id=current_user.id,
        resource_id=wf.id,
        details={"is_enabled": wf.is_enabled},
        request=request,
    )
    return WorkflowResponse.model_validate(wf)


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workflow(
    workflow_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    res = await db.execute(
        select(Workflow).where(
            Workflow.id == workflow_id, Workflow.user_id == current_user.id
        )
    )
    wf = res.scalar_one_or_none()
    if wf is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found."
        )
    await db.delete(wf)
    await db.commit()
    await record_audit_log(
        db,
        action="workflow.delete",
        resource_type="workflow",
        user_id=current_user.id,
        resource_id=workflow_id,
        request=request,
    )


@router.get("/executions", response_model=List[WorkflowExecutionResponse])
async def list_executions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[WorkflowExecutionResponse]:
    res = await db.execute(
        select(WorkflowExecution)
        .where(WorkflowExecution.user_id == current_user.id)
        .order_by(WorkflowExecution.started_at.desc())
        .limit(50)
    )
    return [WorkflowExecutionResponse.model_validate(e) for e in res.scalars().all()]
