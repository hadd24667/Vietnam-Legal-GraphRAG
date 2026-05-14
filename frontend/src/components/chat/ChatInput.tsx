/**
 * Chat input component.
 */

"use client";

import { useState } from "react";

interface ChatInputProps {
  onSubmit: (query: string) => Promise<void>;
  disabled: boolean;
  placeholder?: string;
}

export function ChatInput({
  onSubmit,
  disabled,
  placeholder = "Nhập câu hỏi pháp luật, ví dụ: Trộm cắp có tổ chức thì bị xử lý thế nào?",
}: ChatInputProps) {
  const [input, setInput] = useState("");

  const handleSubmit = async () => {
    if (!input.trim() || disabled) return;
    await onSubmit(input);
    setInput("");
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      handleSubmit();
    }
  };

  return (
    <div className="w-full space-y-3">
      <textarea
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyPress={handleKeyPress}
        placeholder={placeholder}
        disabled={disabled}
        className="w-full px-4 py-3 border border-[#D9E6F2] rounded-lg bg-white text-[#1F2937] placeholder-[#5B6472] focus:outline-none focus:ring-2 focus:ring-[#4A90E2] focus:border-transparent transition disabled:opacity-50 disabled:cursor-not-allowed resize-none"
        rows={4}
      />
      <div className="flex gap-3 justify-end">
        <button
          onClick={() => setInput("")}
          disabled={disabled || !input}
          className="px-4 py-2 border border-[#D9E6F2] text-[#5B6472] rounded-lg hover:bg-[#F8FBFF] transition disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Clear
        </button>
        <button
          onClick={handleSubmit}
          disabled={disabled || !input.trim()}
          className="px-6 py-2 bg-[#4A90E2] text-white rounded-lg hover:bg-[#357ABD] transition disabled:opacity-50 disabled:cursor-not-allowed font-medium"
        >
          {disabled ? "Loading..." : "Ask"}
        </button>
      </div>
    </div>
  );
}
