/**
 * Model and provider selector component.
 */

"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "@/services/api";
import type { ModelsResponse } from "@/types/chat";

interface ModelSelectorProps {
  provider: string;
  model: string;
  onProviderChange: (provider: string) => void;
  onModelChange: (model: string) => void;
  disabled: boolean;
}

const FALLBACK_MODELS: ModelsResponse = {
  providers: {
    groq: ["llama-3.3-70b-versatile"],
    ollama: ["qwen2.5:7b"],
  },
};

export function ModelSelector({
  provider,
  model,
  onProviderChange,
  onModelChange,
  disabled,
}: ModelSelectorProps) {
  const [models, setModels] = useState<ModelsResponse>(FALLBACK_MODELS);

  useEffect(() => {
    let mounted = true;

    api
      .getModels()
      .then((result) => {
        if (mounted && result.providers && Object.keys(result.providers).length > 0) {
          setModels(result);
        }
      })
      .catch((error) => {
        console.error("Failed to load models:", error);
      });

    return () => {
      mounted = false;
    };
  }, []);

  const providers = useMemo(() => Object.keys(models.providers), [models]);

  const availableModels = useMemo(
    () => models.providers[provider] || [],
    [models, provider]
  );

  useEffect(() => {
    if (availableModels.length > 0 && !availableModels.includes(model)) {
      onModelChange(availableModels[0]);
    }
  }, [availableModels, model, onModelChange]);

  const selectClassName =
    "w-full rounded-xl border border-[#CFE0F2] bg-white px-3.5 py-3 text-base text-[#1F2937] transition focus:border-[#2F80D1] focus:outline-none focus:ring-4 focus:ring-[#DCEEFF] disabled:cursor-not-allowed disabled:bg-[#F4F7FB] disabled:text-[#667085]";

  return (
    <div className="grid gap-4 md:grid-cols-[minmax(180px,0.7fr)_minmax(240px,1.3fr)]">
      <div>
        <label className="mb-2 block text-sm font-semibold text-[#334155]">
          Provider
        </label>
        <select
          value={provider}
          onChange={(event) => onProviderChange(event.target.value)}
          disabled={disabled}
          className={selectClassName}
        >
          {providers.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </div>

      <div>
        <label className="mb-2 block text-sm font-semibold text-[#334155]">
          Model
        </label>
        <select
          value={model}
          onChange={(event) => onModelChange(event.target.value)}
          disabled={disabled || availableModels.length === 0}
          className={selectClassName}
        >
          {availableModels.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </div>
    </div>
  );
}
