from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from authentication.dependencies import get_current_user, record_audit_log
from backend.schemas import MemoryCreateRequest, MemoryResponse, MemoryUpdateRequest
from database.models import MemoryEntry, User
from database.session import get_db
from memory.service import MemoryService

router = APIRouter(prefix="/memory", tags=["Memory"])


@router.get("", response_model=List[MemoryResponse])
async def list_memory(
    category: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[MemoryResponse]:
    entries = await MemoryService.list_memories(db, current_user.id, category=category)
    return [MemoryResponse.model_validate(e) for e in entries]


@router.post("", response_model=MemoryResponse, status_code=status.HTTP_201_CREATED)
async def create_memory(
    payload: MemoryCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MemoryResponse:
    entry = await MemoryService.create_memory(
        db,
        user_id=current_user.id,
        category=payload.category.strip(),
        key=payload.key.strip(),
        content=payload.content.strip(),
        source="user",
        is_approved=payload.is_approved,
    )
    await record_audit_log(
        db,
        action="memory.create",
        resource_type="memory",
        user_id=current_user.id,
        resource_id=entry.id,
        details={"key": entry.key},
        request=request,
    )
    return MemoryResponse.model_validate(entry)


@router.patch("/{memory_id}", response_model=MemoryResponse)
async def update_memory(
    memory_id: str,
    payload: MemoryUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MemoryResponse:
    res = await db.execute(
        select(MemoryEntry).where(
            MemoryEntry.id == memory_id, MemoryEntry.user_id == current_user.id
        )
    )
    entry = res.scalar_one_or_none()
    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Memory entry not found."
        )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(entry, field, value.strip() if isinstance(value, str) else value)

    await db.commit()
    await db.refresh(entry)
    await record_audit_log(
        db,
        action="memory.update",
        resource_type="memory",
        user_id=current_user.id,
        resource_id=entry.id,
        request=request,
    )
    return MemoryResponse.model_validate(entry)


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_memory(
    memory_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    res = await db.execute(
        select(MemoryEntry).where(
            MemoryEntry.id == memory_id, MemoryEntry.user_id == current_user.id
        )
    )
    entry = res.scalar_one_or_none()
    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Memory entry not found."
        )
    await db.delete(entry)
    await db.commit()
    await record_audit_log(
        db,
        action="memory.delete",
        resource_type="memory",
        user_id=current_user.id,
        resource_id=memory_id,
        request=request,
    )
