/**
 * Shared chat/API types for BLHS GraphRAG frontend.
 *
 * Expected path: src/types/chat.ts
 * Import path:   @/types/chat
 */

export interface ChatRequest {
  conversation_id?: string | null;
  query: string;
  provider: string;
  model: string;
  max_chunks?: number;
  stream?: boolean;
  debug?: boolean;
  temperature?: number;
  max_tokens?: number;
}

export interface Citation {
  citation_id: string;
  chunk_id?: string;
  role?: string;
  citation_label: string;
  source_id?: string;
  article_no?: string;
  clause_no?: string;
  point_no?: string;
  text?: string;
  text_preview?: string;
  used_in_answer?: boolean;
}

export interface FocusSummary {
  legal_focus_id?: string;
  legal_focus_label?: string;
  focus_type?: string;
  circumstance?: string;
  article_no?: string;
  clause_no?: string;
  point_no?: string;
}

export interface ChatResponse {
  success: boolean;
  conversation_id?: string | null;
  request_id?: string;
  provider?: string;
  model?: string;
  query?: string;
  answer?: string;
  citations: Citation[];
  citation_map?: Citation[];
  focus_summary?: FocusSummary | null;
  selected_chunks?: Record<string, unknown>[] | null;
  timing?: Record<string, number | string>;
  organized_context?: Record<string, unknown> | null;
  prompt_context?: string | null;
  answer_guidelines?: string | Record<string, unknown> | null;
  raw_context_stats?: Record<string, unknown> | null;
  timestamp?: string;
  error?: string;
  detail?: string;
}

export interface ModelsResponse {
  providers: Record<string, string[]>;
}

export interface StoredMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  provider?: string | null;
  model?: string | null;
  citation_map?: Citation[] | null;
  debug?: Record<string, unknown> | null;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: StoredMessage[];
}
