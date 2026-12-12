"use client";

import { ArrowUp, LoaderCircle, Network, ChevronDown, Cpu, X } from "lucide-react";
import { useRef, type RefObject } from "react";

interface ChatInputProps {
  inputRef: RefObject<HTMLTextAreaElement>;
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  sendDisabled: boolean;
  sending: boolean;
  provider: string;
  model: string;
  openSettings: (el: HTMLElement) => void;
  retrieval: "auto" | "links" | "text";
  onRetrieval: (mode: ChatInputProps["retrieval"]) => void;
}

export function ChatInput({
  inputRef,
  value,
  onChange,
  onSubmit,
  sendDisabled,
  sending,
  provider,
  model,
  openSettings,
  retrieval,
  onRetrieval,
}: ChatInputProps) {
  const composing = useRef(false);

  return (
    <form
      className="composer"
      onSubmit={(event) => {
        event.preventDefault();
        if (!sendDisabled && !composing.current && value.trim()) onSubmit();
      }}
    >
      <label className="sr-only" htmlFor="legal-query">
        Câu hỏi pháp luật
      </label>
      <textarea
        id="legal-query"
        ref={inputRef}
        value={value}
        rows={2}
        maxLength={1500}
        readOnly={sending}
        aria-describedby="question-context"
        aria-keyshortcuts="Control+Enter Meta+Enter"
        placeholder="Đặt câu hỏi về Bộ luật Hình sự…"
        onChange={(event) => onChange(event.target.value)}
        onCompositionStart={() => {
          composing.current = true;
        }}
        onCompositionEnd={() => {
          composing.current = false;
        }}
        onKeyDown={(event) => {
          if (event.key !== "Enter" || !(event.ctrlKey || event.metaKey)) return;
          if (composing.current || event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return;
          event.preventDefault();
          if (!event.repeat) event.currentTarget.form?.requestSubmit();
        }}
      />
      <div className="composer-actions">
        <div className="composer-tools">
          <label className="method">
            <Network aria-hidden="true" />
            <select
              aria-label="Cách tra cứu"
              disabled={sending}
              value={retrieval}
              onChange={(e) => onRetrieval(e.target.value as ChatInputProps["retrieval"])}
            >
              <option value="auto">Tự động</option>
              <option value="text">Theo câu hỏi</option>
              <option value="links">Theo dẫn chiếu</option>
            </select>
            <ChevronDown aria-hidden="true" />
          </label>
          <button
            type="button"
            className="button tool-model"
            title={model}
            aria-label="Chọn mô hình"
            onClick={(e) => openSettings(e.currentTarget)}
          >
            <Cpu />
            <span>
              {provider === "local" ? "Tại máy" : provider === "9router" ? "9Router" : provider || "Mô hình"}
            </span>
            <ChevronDown />
          </button>
          {value && !sending ? (
            <button
              type="button"
              className="button button-quiet clear-draft"
              onClick={() => {
                onChange("");
                inputRef.current?.focus();
              }}
            >
              <X />
              <span className="sr-only">Xóa bản nháp</span>
            </button>
          ) : (
            <span className="composer-shortcut" aria-hidden="true">
              <kbd>Ctrl</kbd> hoặc <kbd>⌘</kbd> + <kbd>Enter</kbd>
            </span>
          )}
        </div>
        <button
          type="submit"
          aria-label="Gửi câu hỏi"
          className="button button-primary send-button"
          disabled={sendDisabled || !value.trim()}
        >
          <span>{sending ? "Đang tra cứu" : "Gửi câu hỏi"}</span>
          {sending ? <LoaderCircle className="spinner" aria-hidden="true" /> : <ArrowUp aria-hidden="true" />}
        </button>
      </div>
    </form>
  );
}
