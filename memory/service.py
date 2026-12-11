from typing import List, Optional

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import MemoryEntry


class MemoryService:
    """User-controlled long-term memory persistence and retrieval."""

    @staticmethod
    async def list_memories(
        db: AsyncSession, user_id: str, category: Optional[str] = None
    ) -> List[MemoryEntry]:
        stmt = select(MemoryEntry).where(MemoryEntry.user_id == user_id)
        if category:
            stmt = stmt.where(MemoryEntry.category == category)
        stmt = stmt.order_by(MemoryEntry.updated_at.desc())
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def search_relevant(
        db: AsyncSession, user_id: str, query: str, limit: int = 5
    ) -> List[MemoryEntry]:
        terms = [t.strip() for t in query.split() if len(t.strip()) >= 3][:6]
        stmt = select(MemoryEntry).where(
            MemoryEntry.user_id == user_id,
            MemoryEntry.is_approved.is_(True),
        )
        if terms:
            filters = []
            for term in terms:
                pattern = f"%{term}%"
                filters.append(MemoryEntry.key.ilike(pattern))
                filters.append(MemoryEntry.content.ilike(pattern))
            stmt = stmt.where(or_(*filters))
        stmt = stmt.order_by(MemoryEntry.updated_at.desc()).limit(limit)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def create_memory(
        db: AsyncSession,
        *,
        user_id: str,
        category: str,
        key: str,
        content: str,
        source: str = "user",
        is_approved: bool = True,
    ) -> MemoryEntry:
        entry = MemoryEntry(
            user_id=user_id,
            category=category,
            key=key,
            content=content,
            source=source,
            is_approved=is_approved,
        )
        db.add(entry)
        await db.commit()
        await db.refresh(entry)
        return entry
