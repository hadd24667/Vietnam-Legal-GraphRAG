"use client";

import { BookOpenText, Check, Copy } from "lucide-react";
import { createContext, memo, useContext, useEffect, useId, useRef, useState } from "react";
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { remarkLegalAnswer } from "./legalMarkdown";
import type { Message } from "@/types/chat";

interface AnswerPanelProps {
  message: Extract<Message, { role: "assistant" }>;
  activeCitationId?: string;
  onCitation: (messageId: string, id: string, opener: HTMLButtonElement) => void;
}

const plugins = [remarkGfm, remarkLegalAnswer];

function sectionHeading({ className, children }: { className?: string; children?: React.ReactNode }) {
  return <h3 className={className}>{children}</h3>;
}

const CitationControls = createContext<{
  activeId?: string;
  open: (id: string, opener: HTMLButtonElement) => void;
} | null>(null);

function CitationMarker({ id }: { id: string }) {
  const controls = useContext(CitationControls);
  if (!controls) return null;
  return (
    <button
      type="button"
      className="citation-marker"
      aria-label={`Mở căn cứ [${id}]`}
      aria-expanded={controls.activeId === id}
      onClick={(event) => controls.open(id, event.currentTarget)}
    >
      [{id}]
    </button>
  );
}

// Stable component types keep focused citation buttons mounted when a pane opens or closes.
const components: Components = {
  a({ node, children }) {
    const id = node?.properties.dataCitationId;
    return typeof id === "string" ? <CitationMarker id={id} /> : <>{children}</>;
  },
  img: ({ alt }) => <>{alt}</>,
  h1: sectionHeading,
  h2: sectionHeading,
  h3: sectionHeading,
  h4: sectionHeading,
  h5: sectionHeading,
  h6: sectionHeading,
  table: ({ children }) => (
    <div className="answer-table" role="region" aria-label="Bảng trong câu trả lời" tabIndex={0}>
      <table>{children}</table>
    </div>
  ),
};

export const AnswerPanel = memo(function AnswerPanel({ message, activeCitationId, onCitation }: AnswerPanelProps) {
  const [copyState, setCopyState] = useState<"idle" | "copied" | "error">("idle");
  const resetCopy = useRef<number>();
  const headingId = useId();
  const hasAnswer = Boolean(message.content.trim());

  useEffect(() => () => window.clearTimeout(resetCopy.current), []);

  async function copyAnswer() {
    window.clearTimeout(resetCopy.current);
    try {
      await navigator.clipboard.writeText(message.content);
      setCopyState("copied");
      resetCopy.current = window.setTimeout(() => setCopyState("idle"), 2200);
    } catch {
      setCopyState("error");
    }
  }

  return (
    <article className="answer-sheet" aria-labelledby={headingId} tabIndex={-1}>
      <div className="answer-header">
        <h2 id={headingId}><BookOpenText aria-hidden="true" /> Câu trả lời</h2>
        {hasAnswer && (
          <button type="button" className="button button-quiet copy-button" data-copied={copyState === "copied"} onClick={copyAnswer}>
            {copyState === "copied" ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}
            {copyState === "copied" ? "Đã sao chép" : "Sao chép"}
          </button>
        )}
      </div>

      {hasAnswer ? (
        <CitationControls.Provider value={{ activeId: activeCitationId, open: (id, opener) => onCitation(message.id, id, opener) }}>
          {message.citations.length > 0 && (
            <nav className="source-index" aria-label="Tra theo căn cứ">
              {message.citations.map(c => (
                <button type="button" key={c.id} aria-expanded={activeCitationId===c.id}
                  onClick={e=>onCitation(message.id,c.id,e.currentTarget)}>
                  <b>[{c.id}]</b>{c.isHeading && c.article ? "Tên Điều " + c.article : c.label || c.sourceLabel || "Trích dẫn"}
                </button>
              ))}
            </nav>
          )}
          <div className="answer-prose">
            <Markdown skipHtml remarkPlugins={plugins} components={components}>{message.content}</Markdown>
          </div>
        </CitationControls.Provider>
      ) : <p className="answer-note">Chưa có câu trả lời cho lượt này. Bạn có thể nhập lại câu hỏi để thử lại.</p>}

      <span className="sr-only" role="status">{copyState === "copied" ? "Đã sao chép câu trả lời." : ""}</span>
      {copyState === "error" && (
        <p className="answer-note" role="alert">Không sao chép được. Hãy chọn văn bản và sao chép thủ công.</p>
      )}
    </article>
  );
});
