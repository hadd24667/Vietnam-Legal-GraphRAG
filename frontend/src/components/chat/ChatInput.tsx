"use client";

import { ArrowUp, LoaderCircle } from "lucide-react";
import { useRef, type RefObject } from "react";

interface ChatInputProps {
  inputRef: RefObject<HTMLTextAreaElement>;
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  sendDisabled: boolean;
  sending: boolean;
}

export function ChatInput({ inputRef, value, onChange, onSubmit, sendDisabled, sending }: ChatInputProps) {
  const composing = useRef(false);

  return (
    <form
      className="composer"
      onSubmit={(event) => {
        event.preventDefault();
        if (!sendDisabled && !composing.current && value.trim()) onSubmit();
      }}
    >
      <label className="sr-only" htmlFor="legal-query">Câu hỏi pháp luật</label>
      <textarea
        id="legal-query"
        ref={inputRef}
        value={value}
        rows={2}
        maxLength={1500}
        readOnly={sending}
        aria-describedby="question-context"
        aria-keyshortcuts="Control+Enter Meta+Enter"
        placeholder="Nhập câu hỏi pháp luật…"
        onChange={(event) => onChange(event.target.value)}
        onCompositionStart={() => { composing.current = true; }}
        onCompositionEnd={() => { composing.current = false; }}
        onKeyDown={(event) => {
          if (event.key !== "Enter" || !(event.ctrlKey || event.metaKey)) return;
          if (composing.current || event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return;
          event.preventDefault();
          if (!event.repeat) event.currentTarget.form?.requestSubmit();
        }}
      />
      <div className="composer-actions">
        <div className="composer-tools">
          {value && !sending ? (
            <button
              type="button"
              className="button button-quiet clear-draft"
              onClick={() => {
                onChange("");
                inputRef.current?.focus();
              }}
            >
              Xóa bản nháp
            </button>
          ) : (
            <span className="composer-shortcut" aria-hidden="true">
              <kbd>Ctrl</kbd> hoặc <kbd>⌘</kbd> + <kbd>Enter</kbd>
            </span>
          )}
        </div>
        <button type="submit" className="button button-primary send-button" disabled={sendDisabled || !value.trim()}>
          {sending ? "Đang tra cứu" : "Gửi câu hỏi"}
          {sending ? <LoaderCircle className="spinner" aria-hidden="true" /> : <ArrowUp aria-hidden="true" />}
        </button>
      </div>
    </form>
  );
}
