/**
 * Debug panel component - collapsed by default.
 */

"use client";

import { useState } from "react";
import { ChatResponse } from "@/types/chat";

interface DebugPanelProps {
  response: ChatResponse | null;
}

export function DebugPanel({ response }: DebugPanelProps) {
  const [isOpen, setIsOpen] = useState(false);

  if (!response) return null;

  return (
    <section className="w-full overflow-hidden rounded-2xl border border-[#D8E5F2] bg-white/80 shadow-sm">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left transition hover:bg-[#F8FBFF] sm:px-6"
      >
        <div>
          <h3 className="text-base font-semibold text-[#334155]">Debug Info</h3>
          <p className="mt-1 text-sm text-[#667085]">
            Retrieval timing, focus metadata, request diagnostics
          </p>
        </div>
        <span
          className={`text-sm font-semibold text-[#2F80D1] transition ${
            isOpen ? "rotate-180" : ""
          }`}
        >
          ▼
        </span>
      </button>

      {isOpen && (
        <div className="space-y-5 border-t border-[#E0EBF6] bg-[#F8FBFF] px-5 py-5 sm:px-6">
          {response.focus_summary && (
            <div className="rounded-xl border border-[#E0EBF6] bg-white p-4">
              <p className="mb-3 text-sm font-semibold text-[#12324D]">
                Legal Focus
              </p>
              <div className="grid gap-2 text-sm leading-6 text-[#5B6472] sm:grid-cols-2">
                {response.focus_summary.legal_focus_label && (
                  <p>
                    <span className="font-semibold text-[#334155]">Focus:</span>{" "}
                    {response.focus_summary.legal_focus_label}
                  </p>
                )}
                {response.focus_summary.circumstance && (
                  <p>
                    <span className="font-semibold text-[#334155]">
                      Circumstance:
                    </span>{" "}
                    {response.focus_summary.circumstance}
                  </p>
                )}
              </div>
            </div>
          )}

          {response.timing && (
            <div className="rounded-xl border border-[#E0EBF6] bg-white p-4">
              <p className="mb-3 text-sm font-semibold text-[#12324D]">
                Timing
              </p>
              <div className="grid gap-2 font-mono text-xs leading-6 text-[#475569] sm:grid-cols-2 lg:grid-cols-3">
                {Object.entries(response.timing).map(([key, value]) => (
                  <p key={key} className="rounded-lg bg-[#F8FBFF] px-3 py-2">
                    <span className="font-semibold">{key}:</span>{" "}
                    {typeof value === "number" ? value.toFixed(2) : value}
                  </p>
                ))}
              </div>
            </div>
          )}

          <div className="rounded-xl border border-[#E0EBF6] bg-white p-4">
            <p className="mb-3 text-sm font-semibold text-[#12324D]">
              Metadata
            </p>
            <div className="grid gap-2 font-mono text-xs leading-6 text-[#475569] sm:grid-cols-2">
              <p>
                <span className="font-semibold">Request ID:</span>{" "}
                {response.request_id}
              </p>
              <p>
                <span className="font-semibold">Provider:</span>{" "}
                {response.provider}
              </p>
              <p>
                <span className="font-semibold">Model:</span> {response.model}
              </p>
              {response.timestamp && (
                <p>
                  <span className="font-semibold">Timestamp:</span>{" "}
                  {new Date(response.timestamp).toLocaleString("vi-VN")}
                </p>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
