/**
 * API service for BLHS GraphRAG.
 *
 * Expected path: src/services/api.ts
 * Import path:   @/services/api
 */

import type {
  ChatRequest,
  ChatResponse,
  ConversationDetail,
  ConversationSummary,
  ModelsResponse,
} from "@/types/chat";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api"
).replace(/\/$/, "");

export class APIError extends Error {
  status: number;
  details?: string;

  constructor(message: string, status: number, details?: string) {
    super(message);
    this.name = "APIError";
    this.status = status;
    this.details = details;
  }
}

async function parseJsonSafe<T>(response: Response): Promise<T> {
  const text = await response.text();

  if (!text) {
    return {} as T;
  }

  try {
    return JSON.parse(text) as T;
  } catch {
    throw new APIError("Invalid JSON response from backend", response.status, text);
  }
}

export const api = {
  async health(): Promise<{ status: string }> {
    const response = await fetch(`${API_BASE_URL}/health`, {
      cache: "no-store",
    });

    if (!response.ok) {
      throw new APIError("Health check failed", response.status);
    }

    return parseJsonSafe<{ status: string }>(response);
  },

  async getModels(): Promise<ModelsResponse> {
    const response = await fetch(`${API_BASE_URL}/models`, {
      cache: "no-store",
    });

    const data = await parseJsonSafe<Partial<ModelsResponse> & { detail?: string; error?: string }>(
      response
    );

    if (!response.ok) {
      throw new APIError(
        data.detail || data.error || "Failed to fetch models",
        response.status,
        data.error
      );
    }

    return {
      providers: data.providers || {},
    };
  },

  async chat(request: ChatRequest): Promise<ChatResponse> {
    const response = await fetch(`${API_BASE_URL}/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(request),
      cache: "no-store",
    });

    const data = await parseJsonSafe<ChatResponse & { detail?: string; error?: string }>(
      response
    );

    if (!response.ok) {
      throw new APIError(
        data.detail || data.error || "Chat request failed",
        response.status,
        data.error
      );
    }

    return data;
  },

  async createConversation(title?: string): Promise<ConversationSummary> {
    const response = await fetch(`${API_BASE_URL}/conversations`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ title }),
      cache: "no-store",
    });

    const data = await parseJsonSafe<ConversationSummary & { detail?: string; error?: string }>(
      response
    );

    if (!response.ok) {
      throw new APIError(
        data.detail || data.error || "Failed to create conversation",
        response.status,
        data.error
      );
    }

    return data;
  },

  async listConversations(): Promise<ConversationSummary[]> {
    const response = await fetch(`${API_BASE_URL}/conversations`, {
      cache: "no-store",
    });

    const data = await parseJsonSafe<ConversationSummary[] & { detail?: string; error?: string }>(
      response
    );

    if (!response.ok) {
      throw new APIError(
        data.detail || data.error || "Failed to fetch conversations",
        response.status,
        data.error
      );
    }

    return data;
  },

  async getConversation(conversationId: string): Promise<ConversationDetail> {
    const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}`, {
      cache: "no-store",
    });

    const data = await parseJsonSafe<ConversationDetail & { detail?: string; error?: string }>(
      response
    );

    if (!response.ok) {
      throw new APIError(
        data.detail || data.error || "Failed to fetch conversation",
        response.status,
        data.error
      );
    }

    return data;
  },

  async deleteConversation(conversationId: string): Promise<void> {
    const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}`, {
      method: "DELETE",
      cache: "no-store",
    });

    if (!response.ok) {
      const data = await parseJsonSafe<{ detail?: string; error?: string }>(response);
      throw new APIError(
        data.detail || data.error || "Failed to delete conversation",
        response.status,
        data.error
      );
    }
  },
};
