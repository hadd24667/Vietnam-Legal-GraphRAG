/**
 * Citation display panel component.
 */

"use client";

import { Citation } from "@/types/chat";

interface CitationPanelProps {
  citations: Citation[];
}

export function CitationPanel({ citations }: CitationPanelProps) {
  if (!citations || citations.length === 0) {
    return null;
  }

  return (
    <section className="w-full rounded-2xl border border-[#CFE0F2] bg-white/95 p-5 shadow-[0_14px_40px_rgba(42,93,143,0.08)] sm:p-6">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3 border-b border-[#E0EBF6] pb-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.08em] text-[#2F80D1]">
            Nguồn trích dẫn
          </p>
          <h3 className="mt-1 text-xl font-bold text-[#12324D]">
            Citations ({citations.length})
          </h3>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4">
        {citations.map((citation) => {
          const sourceText = citation.text || citation.text_preview;

          return (
            <article
              key={`${citation.citation_id}-${citation.chunk_id || citation.citation_label}`}
              className={`rounded-2xl border p-4 transition hover:-translate-y-0.5 hover:shadow-[0_12px_28px_rgba(42,93,143,0.10)] ${
                citation.used_in_answer
                  ? "border-[#B9D9F4] bg-[#F0F8FF]"
                  : "border-[#E0EBF6] bg-[#F8FBFF]"
              }`}
            >
              <div className="flex items-start gap-4">
                <div className="inline-flex min-w-11 justify-center rounded-full bg-[#DCEEFF] px-3 py-1 text-sm font-bold text-[#1E6FB8]">
                  {citation.citation_id}
                </div>

                <div className="min-w-0 flex-1">
                  <h4 className="text-base font-semibold leading-6 text-[#12324D]">
                    {citation.citation_label || "Không rõ nhãn trích dẫn"}
                  </h4>

                  <div className="mt-2 flex flex-wrap gap-2 text-xs font-medium text-[#667085]">
                    {citation.role && (
                      <span className="rounded-full border border-[#D8E5F2] bg-white px-2.5 py-1">
                        role: {citation.role.replace(/_/g, " ")}
                      </span>
                    )}
                    {citation.chunk_id && (
                      <span className="rounded-full border border-[#D8E5F2] bg-white px-2.5 py-1">
                        {citation.chunk_id}
                      </span>
                    )}
                  </div>

                  {sourceText && (
                    <p className="mt-3 whitespace-pre-wrap text-[15px] leading-7 text-[#334155]">
                      {sourceText}
                    </p>
                  )}
                </div>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
