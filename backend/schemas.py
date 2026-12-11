from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# --- Auth ---
class UserRegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    full_name: str
    is_active: bool
    is_admin: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- Chat & Conversations ---
class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str
    role: str
    content: str
    plan_json: Optional[Dict[str, Any]] = None
    tool_calls_json: Optional[List[Dict[str, Any]]] = None
    approval_status: Optional[str] = None
    created_at: datetime


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New Conversation", min_length=1, max_length=200)


class ConversationSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(ConversationSummaryResponse):
    messages: List[MessageResponse] = []


class ChatSendRequest(BaseModel):
    conversation_id: Optional[str] = None
    message: str = Field(min_length=1, max_length=8000)


class ChatSendResponse(BaseModel):
    conversation_id: str
    user_message: MessageResponse
    assistant_message: MessageResponse


# --- Workflows ---
class WorkflowCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)
    trigger_type: str = Field(default="manual", pattern="^(manual|schedule|webhook)$")
    schedule_cron: Optional[str] = Field(default=None, max_length=100)
    n8n_workflow_id: Optional[str] = Field(default=None, max_length=120)
    is_enabled: bool = True


class WorkflowResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str
    trigger_type: str
    schedule_cron: Optional[str]
    n8n_workflow_id: Optional[str]
    is_enabled: bool
    created_at: datetime
    updated_at: datetime


class WorkflowExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_id: str
    status: str
    trigger_source: str
    error_message: Optional[str]
    started_at: datetime
    finished_at: Optional[datetime]


# --- Tasks ---
class TaskCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    priority: str = Field(default="medium", pattern="^(low|medium|high|urgent)$")
    due_at: Optional[datetime] = None
    reminder_at: Optional[datetime] = None


class TaskUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    status: Optional[str] = Field(
        default=None, pattern="^(pending|in_progress|completed|cancelled)$"
    )
    priority: Optional[str] = Field(default=None, pattern="^(low|medium|high|urgent)$")
    due_at: Optional[datetime] = None
    reminder_at: Optional[datetime] = None


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    status: str
    priority: str
    due_at: Optional[datetime]
    reminder_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


# --- Memory ---
class MemoryCreateRequest(BaseModel):
    category: str = Field(default="preference", min_length=1, max_length=64)
    key: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=4000)
    is_approved: bool = True


class MemoryUpdateRequest(BaseModel):
    category: Optional[str] = Field(default=None, min_length=1, max_length=64)
    key: Optional[str] = Field(default=None, min_length=1, max_length=160)
    content: Optional[str] = Field(default=None, min_length=1, max_length=4000)
    is_approved: Optional[bool] = None


class MemoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    category: str
    key: str
    content: str
    source: str
    is_approved: bool
    created_at: datetime
    updated_at: datetime


# --- Audit & Dashboard ---
class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    action: str
    resource_type: str
    resource_id: Optional[str]
    status: str
    details_json: Optional[Dict[str, Any]]
    created_at: datetime


class DashboardSummaryResponse(BaseModel):
    total_automations: int
    active_workflows: int
    successful_executions: int
    failed_executions: int
    pending_tasks: int
    completed_tasks: int
    total_memories: int
    total_conversations: int
    recent_activity: List[AuditLogResponse]
    active_workflow_items: List[WorkflowResponse]
    pending_task_items: List[TaskResponse]
    integrations: List[Dict[str, Any]]
