/**
 * ChatGPT-like conversation history sidebar.
 */

"use client";

import type { ConversationSummary } from "@/types/chat";

interface ConversationSidebarProps {
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  isLoading: boolean;
  onNewChat: () => void;
  onSelectConversation: (conversationId: string) => void;
  onDeleteConversation: (conversationId: string) => void;
}

function formatDate(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
  });
}

export function ConversationSidebar({
  conversations,
  activeConversationId,
  isLoading,
  onNewChat,
  onSelectConversation,
  onDeleteConversation,
}: ConversationSidebarProps) {
  return (
    <aside className="rounded-2xl border border-[#CFE0F2] bg-white/95 p-4 shadow-[0_16px_45px_rgba(42,93,143,0.08)] lg:sticky lg:top-6 lg:max-h-[calc(100vh-48px)] lg:overflow-hidden">
      <button
        onClick={onNewChat}
        disabled={isLoading}
        className="mb-4 w-full rounded-xl bg-[#1E6FB8] px-4 py-3 text-left text-sm font-bold text-white shadow-[0_10px_24px_rgba(30,111,184,0.18)] transition hover:bg-[#155D9E] focus:outline-none focus:ring-4 focus:ring-[#B9D9F4] disabled:cursor-not-allowed disabled:bg-[#9DB9D2]"
      >
        + New Chat
      </button>

      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-[0.08em] text-[#667085]">
          Lịch sử
        </h2>
        <span className="rounded-full bg-[#EEF7FF] px-2 py-0.5 text-xs font-semibold text-[#2F80D1]">
          {conversations.length}
        </span>
      </div>

      <div className="space-y-2 overflow-y-auto pr-1 lg:max-h-[calc(100vh-180px)]">
        {conversations.length === 0 && (
          <p className="rounded-xl border border-dashed border-[#D8E5F2] bg-[#F8FBFF] p-4 text-sm leading-6 text-[#667085]">
            Chưa có cuộc trò chuyện nào.
          </p>
        )}

        {conversations.map((conversation) => {
          const isActive = conversation.id === activeConversationId;
          return (
            <div
              key={conversation.id}
              className={`group flex items-start gap-2 rounded-xl border p-2 transition ${
                isActive
                  ? "border-[#9FC9EE] bg-[#EEF7FF]"
                  : "border-transparent bg-white hover:border-[#D8E5F2] hover:bg-[#F8FBFF]"
              }`}
            >
              <button
                onClick={() => onSelectConversation(conversation.id)}
                disabled={isLoading}
                className="min-w-0 flex-1 text-left disabled:cursor-not-allowed"
              >
                <p className="truncate text-sm font-semibold text-[#12324D]">
                  {conversation.title}
                </p>
                <p className="mt-1 text-xs text-[#667085]">
                  {formatDate(conversation.updated_at)}
                </p>
              </button>
              <button
                onClick={() => onDeleteConversation(conversation.id)}
                disabled={isLoading}
                aria-label="Delete conversation"
                className="rounded-lg px-2 py-1 text-xs font-bold text-[#8A95A3] opacity-100 transition hover:bg-[#FFEDEA] hover:text-[#B42318] disabled:cursor-not-allowed sm:opacity-0 sm:group-hover:opacity-100"
              >
                ×
              </button>
            </div>
          );
        })}
      </div>
    </aside>
  );
}
