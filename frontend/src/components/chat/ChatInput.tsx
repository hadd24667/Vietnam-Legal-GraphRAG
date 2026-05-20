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

  const handleKeyDown = (event: React.KeyboardEvent) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      handleSubmit();
    }
  };

  return (
    <section className="w-full rounded-2xl border border-[#CFE0F2] bg-white/95 p-5 shadow-[0_16px_45px_rgba(42,93,143,0.08)] sm:p-6">
      <label
        htmlFor="legal-query"
        className="mb-3 block text-base font-semibold text-[#12324D]"
      >
        Câu hỏi pháp luật
      </label>
      <textarea
        id="legal-query"
        value={input}
        onChange={(event) => setInput(event.target.value)}
        onKeyDown={handleKeyDown}
        placeholder={placeholder}
        disabled={disabled}
        className="min-h-36 w-full resize-none rounded-xl border border-[#CFE0F2] bg-white px-4 py-3 text-base leading-7 text-[#1F2937] placeholder-[#8A95A3] transition focus:border-[#2F80D1] focus:outline-none focus:ring-4 focus:ring-[#DCEEFF] disabled:cursor-not-allowed disabled:bg-[#F4F7FB] disabled:text-[#667085]"
        rows={4}
      />
      <div className="mt-4 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <button
          onClick={() => setInput("")}
          disabled={disabled || !input}
          className="rounded-xl border border-[#CFE0F2] px-5 py-2.5 text-sm font-semibold text-[#5B6472] transition hover:bg-[#F8FBFF] focus:outline-none focus:ring-4 focus:ring-[#EAF6FF] disabled:cursor-not-allowed disabled:opacity-60"
        >
          Xóa
        </button>
        <button
          onClick={handleSubmit}
          disabled={disabled || !input.trim()}
          className="rounded-xl bg-[#1E6FB8] px-7 py-2.5 text-sm font-bold text-white shadow-[0_10px_24px_rgba(30,111,184,0.22)] transition hover:bg-[#155D9E] focus:outline-none focus:ring-4 focus:ring-[#B9D9F4] disabled:cursor-not-allowed disabled:bg-[#9DB9D2] disabled:text-[#F8FBFF] disabled:shadow-none"
        >
          {disabled ? "Đang xử lý..." : "Hỏi hệ thống"}
        </button>
      </div>
    </section>
  );
}
