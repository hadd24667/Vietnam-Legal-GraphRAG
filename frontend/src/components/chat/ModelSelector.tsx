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

  return (
    <div className="flex items-end gap-4">
      <div className="flex-1">
        <label className="mb-2 block text-sm font-semibold text-[#1F2937]">
          Provider
        </label>
        <select
          value={provider}
          onChange={(event) => onProviderChange(event.target.value)}
          disabled={disabled}
          className="w-full rounded-lg border border-[#D9E6F2] bg-white px-3 py-2 text-[#1F2937] transition focus:border-transparent focus:outline-none focus:ring-2 focus:ring-[#4A90E2] disabled:opacity-50"
        >
          {providers.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </div>

      <div className="flex-1">
        <label className="mb-2 block text-sm font-semibold text-[#1F2937]">
          Model
        </label>
        <select
          value={model}
          onChange={(event) => onModelChange(event.target.value)}
          disabled={disabled || availableModels.length === 0}
          className="w-full rounded-lg border border-[#D9E6F2] bg-white px-3 py-2 text-[#1F2937] transition focus:border-transparent focus:outline-none focus:ring-2 focus:ring-[#4A90E2] disabled:opacity-50"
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
