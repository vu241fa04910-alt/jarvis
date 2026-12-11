from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from authentication.dependencies import get_current_user, record_audit_log
from backend.schemas import TaskCreateRequest, TaskResponse, TaskUpdateRequest
from database.models import TaskItem, User
from database.session import get_db

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.get("", response_model=List[TaskResponse])
async def list_tasks(
    status_filter: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[TaskResponse]:
    stmt = select(TaskItem).where(TaskItem.user_id == current_user.id)
    if status_filter:
        stmt = stmt.where(TaskItem.status == status_filter)
    stmt = stmt.order_by(TaskItem.created_at.desc())
    res = await db.execute(stmt)
    return [TaskResponse.model_validate(t) for t in res.scalars().all()]


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TaskResponse:
    task = TaskItem(
        user_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        priority=payload.priority,
        due_at=payload.due_at,
        reminder_at=payload.reminder_at,
        status="pending",
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    await record_audit_log(
        db,
        action="task.create",
        resource_type="task",
        user_id=current_user.id,
        resource_id=task.id,
        details={"title": task.title},
        request=request,
    )
    return TaskResponse.model_validate(task)


@router.patch("/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: str,
    payload: TaskUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TaskResponse:
    res = await db.execute(
        select(TaskItem).where(
            TaskItem.id == task_id, TaskItem.user_id == current_user.id
        )
    )
    task = res.scalar_one_or_none()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found."
        )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(task, field, value.strip() if isinstance(value, str) else value)

    await db.commit()
    await db.refresh(task)
    await record_audit_log(
        db,
        action="task.update",
        resource_type="task",
        user_id=current_user.id,
        resource_id=task.id,
        details={"status": task.status},
        request=request,
    )
    return TaskResponse.model_validate(task)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    res = await db.execute(
        select(TaskItem).where(
            TaskItem.id == task_id, TaskItem.user_id == current_user.id
        )
    )
    task = res.scalar_one_or_none()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found."
        )
    await db.delete(task)
    await db.commit()
    await record_audit_log(
        db,
        action="task.delete",
        resource_type="task",
        user_id=current_user.id,
        resource_id=task_id,
        request=request,
    )
