/**
 * Main page for BLHS GraphRAG frontend.
 */

"use client";

import { useState } from "react";
import { api } from "@/services/api";
import type { ChatRequest, ChatResponse } from "@/types/chat";
import { AppHeader } from "@/components/layout/AppHeader";
import { MainContainer } from "@/components/layout/MainContainer";
import { ChatInput } from "@/components/chat/ChatInput";
import { AnswerPanel } from "@/components/chat/AnswerPanel";
import { CitationPanel } from "@/components/chat/CitationPanel";
import { DebugPanel } from "@/components/chat/DebugPanel";
import { ModelSelector } from "@/components/chat/ModelSelector";

export default function Home() {
  const [provider, setProvider] = useState<string>("groq");
  const [model, setModel] = useState<string>("llama-3.3-70b-versatile");
  const [debug, setDebug] = useState<boolean>(true);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [response, setResponse] = useState<ChatResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleChat = async (query: string) => {
    const normalizedQuery = query.trim();

    if (!normalizedQuery) {
      setError("Vui lòng nhập câu hỏi trước khi gửi.");
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const chatRequest: ChatRequest = {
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
      setResponse(result);

      if (!result.success) {
        setError(result.error || result.detail || "Unknown error occurred");
      }
    } catch (err) {
      const errorMessage =
        err instanceof Error ? err.message : "Failed to process query";
      setError(errorMessage);
      console.error("Chat error:", err);
    } finally {
      setIsLoading(false);
    }
  };

  const citations = response?.citations || response?.citation_map || [];

  return (
    <div className="min-h-screen bg-white">
      <AppHeader />
      <MainContainer>
        <div className="mb-8 rounded-lg border border-[#D9E6F2] bg-white p-6 shadow-sm">
          <div className="space-y-4">
            <ModelSelector
              provider={provider}
              model={model}
              onProviderChange={setProvider}
              onModelChange={setModel}
              disabled={isLoading}
            />

            <div className="flex items-center gap-3">
              <input
                type="checkbox"
                id="debug"
                checked={debug}
                onChange={(event) => setDebug(event.target.checked)}
                disabled={isLoading}
                className="h-4 w-4 cursor-pointer rounded border-[#D9E6F2] accent-[#4A90E2]"
              />
              <label
                htmlFor="debug"
                className="cursor-pointer text-sm text-[#1F2937]"
              >
                Show debug information
              </label>
            </div>
          </div>
        </div>

        {error && (
          <div className="mb-6 rounded-lg border border-[#FFD9CE] bg-[#FFE5E0] p-4 text-sm text-[#9B3A1A]">
            <p className="font-semibold">Error</p>
            <p className="mt-1">{error}</p>
          </div>
        )}

        <div className="mb-8">
          <ChatInput onSubmit={handleChat} disabled={isLoading} />
        </div>

        <div className="mb-8">
          <AnswerPanel answer={response?.answer || ""} isLoading={isLoading} />
        </div>

        {citations.length > 0 && (
          <div className="mb-8">
            <CitationPanel citations={citations} />
          </div>
        )}

        {debug && (
          <div className="mb-8">
            <DebugPanel response={response} />
          </div>
        )}
      </MainContainer>

      <footer className="border-t border-[#D9E6F2] bg-[#F8FBFF] py-4 text-center text-xs text-[#5B6472]">
        <p>BLHS Legal GraphRAG © 2026 • Vietnamese Criminal Law QA System</p>
      </footer>
    </div>
  );
}
