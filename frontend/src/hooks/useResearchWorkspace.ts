"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/services/api";
import type { ConversationSummary, Message, ModelProvider } from "@/types/chat";

type LoadStatus = "loading" | "ready" | "error";

interface ModelState {
  status: LoadStatus;
  providers: ModelProvider[];
  provider: string;
  model: string;
}

export function useResearchWorkspace() {
  const [models, setModels] = useState<ModelState>({
    status: "loading", providers: [], provider: "", model: "",
  });
  const [retrieval, setRetrieval] = useState<"auto" | "links" | "text">("auto");
  const [modelAttempt, setModelAttempt] = useState(0);
  const [history, setHistory] = useState<{ status: LoadStatus; items: ConversationSummary[] }>({
    status: "loading", items: [],
  });
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [pendingQuestion, setPendingQuestion] = useState("");
  const [opening, setOpening] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [openFailure, setOpenFailure] = useState<ConversationSummary | null>(null);
  const [sendFailed, setSendFailed] = useState(false);
  const [hasLocalAnswer, setHasLocalAnswer] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  const [historyFeedback, setHistoryFeedback] = useState("");

  const historyRequest = useRef<AbortController | null>(null);
  const operationInProgress = useRef(false);
  const localTurn = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    api.getModels(controller.signal).then((providers) => {
      if (controller.signal.aborted) return;
      setModels((current) => {
        // The API places the configured provider and preferred models first.
        const provider = providers.find(({ id }) => id === current.provider) ?? providers[0];
        const model = provider?.models.includes(current.model) ? current.model : provider?.models[0];
        return { status: "ready", providers, provider: provider?.id ?? "", model: model ?? "" };
      });
    }).catch(() => {
      if (!controller.signal.aborted) setModels((current) => ({ ...current, status: "error" }));
    });
    return () => controller.abort();
  }, [modelAttempt]);

  const refreshHistory = useCallback(async () => {
    historyRequest.current?.abort();
    const controller = new AbortController();
    historyRequest.current = controller;
    setHistory((current) => ({ ...current, status: "loading" }));
    try {
      const items = await api.listConversations(controller.signal);
      if (!controller.signal.aborted) setHistory({ status: "ready", items });
    } catch {
      if (!controller.signal.aborted) setHistory((current) => ({ ...current, status: "error" }));
    }
  }, []);

  useEffect(() => {
    void refreshHistory();
    return () => historyRequest.current?.abort();
  }, [refreshHistory]);

  function retryModels() {
    setModels((current) => ({ ...current, status: "loading" }));
    setModelAttempt((attempt) => attempt + 1);
  }

  function selectProvider(id: string) {
    const model = models.providers.find((provider) => provider.id === id)?.models[0];
    if (model) setModels((current) => ({ ...current, provider: id, model }));
  }

  function selectModel(model: string) {
    setModels((current) => ({ ...current, model }));
  }

  function resetConversation() {
    setConversationId(null);
    setMessages([]);
    setOpenFailure(null);
    setSendFailed(false);
    setHasLocalAnswer(false);
  }

  function newConversation() {
    if (operationInProgress.current) return false;
    resetConversation();
    setHistoryFeedback("");
    setAnnouncement("Đã mở cuộc trò chuyện mới.");
    return true;
  }

  async function openConversation(item: ConversationSummary) {
    if (operationInProgress.current) return false;
    operationInProgress.current = true;
    setOpening(true);
    setOpenFailure(null);
    setHistoryFeedback("");
    setAnnouncement("Đang mở cuộc trò chuyện.");
    try {
      const result = await api.getConversation(item.id);
      setConversationId(result.id);
      setMessages(result.messages);
      setSendFailed(false);
      setHasLocalAnswer(false);
      setAnnouncement(`Đã mở cuộc trò chuyện ${item.title}.`);
      return true;
    } catch {
      setOpenFailure(item);
      setAnnouncement("");
      return false;
    } finally {
      operationInProgress.current = false;
      setOpening(false);
    }
  }

  async function removeConversation(item: ConversationSummary) {
    if (operationInProgress.current) return false;
    operationInProgress.current = true;
    setDeleting(true);
    try {
      await api.deleteConversation(item.id);
      historyRequest.current?.abort();
      setHistory((current) => ({ ...current, items: current.items.filter(({ id }) => id !== item.id) }));
      if (item.id === conversationId) resetConversation();
      if (openFailure?.id === item.id) setOpenFailure(null);
      setHistoryFeedback(`Đã xóa “${item.title}”.`);
      void refreshHistory();
      return true;
    } catch {
      return false;
    } finally {
      operationInProgress.current = false;
      setDeleting(false);
    }
  }

  const modelReady = models.status === "ready" && Boolean(models.model);

  async function sendQuestion() {
    const question = draft.trim();
    if (!question || !modelReady || operationInProgress.current) return;

    operationInProgress.current = true;
    setPendingQuestion(question);
    setSendFailed(false);
    setOpenFailure(null);
    setAnnouncement("Đang tra cứu điều luật và soạn câu trả lời.");
    try {
      const result = await api.chat({
        conversation_id: conversationId,
        query: question,
        provider: models.provider,
        model: models.model,
        max_chunks: 4,
        stream: false,
        debug: false,
        temperature: 0.0,
        max_tokens: 1024,
        retrieval,
      });
      if (result.conversationId) setConversationId(result.conversationId);
      if (!result.answer) {
        setSendFailed(true);
        setAnnouncement("");
        if (result.conversationId) void refreshHistory();
        return;
      }

      const turn = ++localTurn.current;
      const answer = result.answer;
      setMessages((current) => [
        ...current,
        { id: `local-question-${turn}`, role: "user", content: question },
        { id: `local-answer-${turn}`, role: "assistant", content: answer, citations: result.citations },
      ]);
      setDraft("");
      setHasLocalAnswer(true);
      setAnnouncement("Đã có câu trả lời.");
      void refreshHistory();
    } catch {
      setSendFailed(true);
      setAnnouncement("");
    } finally {
      operationInProgress.current = false;
      setPendingQuestion("");
    }
  }

  return {
    retrieval, setRetrieval, models, modelReady, retryModels, selectProvider, selectModel,
    history, historyFeedback, refreshHistory, conversationId, messages, draft, setDraft,
    newConversation, openConversation, removeConversation, sendQuestion,
    pendingQuestion, opening, deleting, openFailure, sendFailed, hasLocalAnswer, announcement,
  };
}
