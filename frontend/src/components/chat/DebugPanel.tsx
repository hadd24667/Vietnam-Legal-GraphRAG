/**
 * Debug panel component - collapsible.
 */

"use client";

import { useState } from "react";
import { ChatResponse, FocusSummary } from "@/types/chat";

interface DebugPanelProps {
  response: ChatResponse | null;
}

export function DebugPanel({ response }: DebugPanelProps) {
  const [isOpen, setIsOpen] = useState(false);

  if (!response) return null;

  return (
    <div className="w-full bg-white rounded-lg border border-[#D9E6F2] shadow-sm overflow-hidden">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-full px-6 py-4 flex items-center justify-between hover:bg-[#F8FBFF] transition"
      >
        <h3 className="text-lg font-semibold text-[#1F2937]">Debug Info</h3>
        <span className={`text-[#4A90E2] transition ${isOpen ? "rotate-180" : ""}`}>
          ▼
        </span>
      </button>

      {isOpen && (
        <div className="border-t border-[#D9E6F2] px-6 py-4 space-y-4 bg-[#F8FBFF]">
          {/* Focus Summary */}
          {response.focus_summary && (
            <div>
              <p className="font-semibold text-[#1F2937] text-sm mb-2">
                Legal Focus
              </p>
              <div className="text-xs text-[#5B6472] space-y-1">
                {response.focus_summary.legal_focus_label && (
                  <p>
                    <span className="font-semibold">Focus:</span>{" "}
                    {response.focus_summary.legal_focus_label}
                  </p>
                )}
                {response.focus_summary.circumstance && (
                  <p>
                    <span className="font-semibold">Circumstance:</span>{" "}
                    {response.focus_summary.circumstance}
                  </p>
                )}
              </div>
            </div>
          )}

          {/* Timing */}
          {response.timing && (
            <div>
              <p className="font-semibold text-[#1F2937] text-sm mb-2">
                Timing (seconds)
              </p>
              <div className="text-xs text-[#5B6472] space-y-1">
                {Object.entries(response.timing).map(([key, value]) => (
                  <p key={key}>
                    <span className="font-semibold">{key}:</span>{" "}
                    {typeof value === "number" ? value.toFixed(2) : value}
                  </p>
                ))}
              </div>
            </div>
          )}

          {/* Metadata */}
          <div>
            <p className="font-semibold text-[#1F2937] text-sm mb-2">
              Metadata
            </p>
            <div className="text-xs text-[#5B6472] space-y-1">
              <p>
                <span className="font-semibold">Request ID:</span> {response.request_id}
              </p>
              <p>
                <span className="font-semibold">Provider:</span> {response.provider}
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
    </div>
  );
}
