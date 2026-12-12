export interface ChatRequest {
  conversation_id: string | null;
  query: string;
  provider: string;
  model: string;
  retrieval?: "auto" | "links" | "text";
  max_chunks: number;
  stream: false;
  debug: false;
  temperature: number;
  max_tokens?: number;
}

export interface Citation {
  id: string;
  isHeading?: boolean;
  label?: string;
  sourceLabel?: string;
  article?: string;
  clause?: string;
  point?: string;
  passage?: string;
  preview?: string;
  sourceUrl?: string;
}

export interface EvidenceSelection {
  messageId: string;
  citationId: string;
}

export type Message = { id: string; content: string } & (
  | { role: "user" }
  | { role: "assistant"; citations: Citation[] }
);

export interface ChatResult {
  conversationId: string | null;
  answer: string | null;
  citations: Citation[];
}

export interface ConversationSummary {
  id: string;
  title: string;
  updatedAt: string;
}

export interface Conversation extends ConversationSummary {
  messages: Message[];
}

export interface ModelProvider {
  id: string;
  models: string[];
}
