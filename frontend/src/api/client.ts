import type {
  AgentPlan,
  AuditLogItem,
  AuthResponse,
  ChatMessage,
  ConversationDetail,
  ConversationSummary,
  DashboardSummary,
  HealthResponse,
  IntegrationStatus,
  MemoryItem,
  TaskItem,
  ToolCallRecord,
  ToolDefinition,
  User,
  WorkflowExecution,
  WorkflowItem,
} from "../types";

const API_BASE = "/api/v1";
const TOKEN_KEY = "aegisflow_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  authenticated = true
): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (authenticated) {
    const token = getStoredToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message =
      typeof data?.detail === "string"
        ? data.detail
        : `Request failed with status ${response.status}`;
    throw new Error(message);
  }
  return data as T;
}

export const api = {
  health: () => request<HealthResponse>("/health", {}, false),

  register: (payload: { email: string; full_name: string; password: string }) =>
    request<AuthResponse>(
      "/auth/register",
      { method: "POST", body: JSON.stringify(payload) },
      false
    ),

  login: (payload: { email: string; password: string }) =>
    request<AuthResponse>(
      "/auth/login",
      { method: "POST", body: JSON.stringify(payload) },
      false
    ),

  me: () => request<User>("/auth/me"),

  dashboardSummary: () => request<DashboardSummary>("/dashboard/summary"),

  listConversations: () =>
    request<ConversationSummary[]>("/chat/conversations"),

  getConversation: (id: string) =>
    request<ConversationDetail>(`/chat/conversations/${id}`),

  deleteConversation: (id: string) =>
    request<void>(`/chat/conversations/${id}`, { method: "DELETE" }),

  streamChat: async (
    payload: { conversation_id?: string | null; message: string },
    handlers: {
      onMeta?: (meta: {
        conversation_id: string;
        user_message: ChatMessage;
        plan: AgentPlan;
        tool_calls: ToolCallRecord[];
        approval_status: string | null;
      }) => void;
      onToken?: (token: string) => void;
      onDone?: (assistantMessage: ChatMessage) => void;
    }
  ) => {
    const token = getStoredToken();
    const response = await fetch(`${API_BASE}/chat/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(payload),
    });

    if (!response.ok || !response.body) {
      const err = await response.json().catch(() => ({}));
      throw new Error(err?.detail || `Stream failed (${response.status})`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";

      for (const part of parts) {
        const line = part.trim();
        if (!line.startsWith("data: ")) continue;
        const parsed = JSON.parse(line.slice(6));
        if (parsed.type === "meta") {
          handlers.onMeta?.(parsed);
        } else if (parsed.type === "token") {
          handlers.onToken?.(parsed.content);
        } else if (parsed.type === "done") {
          handlers.onDone?.(parsed.assistant_message);
        }
      }
    }
  },

  listWorkflows: () => request<WorkflowItem[]>("/workflows"),

  createWorkflow: (payload: {
    name: string;
    description: string;
    trigger_type: "manual" | "schedule" | "webhook";
    schedule_cron?: string | null;
    n8n_workflow_id?: string | null;
  }) =>
    request<WorkflowItem>("/workflows", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  toggleWorkflow: (id: string) =>
    request<WorkflowItem>(`/workflows/${id}/toggle`, { method: "PATCH" }),

  deleteWorkflow: (id: string) =>
    request<void>(`/workflows/${id}`, { method: "DELETE" }),

  listExecutions: () => request<WorkflowExecution[]>("/workflows/executions"),

  listTasks: (statusFilter?: string) =>
    request<TaskItem[]>(
      statusFilter ? `/tasks?status_filter=${encodeURIComponent(statusFilter)}` : "/tasks"
    ),

  createTask: (payload: {
    title: string;
    description?: string;
    priority: "low" | "medium" | "high" | "urgent";
    due_at?: string | null;
  }) =>
    request<TaskItem>("/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateTask: (
    id: string,
    payload: Partial<Pick<TaskItem, "title" | "description" | "status" | "priority">>
  ) =>
    request<TaskItem>(`/tasks/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteTask: (id: string) =>
    request<void>(`/tasks/${id}`, { method: "DELETE" }),

  listMemory: () => request<MemoryItem[]>("/memory"),

  createMemory: (payload: {
    category: string;
    key: string;
    content: string;
    is_approved?: boolean;
  }) =>
    request<MemoryItem>("/memory", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateMemory: (
    id: string,
    payload: Partial<Pick<MemoryItem, "category" | "key" | "content" | "is_approved">>
  ) =>
    request<MemoryItem>(`/memory/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteMemory: (id: string) =>
    request<void>(`/memory/${id}`, { method: "DELETE" }),

  listIntegrations: () => request<IntegrationStatus[]>("/integrations"),

  listTools: () => request<ToolDefinition[]>("/tools"),

  listAuditLogs: () => request<AuditLogItem[]>("/audit"),
};
