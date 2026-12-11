import asyncio
import json
from typing import AsyncGenerator, List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from agent.orchestrator import AgentOrchestrator
from authentication.dependencies import get_current_user, record_audit_log
from backend.schemas import (
    ChatSendRequest,
    ChatSendResponse,
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationSummaryResponse,
    MessageResponse,
)
from database.base import utc_now
from database.models import Conversation, Message, User
from database.session import get_db

router = APIRouter(prefix="/chat", tags=["AI Assistant"])
orchestrator = AgentOrchestrator()


async def _get_or_create_conversation(
    db: AsyncSession, user: User, conversation_id: str | None, first_message: str
) -> Conversation:
    if conversation_id:
        res = await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user.id,
            )
        )
        conv = res.scalar_one_or_none()
        if conv is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )
        return conv

    title = first_message.strip()[:60] or "New Conversation"
    conv = Conversation(user_id=user.id, title=title)
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return conv


@router.get("/conversations", response_model=List[ConversationSummaryResponse])
async def list_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[ConversationSummaryResponse]:
    res = await db.execute(
        select(Conversation)
        .where(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
    )
    return [ConversationSummaryResponse.model_validate(c) for c in res.scalars().all()]


@router.post(
    "/conversations",
    response_model=ConversationSummaryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    payload: ConversationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ConversationSummaryResponse:
    conv = Conversation(user_id=current_user.id, title=payload.title.strip())
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return ConversationSummaryResponse.model_validate(conv)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ConversationDetailResponse:
    res = await db.execute(
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )
    conv = res.scalar_one_or_none()
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return ConversationDetailResponse.model_validate(conv)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    res = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )
    conv = res.scalar_one_or_none()
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    await db.delete(conv)
    await db.commit()


@router.post("/send", response_model=ChatSendResponse)
async def send_chat_message(
    payload: ChatSendRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatSendResponse:
    conv = await _get_or_create_conversation(
        db, current_user, payload.conversation_id, payload.message
    )

    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=payload.message.strip(),
    )
    db.add(user_msg)
    conv.updated_at = utc_now()
    await db.commit()
    await db.refresh(user_msg)

    agent_reply = await orchestrator.process_instruction(
        db=db,
        user=current_user,
        raw_instruction=payload.message,
    )

    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=agent_reply.content,
        plan_json=agent_reply.plan,
        tool_calls_json=agent_reply.tool_calls,
        approval_status=agent_reply.approval_status,
    )
    db.add(assistant_msg)
    conv.updated_at = utc_now()
    await db.commit()
    await db.refresh(assistant_msg)

    await record_audit_log(
        db,
        action="agent.chat_turn",
        resource_type="conversation",
        user_id=current_user.id,
        resource_id=conv.id,
        details={"tools": [t.get("tool") for t in agent_reply.tool_calls]},
        request=request,
    )

    return ChatSendResponse(
        conversation_id=conv.id,
        user_message=MessageResponse.model_validate(user_msg),
        assistant_message=MessageResponse.model_validate(assistant_msg),
    )


@router.post("/stream")
async def stream_chat_message(
    payload: ChatSendRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream agent plan, tool execution, and response tokens over Server-Sent Events."""
    conv = await _get_or_create_conversation(
        db, current_user, payload.conversation_id, payload.message
    )

    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=payload.message.strip(),
    )
    db.add(user_msg)
    conv.updated_at = utc_now()
    await db.commit()
    await db.refresh(user_msg)

    agent_reply = await orchestrator.process_instruction(
        db=db,
        user=current_user,
        raw_instruction=payload.message,
    )

    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=agent_reply.content,
        plan_json=agent_reply.plan,
        tool_calls_json=agent_reply.tool_calls,
        approval_status=agent_reply.approval_status,
    )
    db.add(assistant_msg)
    conv.updated_at = utc_now()
    await db.commit()
    await db.refresh(assistant_msg)

    await record_audit_log(
        db,
        action="agent.chat_stream",
        resource_type="conversation",
        user_id=current_user.id,
        resource_id=conv.id,
        details={"tools": [t.get("tool") for t in agent_reply.tool_calls]},
        request=request,
    )

    async def event_generator() -> AsyncGenerator[str, None]:
        meta_event = {
            "type": "meta",
            "conversation_id": conv.id,
            "user_message": MessageResponse.model_validate(user_msg).model_dump(mode="json"),
            "plan": agent_reply.plan,
            "tool_calls": agent_reply.tool_calls,
            "approval_status": agent_reply.approval_status,
        }
        yield f"data: {json.dumps(meta_event)}\n\n"

        words = agent_reply.content.split(" ")
        chunk_size = 4
        for idx in range(0, len(words), chunk_size):
            chunk = " ".join(words[idx : idx + chunk_size])
            if idx + chunk_size < len(words):
                chunk += " "
            yield f"data: {json.dumps({'type': 'token', 'content': chunk})}\n\n"
            await asyncio.sleep(0.015)

        done_event = {
            "type": "done",
            "assistant_message": MessageResponse.model_validate(assistant_msg).model_dump(
                mode="json"
            ),
        }
        yield f"data: {json.dumps(done_event)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
