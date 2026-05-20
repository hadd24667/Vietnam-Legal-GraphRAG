/**
 * Main page for BLHS GraphRAG frontend.
 */

"use client";

import { useEffect, useState } from "react";
import { api } from "@/services/api";
import type {
  ChatRequest,
  ChatResponse,
  ConversationSummary,
  StoredMessage,
} from "@/types/chat";
import { AppHeader } from "@/components/layout/AppHeader";
import { MainContainer } from "@/components/layout/MainContainer";
import { ChatInput } from "@/components/chat/ChatInput";
import { AnswerPanel } from "@/components/chat/AnswerPanel";
import { CitationPanel } from "@/components/chat/CitationPanel";
import { ConversationSidebar } from "@/components/chat/ConversationSidebar";
import { DebugPanel } from "@/components/chat/DebugPanel";
import { ModelSelector } from "@/components/chat/ModelSelector";

function debugToResponse(message: StoredMessage): ChatResponse | null {
  if (!message.debug) return null;
  const debug = message.debug as Record<string, unknown>;
  return {
    success: true,
    conversation_id: message.conversation_id,
    request_id: message.id,
    provider: message.provider || undefined,
    model: message.model || undefined,
    query: "",
    answer: message.content,
    citations: message.citation_map || [],
    focus_summary: (debug.focus_summary as ChatResponse["focus_summary"]) || null,
    selected_chunks: debug.selected_chunks as ChatResponse["selected_chunks"],
    timing: debug.timing as ChatResponse["timing"],
    organized_context: debug.organized_context as ChatResponse["organized_context"],
    prompt_context: debug.prompt_context as ChatResponse["prompt_context"],
    answer_guidelines: debug.answer_guidelines as ChatResponse["answer_guidelines"],
    raw_context_stats: debug.raw_context_stats as ChatResponse["raw_context_stats"],
    error: debug.error as string | undefined,
  };
}

function makeOptimisticUserMessage(content: string, conversationId: string | null): StoredMessage {
  return {
    id: `local-${Date.now()}`,
    conversation_id: conversationId || "pending",
    role: "user",
    content,
    created_at: new Date().toISOString(),
  };
}

export default function Home() {
  const [provider, setProvider] = useState<string>("groq");
  const [model, setModel] = useState<string>("llama-3.3-70b-versatile");
  const [debug, setDebug] = useState<boolean>(true);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<StoredMessage[]>([]);
  const [error, setError] = useState<string | null>(null);

  const refreshConversations = async () => {
    const result = await api.listConversations();
    setConversations(result);
  };

  useEffect(() => {
    refreshConversations().catch((err) => {
      console.error("Failed to load conversations:", err);
      setError(err instanceof Error ? err.message : "Failed to load conversations");
    });
  }, []);

  const loadConversation = async (conversationId: string) => {
    setIsLoading(true);
    setError(null);
    try {
      const conversation = await api.getConversation(conversationId);
      setActiveConversationId(conversation.id);
      setMessages(conversation.messages);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load conversation");
    } finally {
      setIsLoading(false);
    }
  };

  const handleNewChat = () => {
    setActiveConversationId(null);
    setMessages([]);
    setError(null);
  };

  const handleDeleteConversation = async (conversationId: string) => {
    setError(null);
    try {
      await api.deleteConversation(conversationId);
      if (activeConversationId === conversationId) {
        handleNewChat();
      }
      await refreshConversations();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete conversation");
    }
  };

  const handleChat = async (query: string) => {
    const normalizedQuery = query.trim();

    if (!normalizedQuery) {
      setError("Vui lòng nhập câu hỏi trước khi gửi.");
      return;
    }

    setIsLoading(true);
    setError(null);
    setMessages((current) => [
      ...current,
      makeOptimisticUserMessage(normalizedQuery, activeConversationId),
    ]);

    try {
      const chatRequest: ChatRequest = {
        conversation_id: activeConversationId,
        query: normalizedQuery,
        provider,
        model,
        max_chunks: 4,
        stream: false,
        debug,
        temperature: 0.0,
        max_tokens: 512,
      };

      const result = await api.chat(chatRequest);
      const conversationId = result.conversation_id || activeConversationId;

      if (!result.success) {
        setError(result.error || result.detail || "Unknown error occurred");
      }

      if (conversationId) {
        setActiveConversationId(conversationId);
        const conversation = await api.getConversation(conversationId);
        setMessages(conversation.messages);
      }
      await refreshConversations();
    } catch (err) {
      const errorMessage =
        err instanceof Error ? err.message : "Failed to process query";
      setError(errorMessage);
      console.error("Chat error:", err);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F8FBFF] text-base">
      <AppHeader />
      <MainContainer>
        <div className="grid gap-6 lg:grid-cols-[300px_minmax(0,1fr)]">
          <ConversationSidebar
            conversations={conversations}
            activeConversationId={activeConversationId}
            isLoading={isLoading}
            onNewChat={handleNewChat}
            onSelectConversation={loadConversation}
            onDeleteConversation={handleDeleteConversation}
          />

          <div className="min-w-0">
            <div className="mb-8 rounded-2xl border border-[#CFE0F2] bg-white/95 p-5 shadow-[0_16px_45px_rgba(42,93,143,0.08)] sm:p-6">
              <div className="space-y-5">
                <div>
                  <h2 className="text-base font-semibold text-[#12324D]">
                    Thiết lập truy vấn
                  </h2>
                  <p className="mt-1 text-sm leading-6 text-[#667085]">
                    Chọn mô hình, bật debug khi cần kiểm tra retrieval và context.
                  </p>
                </div>

                <ModelSelector
                  provider={provider}
                  model={model}
                  onProviderChange={setProvider}
                  onModelChange={setModel}
                  disabled={isLoading}
                />

                <div className="flex items-center gap-3 rounded-xl border border-[#E0EBF6] bg-[#F8FBFF] px-4 py-3">
                  <input
                    type="checkbox"
                    id="debug"
                    checked={debug}
                    onChange={(event) => setDebug(event.target.checked)}
                    disabled={isLoading}
                    className="h-4 w-4 cursor-pointer rounded border-[#CFE0F2] accent-[#2F80D1]"
                  />
                  <label
                    htmlFor="debug"
                    className="cursor-pointer text-sm font-medium text-[#334155]"
                  >
                    Hiển thị Debug Info
                  </label>
                </div>
              </div>
            </div>

            {error && (
              <div className="mb-6 rounded-2xl border border-[#FFD1C2] bg-[#FFF1EA] p-4 text-sm leading-6 text-[#9B3A1A] shadow-sm">
                <p className="font-semibold">Error</p>
                <p className="mt-1">{error}</p>
              </div>
            )}

            <div className="mb-8 space-y-7">
              {messages.length === 0 && !isLoading && (
                <AnswerPanel answer="" isLoading={false} />
              )}

              {messages.map((message) => {
                if (message.role === "user") {
                  return (
                    <div key={message.id} className="flex justify-end">
                      <div className="max-w-[820px] rounded-2xl bg-[#1E6FB8] px-5 py-4 text-base leading-7 text-white shadow-[0_12px_28px_rgba(30,111,184,0.16)]">
                        {message.content}
                      </div>
                    </div>
                  );
                }

                const debugResponse = debugToResponse(message);
                return (
                  <div key={message.id} className="space-y-4">
                    <AnswerPanel answer={message.content} isLoading={false} />
                    {message.citation_map && message.citation_map.length > 0 && (
                      <CitationPanel citations={message.citation_map} />
                    )}
                    {debug && debugResponse && <DebugPanel response={debugResponse} />}
                  </div>
                );
              })}

              {isLoading && <AnswerPanel answer="" isLoading={true} />}
            </div>

            <div className="mb-8">
              <ChatInput onSubmit={handleChat} disabled={isLoading} />
            </div>
          </div>
        </div>
      </MainContainer>

      <footer className="border-t border-[#D9E6F2] bg-white/80 py-5 text-center text-xs text-[#5B6472]">
        <p>BLHS Legal GraphRAG © 2026 · Vietnamese Criminal Law QA System</p>
      </footer>
    </div>
  );
}
