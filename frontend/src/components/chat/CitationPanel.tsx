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
    <div className="w-full bg-white rounded-lg border border-[#D9E6F2] p-6 shadow-sm">
      <h3 className="text-lg font-semibold text-[#1F2937] mb-4">
        Trích dẫn ({citations.length})
      </h3>
      <div className="grid grid-cols-1 gap-3">
        {citations.map((citation, idx) => (
          <div
            key={citation.citation_id}
            className={`p-4 border-l-4 rounded-r-lg transition ${
              citation.used_in_answer
                ? "border-l-[#4A90E2] bg-[#EAF6FF]"
                : "border-l-[#D9E6F2] bg-[#F8FBFF]"
            }`}
          >
            <div className="flex items-start gap-3">
              <div className="text-[#4A90E2] font-bold text-sm min-w-fit">
                {citation.citation_id}
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-semibold text-[#1F2937] text-sm">
                  {citation.citation_label}
                </p>
                {citation.role && (
                  <p className="text-xs text-[#5B6472] mt-1 capitalize">
                    Role: {citation.role.replace(/_/g, " ")}
                  </p>
                )}
                {citation.text_preview && (
                  <p className="text-xs text-[#1F2937] mt-2 line-clamp-2">
                    {citation.text_preview}
                  </p>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
