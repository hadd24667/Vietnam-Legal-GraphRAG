"use client";

import { ChevronDown, LoaderCircle } from "lucide-react";
import type { ModelProvider } from "@/types/chat";

interface ModelSelectorProps {
  providers: ModelProvider[];
  provider: string;
  model: string;
  status: "loading" | "ready" | "error";
  onProviderChange: (provider: string) => void;
  onModelChange: (model: string) => void;
  onRetry: () => void;
  disabled: boolean;
}

function providerLabel(id: string) {
  switch (id.toLowerCase()) {
    case "local": return "Tra cứu tại máy";
    case "9router": return "9Router";
    case "groq": return "Groq";
    case "ollama": return "Ollama";
    default: return id;
  }
}

export function ModelSelector({
  providers, provider, model, status, onProviderChange, onModelChange, onRetry, disabled,
}: ModelSelectorProps) {
  if (status === "loading") {
    return <p className="status-line" role="status"><LoaderCircle className="spinner" aria-hidden="true" /> Đang tải mô hình…</p>;
  }

  if (status === "error" || !providers.length) {
    return (
      <div className="model-empty">
        <p role="alert">
          {status === "error"
            ? "Không tải được danh sách mô hình. Hãy kiểm tra kết nối rồi tải lại."
            : "Chưa có mô hình khả dụng. Hãy kiểm tra cấu hình dịch vụ mô hình rồi tải lại."}
        </p>
        <button type="button" className="button button-quiet" onClick={onRetry}>Tải lại mô hình</button>
      </div>
    );
  }

  const available = providers.find(({ id }) => id === provider)?.models ?? [];
  return (
    <div className="model-options">
      <div>
        <label className="field-label" htmlFor="llm-provider">Nhà cung cấp</label>
        <div className="select-field">
          <select
            id="llm-provider"
            value={provider}
            disabled={disabled}
            onChange={(event) => onProviderChange(event.target.value)}
          >
            {providers.map(({ id }) => <option key={id} value={id}>{providerLabel(id)}</option>)}
          </select>
          <ChevronDown aria-hidden="true" />
        </div>
      </div>
      <fieldset className="model-field" disabled={disabled}>
        <legend className="field-label">Mô hình trả lời</legend>
        <div className="model-list">
          {available.map((name) => (
            <label className="model-option" key={name}>
              <input type="radio" name="llm-model" value={name} checked={name === model} onChange={() => onModelChange(name)} />
              <span>{name}</span>
            </label>
          ))}
        </div>
      </fieldset>
    </div>
  );
}
