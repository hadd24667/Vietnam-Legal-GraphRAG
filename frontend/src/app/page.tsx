"use client";

import { ArrowUpRight, BookOpen, LoaderCircle, X, Shuffle } from "lucide-react";
import { Codebook } from "@/components/chat/Codebook";
import data from "@/components/chat/references.json";
import { useCallback, useEffect, useRef, useState } from "react";
import { AnswerPanel } from "@/components/chat/AnswerPanel";
import { ChatInput } from "@/components/chat/ChatInput";
import { CitationPanel } from "@/components/chat/CitationPanel";
import { ConversationSidebar } from "@/components/chat/ConversationSidebar";
import { ModelSelector } from "@/components/chat/ModelSelector";
import { AppHeader } from "@/components/layout/AppHeader";
import { MainContainer } from "@/components/layout/MainContainer";
import { WorkspaceDialog } from "@/components/layout/WorkspaceDialog";
import { useResearchWorkspace } from "@/hooks/useResearchWorkspace";
import type { ConversationSummary, EvidenceSelection } from "@/types/chat";

import { AtlasPreview, ReferenceAtlas, referenceFor, type AtlasState } from "@/components/chat/ReferenceAtlas";
import { useGSAP } from "@gsap/react";
import gsap from "gsap";

const linkCount = Object.values(data.edges).flat().length;
const suggestions = [
  "Trộm cắp có tổ chức thì bị xử lý thế nào?",
  "Hình phạt bổ sung của tội lừa đảo chiếm đoạt tài sản gồm những gì?",
  "Cướp tài sản theo khoản 1 Điều 168 bị phạt tù bao lâu?",
  "Điều 59 dẫn chiếu đến những khoản nào của Điều 54?",
  "Thế nào là phòng vệ chính đáng?",
  "Điều 51 quy định những tình tiết giảm nhẹ nào?",
];

type Drawer = { name: "history" | "evidence"; opener: HTMLElement };

function Question({ text }: { text: string }) {
  return (
    <section className="question-entry" aria-label="Câu hỏi">
      <p className="question-label">Câu hỏi</p>
      <p className="question-text">{text}</p>
    </section>
  );
}

export default function Home() {
  const work = useResearchWorkspace();
  const [group, setGroup] = useState(0);
  const [atlas, setAtlas] = useState<AtlasState | null>(null);
  const [pinned, setPinned] = useState(false);
  const [desktop, setDesktop] = useState(false);
  const [drawer, setDrawer] = useState<Drawer | null>(null);
  const [settingsOpener, setSettingsOpener] = useState<HTMLElement | null>(null);
  const [selection, setSelection] = useState<EvidenceSelection | null>(null);
  const [filter, setFilter] = useState("");
  const [deletion, setDeletion] = useState<{
    item: ConversationSummary;
    opener: HTMLElement;
    fallback: HTMLElement | null;
  } | null>(null);
  const [deleteFailed, setDeleteFailed] = useState(false);

  const shell = useRef<HTMLDivElement>(null);
  const textarea = useRef<HTMLTextAreaElement>(null);
  const composer = useRef<HTMLDivElement>(null);
  const latest = useRef<HTMLDivElement>(null);
  const evidenceHeading = useRef<HTMLHeadingElement>(null);
  const evidenceBody = useRef<HTMLDivElement>(null);
  const citationOpener = useRef<HTMLElement | null>(null);

  const sending = Boolean(work.pendingQuestion);
  const locked = sending || work.opening || work.deleting;
  const welcome = work.messages.length === 0 && !sending;
  const evidenceVisible = desktop || drawer?.name === "evidence";
  const message = work.messages.find(({ id }) => id === selection?.messageId);
  const citation =
    message?.role === "assistant" ? message.citations.find(({ id }) => id === selection?.citationId) : undefined;

  useEffect(() => {
    const query = window.matchMedia("(min-width: 70rem)");
    function updateLayout() {
      setDesktop(query.matches);
      if (query.matches) setDrawer(null);
    }
    updateLayout();
    query.addEventListener("change", updateLayout);
    return () => query.removeEventListener("change", updateLayout);
  }, []);

  useEffect(() => {
    const viewport = window.visualViewport;
    const element = shell.current;
    if (!viewport || !element) return;

    function updateViewport() {
      if (!viewport || !element) return;
      // Some mobile browsers shrink only the visual viewport when the keyboard opens.
      if (viewport.scale === 1 && viewport.height < window.innerHeight - 1) {
        element.style.setProperty("--visible-height", `${viewport.height}px`);
      } else {
        element.style.removeProperty("--visible-height");
      }
    }
    updateViewport();
    viewport.addEventListener("resize", updateViewport);
    return () => viewport.removeEventListener("resize", updateViewport);
  }, []);

  useEffect(() => {
    if (!latest.current) return;
    const focusAnswer =
      work.hasLocalAnswer &&
      !sending &&
      (document.activeElement === document.body || composer.current?.contains(document.activeElement));
    const question = latest.current.previousElementSibling;
    const includeQuestion =
      !sending &&
      question?.querySelector(".question-entry") &&
      question.clientHeight < (latest.current.closest(".thread-scroll")?.clientHeight ?? 0) / 3;
    (includeQuestion && question ? question : latest.current).scrollIntoView({ block: "start" });
    if (focusAnswer) latest.current.querySelector("article")?.focus({ preventScroll: true });
  }, [work.messages, work.pendingQuestion, work.hasLocalAnswer, sending]);

  useEffect(() => {
    if (!desktop || !selection) return;
    if (evidenceBody.current) evidenceBody.current.scrollTop = 0;
    evidenceHeading.current?.focus({ preventScroll: true });
  }, [desktop, selection]);

  const openEvidence = useCallback(
    (messageId: string, citationId: string, opener: HTMLButtonElement) => {
      citationOpener.current = opener;
      setSelection({ messageId, citationId });
      if (!desktop) setDrawer({ name: "evidence", opener });
    },
    [desktop],
  );

  function closeEvidence() {
    setSelection(null);
    citationOpener.current?.focus({ preventScroll: true });
  }

  function fillDraft(question: string) {
    work.setDraft(question);
    textarea.current?.focus();
  }

  function goHome() {
    if (!welcome && !work.newConversation()) return;
    setSelection(null);
    setDrawer(null);
    setPinned(false);
    requestAnimationFrame(() => {
      const main = shell.current?.querySelector<HTMLElement>("#research");
      main?.scrollTo({ top: 0 });
      main?.focus({ preventScroll: true });
    });
  }

  function startConversation() {
    if (!work.newConversation()) return;
    setSelection(null);
    setDrawer(null);
    requestAnimationFrame(() => textarea.current?.focus());
  }

  async function openConversation(item: ConversationSummary) {
    setDrawer(null);
    if (await work.openConversation(item)) setSelection(null);
  }

  async function confirmDelete() {
    if (!deletion || work.deleting) return;
    setDeleteFailed(false);
    if (await work.removeConversation(deletion.item)) {
      if (work.conversationId === deletion.item.id) setSelection(null);
      setDeletion(null);
    } else {
      setDeleteFailed(true);
    }
  }

  function renderHistory() {
    return (
      <ConversationSidebar
        conversations={work.history.items}
        activeId={work.conversationId}
        status={work.history.status}
        feedback={work.historyFeedback}
        locked={locked}
        filter={filter}
        onFilter={setFilter}
        onNew={startConversation}
        onSelect={(item) => void openConversation(item)}
        onDelete={(item, opener) => {
          setDeleteFailed(false);
          setDeletion({
            item,
            opener,
            fallback: opener.closest(".history-content")?.querySelector("input") ?? null,
          });
        }}
        onRetry={() => void work.refreshHistory()}
      />
    );
  }

  const path = [citation?.article, citation?.clause, citation?.point].filter(Boolean).join("/");
  const evidence = (
    <>
      <CitationPanel citationId={selection?.citationId} citation={citation} />
      {referenceFor(path) && <AtlasPreview open={setAtlas} origin={path} />}
    </>
  );

  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add("(prefers-reduced-motion: no-preference)", () => {
        const pane = shell.current?.querySelector(".evidence-detail");
        if (pane) gsap.from(pane, { opacity: 0, x: 16, duration: 0.3, clearProps: "opacity,transform" });
      });
      return () => media.revert();
    },
    { scope: shell, dependencies: [selection, desktop, drawer], revertOnUpdate: true },
  );

  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add("(prefers-reduced-motion: no-preference)", () => {
        if (latest.current)
          gsap.from(latest.current, { opacity: 0, y: 8, duration: 0.24, clearProps: "opacity,transform" });
      });
      return () => media.revert();
    },
    { scope: shell, dependencies: [work.messages, sending], revertOnUpdate: true },
  );

  return (
    <div
      className="research-app"
      ref={shell}
      data-pin={desktop && pinned}
      data-evidence={desktop && !welcome && !!selection}
    >
      <AppHeader
        onHistory={(opener) => (desktop ? setPinned(!pinned) : setDrawer({ name: "history", opener }))}
        onAtlas={setAtlas}
        welcome={welcome}
        onHome={goHome}
        newSearch={startConversation}
        locked={locked}
        pinned={desktop && pinned}
        onEvidence={(opener) => setDrawer({ name: "evidence", opener })}
        onSettings={setSettingsOpener}
      />
      <p className="sr-only" role="status">
        {work.announcement}
      </p>

      <MainContainer>
        <aside className="history-rail desktop-panel" aria-labelledby="history-title">
          <div className="rail-heading">
            <h2 id="history-title">Lịch sử</h2>
          </div>
          {renderHistory()}
        </aside>

        <main id="research" className={`reading-area${welcome ? " reading-welcome" : ""}`} tabIndex={-1}>
          <div className={welcome ? "landing" : "conversation-layout"}>
            {welcome && (
              <div className="intro">
                <div className="kicker">
                  <i />
                  Tra cứu pháp luật
                </div>
                <h1>
                  Bộ luật <em>Hình sự</em>
                </h1>
                <a className="edition" href={data.spans["59"].url.split("#")[0]} target="_blank" rel="noreferrer">
                  <BookOpen />
                  Bản hợp nhất 135/VBHN-VPQH · 2025 <ArrowUpRight />
                </a>
              </div>
            )}

            {!welcome && (
              <div className="thread-scroll">
                <div className="reading-width thread">
                  <h1 className="sr-only">Cuộc trò chuyện tra cứu</h1>
                  {work.messages.map((item, index) => (
                    <div
                      className="thread-entry"
                      key={item.id}
                      ref={index === work.messages.length - 1 && !sending ? latest : undefined}
                    >
                      {item.role === "user" ? (
                        <Question text={item.content} />
                      ) : (
                        <AnswerPanel
                          message={item}
                          activeCitationId={
                            evidenceVisible && selection?.messageId === item.id ? selection.citationId : undefined
                          }
                          onCitation={openEvidence}
                        />
                      )}
                    </div>
                  ))}
                  {sending && (
                    <div className="thread-entry" ref={latest}>
                      <Question text={work.pendingQuestion} />
                      <p className="status-line generation-progress">
                        <LoaderCircle className="spinner" aria-hidden="true" />
                        Đang tra cứu điều luật và soạn câu trả lời…
                      </p>
                    </div>
                  )}
                </div>
              </div>
            )}

            <div className="composer-dock" ref={composer}>
              <div className="reading-width">
                {work.opening && (
                  <p className="status-line composer-notice">
                    <LoaderCircle className="spinner" aria-hidden="true" /> Đang mở cuộc trò chuyện…
                  </p>
                )}
                {work.openFailure && (
                  <div className="composer-notice notice-error">
                    <p role="alert">Không mở được cuộc trò chuyện “{work.openFailure.title}”.</p>
                    <button
                      type="button"
                      className="button button-quiet"
                      onClick={() => work.openFailure && void openConversation(work.openFailure)}
                    >
                      Thử mở lại
                    </button>
                  </div>
                )}
                {work.sendFailed && (
                  <p className="composer-notice notice-error" role="alert">
                    Chưa nhận được câu trả lời. Bản nháp vẫn còn, bạn có thể gửi lại.
                  </p>
                )}
                {work.hasLocalAnswer && work.history.status === "error" && (
                  <div className="composer-notice notice-error">
                    <p role="alert">Câu trả lời đã có. Chưa cập nhật được danh sách lịch sử.</p>
                    <button
                      type="button"
                      className="button button-quiet"
                      onClick={() => void work.refreshHistory()}
                    >
                      Tải lại lịch sử
                    </button>
                  </div>
                )}
                {(work.models.status === "ready" && !work.modelReady) || work.models.status === "error" ? (
                  <div className="composer-notice notice-error">
                    <p role="alert">
                      {work.models.status === "error"
                        ? "Chưa tải được mô hình trả lời."
                        : "Chưa có mô hình khả dụng."}
                    </p>
                    <button type="button" className="button button-quiet" onClick={work.retryModels}>
                      Tải lại mô hình
                    </button>
                  </div>
                ) : work.models.status === "loading" && work.draft.trim() ? (
                  <p className="status-line composer-notice" role="status">
                    <LoaderCircle className="spinner" aria-hidden="true" /> Đang tải mô hình…
                  </p>
                ) : null}
                <ChatInput
                  retrieval={work.retrieval}
                  onRetrieval={work.setRetrieval}
                  openSettings={setSettingsOpener}
                  provider={work.models.provider}
                  model={work.models.model}
                  inputRef={textarea}
                  value={work.draft}
                  onChange={work.setDraft}
                  onSubmit={() => {
                    setSelection(null);
                    void work.sendQuestion();
                  }}
                  sending={sending}
                  sendDisabled={!work.modelReady || locked}
                />
                <p id="question-context" className="question-context">
                  {work.models.provider === "local"
                    ? "Tra cứu tại máy · Chỉ hiển thị trích đoạn"
                    : "Hãy đối chiếu câu trả lời với văn bản gốc trước khi áp dụng."}
                </p>
              </div>
            </div>

            {welcome && (
              <>
                <section className="suggestions" aria-labelledby="suggestions-title">
                  <div className="sample-head">
                    <h2 id="suggestions-title">Câu hỏi gợi ý</h2>
                    <button
                      type="button"
                      aria-label="Đổi câu hỏi gợi ý"
                      title="Đổi câu hỏi gợi ý"
                      onClick={() => setGroup(1 - group)}
                    >
                      <Shuffle />
                    </button>
                  </div>
                  <ul key={group}>
                    {suggestions.slice(group * 3, group * 3 + 3).map((question, i) => (
                      <li key={question}>
                        <button type="button" onClick={() => fillDraft(question)}>
                          <i>0{i + 1}</i>
                          <span>{question}</span>
                          <ArrowUpRight aria-hidden="true" />
                        </button>
                      </li>
                    ))}
                  </ul>
                </section>
                <Codebook open={setAtlas} draft={work.draft} compose={fillDraft} disabled={locked} />
                <footer className="data-line">
                  <span>
                    <i />
                    {data.articles.length} điều luật
                  </span>
                  <button
                    type="button"
                    onClick={(e) => setAtlas({ origin: "59", selected: "59", opener: e.currentTarget })}
                  >
                    <i />
                    {linkCount} dẫn chiếu
                  </button>
                  <span>Kéo để xoay sách · Chọn trang để đọc</span>
                </footer>
              </>
            )}
          </div>
        </main>

        <aside
          className="evidence-rail desktop-panel"
          aria-labelledby="evidence-title"
          onKeyDown={(event) => {
            if (event.key === "Escape" && selection) closeEvidence();
          }}
        >
          <div className="rail-heading">
            <h2 id="evidence-title" tabIndex={-1} ref={evidenceHeading}>
              Căn cứ
            </h2>
            {selection && (
              <button
                type="button"
                className="button icon-button"
                aria-label="Đóng căn cứ"
                onClick={closeEvidence}
              >
                <X aria-hidden="true" />
              </button>
            )}
          </div>
          <div className="evidence-scroll" ref={evidenceBody} tabIndex={selection ? 0 : undefined}>
            {evidence}
          </div>
        </aside>
      </MainContainer>

      {drawer && (
        <WorkspaceDialog
          title={drawer.name === "history" ? "Lịch sử" : "Căn cứ"}
          variant={drawer.name}
          opener={drawer.opener}
          onDismiss={() => setDrawer(null)}
        >
          {drawer.name === "history" ? renderHistory() : evidence}
        </WorkspaceDialog>
      )}

      {settingsOpener && (
        <WorkspaceDialog
          title="Cài đặt mô hình"
          variant="settings"
          opener={settingsOpener}
          onDismiss={() => setSettingsOpener(null)}
        >
          <ModelSelector
            {...work.models}
            disabled={sending}
            onProviderChange={work.selectProvider}
            onModelChange={work.selectModel}
            onRetry={work.retryModels}
          />
          <fieldset className="model-field retrieval-options" disabled={sending}>
            <legend className="field-label">Cách tra cứu</legend>
            {(
              [
                ["auto", "Tự động", "Tra thêm dẫn chiếu trực tiếp khi cần giải thích, so sánh hoặc khi bạn yêu cầu."],
                ["text", "Chỉ tìm theo câu hỏi", "Ưu tiên các đoạn khớp với nội dung bạn hỏi."],
                ["links", "Theo dẫn chiếu", "Ưu tiên thêm các khoản được dẫn trực tiếp từ các điều khoản đang xét."],
              ] as const
            ).map(([value, label, note]) => (
              <label className="model-option" key={value}>
                <input
                  type="radio"
                  name="retrieval"
                  checked={work.retrieval === value}
                  onChange={() => work.setRetrieval(value)}
                />
                <span>
                  {label}
                  <small>{note}</small>
                </span>
              </label>
            ))}
          </fieldset>
          <p className="answer-note">
            Khi cần soạn câu trả lời, mô hình đã chọn sẽ nhận câu hỏi và các đoạn luật. Chọn tra cứu tại máy để chỉ
            đọc văn bản.
          </p>
        </WorkspaceDialog>
      )}

      {atlas && (
        <ReferenceAtlas
          initial={atlas}
          close={() => setAtlas(null)}
          disabled={locked}
          hasDraft={!!work.draft.trim()}
          insert={(q) => {
            setAtlas(null);
            setDrawer(null);
            requestAnimationFrame(() => fillDraft(q));
          }}
        />
      )}

      {deletion && (
        <WorkspaceDialog
          title="Xóa cuộc trò chuyện?"
          variant="confirm"
          opener={deletion.opener}
          fallbackFocus={deletion.fallback}
          description={`“${deletion.item.title}” sẽ bị xóa khỏi lịch sử.`}
          locked={work.deleting}
          onDismiss={() => setDeletion(null)}
        >
          {deleteFailed && (
            <p className="notice-error" role="alert">
              Chưa xóa được cuộc trò chuyện. Hãy thử lại.
            </p>
          )}
          <div className="dialog-actions">
            <button
              type="button"
              className="button button-quiet"
              disabled={work.deleting}
              onClick={() => setDeletion(null)}
            >
              Hủy
            </button>
            <button
              type="button"
              className="button button-danger"
              disabled={work.deleting}
              onClick={() => void confirmDelete()}
            >
              {work.deleting ? "Đang xóa…" : "Xóa cuộc trò chuyện"}
            </button>
          </div>
        </WorkspaceDialog>
      )}
    </div>
  );
}
