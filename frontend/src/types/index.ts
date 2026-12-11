export type NavSection =
  | "dashboard"
  | "assistant"
  | "automation"
  | "workflows"
  | "email"
  | "research"
  | "files"
  | "tasks"
  | "memory"
  | "integrations"
  | "settings";

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_admin: boolean;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface HealthResponse {
  status: string;
  app: string;
  environment: string;
  database: {
    connected: boolean;
    error: string | null;
  };
  security_warnings: string[];
}

export interface AgentPlan {
  goal: string;
  steps: { step: number; description: string }[];
  selected_tools: string[];
  requires_approval: boolean;
  memory_hits: number;
}

export interface ToolCallRecord {
  tool: string;
  status: string;
  result?: Record<string, unknown>;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant" | string;
  content: string;
  plan_json: AgentPlan | null;
  tool_calls_json: ToolCallRecord[] | null;
  approval_status: string | null;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: ChatMessage[];
}

export interface WorkflowItem {
  id: string;
  name: string;
  description: string;
  trigger_type: "manual" | "schedule" | "webhook";
  schedule_cron: string | null;
  n8n_workflow_id: string | null;
  is_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface WorkflowExecution {
  id: string;
  workflow_id: string;
  status: string;
  trigger_source: string;
  error_message: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface TaskItem {
  id: string;
  title: string;
  description: string;
  status: "pending" | "in_progress" | "completed" | "cancelled";
  priority: "low" | "medium" | "high" | "urgent";
  due_at: string | null;
  reminder_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface MemoryItem {
  id: string;
  category: string;
  key: string;
  content: string;
  source: string;
  is_approved: boolean;
  created_at: string;
  updated_at: string;
}

export interface IntegrationStatus {
  id: string;
  name: string;
  category: string;
  phase: number;
  configured: boolean;
  connected: boolean;
  status_label: string;
  details: string;
  required_env_vars: string[];
  setup_instructions: string;
}

export interface ToolDefinition {
  name: string;
  description: string;
  category: string;
  requires_approval: boolean;
  phase: number;
}

export interface AuditLogItem {
  id: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  status: string;
  details_json: Record<string, unknown> | null;
  created_at: string;
}

export interface DashboardSummary {
  total_automations: number;
  active_workflows: number;
  successful_executions: number;
  failed_executions: number;
  pending_tasks: number;
  completed_tasks: number;
  total_memories: number;
  total_conversations: number;
  recent_activity: AuditLogItem[];
  active_workflow_items: WorkflowItem[];
  pending_task_items: TaskItem[];
  integrations: IntegrationStatus[];
}
