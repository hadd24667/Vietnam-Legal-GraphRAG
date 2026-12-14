import type {
  ChatRequest,
  ChatResult,
  Citation,
  Conversation,
  ConversationSummary,
  ModelProvider,
} from "@/types/chat";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api"
).replace(/\/$/, "");

interface CitationPayload {
  id?: string;
  citation_id?: string | number;
  citation_label?: string;
  source_label?: string;
  source_title?: string;
  article_no?: string | number;
  clause_no?: string | number;
  point_no?: string;
  text?: string | null;
  text_preview?: string | null;
  source_url?: string;
  url?: string;
}

interface ConversationPayload {
  id: string;
  title: string;
  updated_at: string;
}

interface MessagePayload {
  id: string;
  role: "user" | "assistant";
  content: string;
  citation_map?: CitationPayload[] | null;
}

function nonEmpty(value: unknown): string | undefined {
  if (typeof value === "number") return String(value);
  return typeof value === "string" ? value.trim() || undefined : undefined;
}

function safeSourceUrl(value: string | undefined) {
  if (!value) return;
  try {
    const url = new URL(value);
    if (url.protocol === "https:" || url.protocol === "http:") return url.href;
  } catch {
    return;
  }
}

function mapCitations(payload: CitationPayload[] | null | undefined): Citation[] {
  return (payload ?? []).flatMap((item) => {
    const marker = nonEmpty(item?.citation_id)?.match(/^(?:\[(\d+)\]|(\d+))$/);
    if (!marker) return [];
    return [{
      id: marker[1] ?? marker[2],
      label: nonEmpty(item.citation_label),
      sourceLabel: nonEmpty(item.source_label) ?? nonEmpty(item.source_title),
      isHeading: nonEmpty(item.id)?.endsWith("#heading"),
      article: nonEmpty(item.article_no),
      clause: nonEmpty(item.clause_no),
      point: nonEmpty(item.point_no),
      passage: nonEmpty(item.text),
      preview: nonEmpty(item.text_preview),
      sourceUrl: safeSourceUrl(item.source_url) ?? safeSourceUrl(item.url),
    }];
  });
}

function mapSummary(payload: ConversationPayload): ConversationSummary {
  return {
    id: payload.id,
    title: nonEmpty(payload.title) ?? "Cuộc trò chuyện mới",
    updatedAt: payload.updated_at,
  };
}

async function request(path: string, options?: RequestInit) {
  const response = await fetch(`${API_BASE_URL}${path}`, { cache: "no-store", ...options });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response;
}

export const api = {
  async getModels(signal: AbortSignal): Promise<ModelProvider[]> {
    const response = await request("/models", { signal });
    const data: { providers: Record<string, string[]> } = await response.json();
    return Object.entries(data.providers).flatMap(([id, supplied]) => {
      const models = supplied.filter((name) => typeof name === "string" && name.trim());
      return models.length ? [{ id, models }] : [];
    });
  },

  async chat(payload: ChatRequest): Promise<ChatResult> {
    const response = await request("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data: {
      success: boolean;
      conversation_id?: string | null;
      answer?: string;
      citation_map?: CitationPayload[] | null;
      citations?: CitationPayload[];
    } = await response.json();
    const answer = data.success === true ? nonEmpty(data.answer) ?? null : null;
    return {
      conversationId: nonEmpty(data.conversation_id) ?? null,
      answer,
      citations: answer ? mapCitations(data.citation_map?.length ? data.citation_map : data.citations) : [],
    };
  },

  async listConversations(signal: AbortSignal): Promise<ConversationSummary[]> {
    const response = await request("/conversations", { signal });
    const data: ConversationPayload[] = await response.json();
    return data.map(mapSummary);
  },

  async getConversation(id: string): Promise<Conversation> {
    const response = await request(`/conversations/${encodeURIComponent(id)}`);
    const data: ConversationPayload & { messages: MessagePayload[] } = await response.json();
    return {
      ...mapSummary(data),
      messages: data.messages.map(({ id, role, content, citation_map }) =>
        role === "user" ? { id, role, content } : { id, role, content, citations: mapCitations(citation_map) }
      ),
    };
  },

  async deleteConversation(id: string): Promise<void> {
    await request(`/conversations/${encodeURIComponent(id)}`, { method: "DELETE" });
  },
};
