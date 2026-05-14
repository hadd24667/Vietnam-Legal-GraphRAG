/**
 * Shared chat/API types for BLHS GraphRAG frontend.
 *
 * Expected path: src/types/chat.ts
 * Import path:   @/types/chat
 */

export interface ChatRequest {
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
  request_id?: string;
  provider?: string;
  model?: string;
  query?: string;
  answer?: string;
  citations: Citation[];
  citation_map?: Citation[];
  focus_summary?: FocusSummary | null;
  timing?: Record<string, number | string>;
  timestamp?: string;
  error?: string;
  detail?: string;
}

export interface ModelsResponse {
  providers: Record<string, string[]>;
}
