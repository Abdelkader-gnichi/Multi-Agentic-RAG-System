// Auth
export interface LoginRequest {
  email: string
  password: string
}

export interface RegisterRequest {
  email: string
  password: string
  full_name?: string
  role?: 'employee' | 'moderator' | 'admin'
  department?: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export interface UserResponse {
  user_id: string
  email: string
  full_name: string | null
  role: 'employee' | 'moderator' | 'admin'
  department: string | null
}

// Chat
export interface QueryRequest {
  query: string
  session_id?: string
  stream?: boolean
}

export interface Citation {
  index: number
  chunk_id: string
  document_title: string
  span_text: string
  span_start?: number
  span_end?: number
}

export interface QueryResponse {
  session_id: string
  answer: string
  citations: Citation[]
  answer_mode: 'extractive' | 'abstractive' | 'hybrid'
  confidence: number | null
  fallback_activated: boolean
  action_result: Record<string, unknown> | null
}

export interface ConversationTurnOut {
  role: 'user' | 'assistant' | 'system'
  content: string
  timestamp: string
  metadata: Record<string, unknown>
}

export interface ConversationResponse {
  session_id: string
  turns: ConversationTurnOut[]
  turn_count: number
}

// SSE Events
export type SSEEventType = 'session_id' | 'status' | 'token' | 'metadata' | 'done' | 'error'

export interface SSESessionEvent    { event: 'session_id'; session_id: string }
export interface SSEStatusEvent     { event: 'status'; stage: string }
export interface SSETokenEvent      { event: 'token'; content: string }
export interface SSEMetadataEvent   { event: 'metadata'; citations: Citation[]; cache_hit: boolean; confidence?: number; domain?: string }
export interface SSEDoneEvent       { event: 'done' }
export interface SSEErrorEvent      { event: 'error'; detail: string }

export type SSEEvent =
  | SSESessionEvent
  | SSEStatusEvent
  | SSETokenEvent
  | SSEMetadataEvent
  | SSEDoneEvent
  | SSEErrorEvent

// Knowledge Base
export interface DocumentResponse {
  id: string
  title: string
  source_path: string
  file_type: string
  department: string | null
  version: number
  file_hash: string
  file_size_bytes: number | null
  is_active: boolean
  chunk_count: number
  created_at: string
  updated_at: string
}

export interface IngestionJobResponse {
  job_id: string
  document_id: string | null
  status: 'queued' | 'processing' | 'retrying' | 'completed' | 'failed'
  stage: string | null
  total_chunks: number | null
  processed_chunks: number
  error_message: string | null
  created_at: string
}

export interface IngestResponse {
  job_id: string
  status: 'queued' | 'skipped'
  reason?: string
}

// Actions
export interface ActionResult {
  success: boolean
  message: string
  reference_id: string | null
}

export interface ActionLogOut {
  id: string
  action_type: string
  status: 'success' | 'failure' | 'error' | 'pending'
  result_summary: string | null
  reference_id: string | null
  latency_ms: number | null
  created_at: string
}

export interface EmailRequest {
  to_supervisor?: boolean
  subject: string
  body: string
  session_id?: string
}

export interface LeaveRequest {
  start_date: string
  end_date: string
  reason: string
  session_id?: string
}

export interface MeetingRequest {
  with_role: 'hr' | 'supervisor' | 'manager' | 'team_lead'
  preferred_datetime: string
  topic: string
  session_id?: string
}

export interface MaintenanceReportRequest {
  machine_id: string
  failure_description: string
  severity: 'low' | 'medium' | 'high' | 'critical'
  location: string
  session_id?: string
}

// Health
export interface HealthResponse {
  status: 'healthy' | 'degraded' | 'unhealthy'
  services: {
    postgres: 'ok' | 'error'
    elasticsearch: 'ok' | 'error'
    redis: 'ok' | 'error'
  }
  timestamp: string
}

// Pipeline stages
export type PipelineStageStatus = 'pending' | 'active' | 'completed' | 'failed'

export interface PipelineStage {
  id: string
  label: string
  status: PipelineStageStatus
  latencyMs?: number
}

// Chat session (internal UI model)
export interface ChatSession {
  session_id: string
  title: string
  domain?: string
  created_at: string
  last_message_at: string
  turn_count: number
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: string
  isStreaming?: boolean
  citations?: Citation[]
  confidence?: number
  domain?: string
  cache_hit?: boolean
  answer_mode?: string
  error?: string
  action_result?: Record<string, unknown> | null
}

// Domain types
export type Domain = 'hr' | 'safety' | 'maintenance' | 'onboarding' | 'action' | 'general'

export type UserRole = 'employee' | 'moderator' | 'admin'
