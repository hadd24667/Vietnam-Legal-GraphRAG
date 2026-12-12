"use client";

import { LoaderCircle, Plus, Search, Trash2, X } from "lucide-react";
import { useId, useRef } from "react";
import type { ConversationSummary } from "@/types/chat";

interface ConversationSidebarProps {
  conversations: ConversationSummary[];
  activeId: string | null;
  status: "loading" | "ready" | "error";
  feedback: string;
  locked: boolean;
  filter: string;
  onFilter: (value: string) => void;
  onNew: () => void;
  onSelect: (item: ConversationSummary) => void;
  onDelete: (item: ConversationSummary, opener: HTMLButtonElement) => void;
  onRetry: () => void;
}

const dateFormat = new Intl.DateTimeFormat("vi-VN", {
  day: "2-digit", month: "2-digit", year: "numeric",
});

function searchable(text: string) {
  return text.toLocaleLowerCase("vi").normalize("NFD").replace(/\p{M}/gu, "").replace(/đ/g, "d");
}

export function ConversationSidebar({
  conversations, activeId, status, feedback, locked, filter, onFilter, onNew, onSelect, onDelete, onRetry,
}: ConversationSidebarProps) {
  const filterId = useId();
  const search = useRef<HTMLInputElement>(null);
  const normalizedFilter = searchable(filter.trim());
  const visible = conversations.filter(({ title }) => searchable(title).includes(normalizedFilter));

  return (
    <div className="history-content">
      <div className="history-tools">
        <button type="button" className="button new-button" onClick={onNew} disabled={locked}>
          <Plus aria-hidden="true" />
          Cuộc trò chuyện mới
        </button>

        <label className="sr-only" htmlFor={filterId}>Tìm trong lịch sử</label>
        <div className="history-search">
          <Search className="search-icon" aria-hidden="true" />
          <input
            id={filterId}
            ref={search}
            type="search"
            placeholder="Tìm trong lịch sử"
            value={filter}
            onChange={(event) => onFilter(event.currentTarget.value)}
          />
          {filter && (
            <button
              type="button"
              className="button icon-button clear-filter"
              aria-label="Xóa bộ lọc lịch sử"
              onClick={() => {
                onFilter("");
                search.current?.focus();
              }}
            >
              <X aria-hidden="true" />
            </button>
          )}
        </div>
      </div>

      <div className="history-scroll">
        <p className={feedback ? "history-status" : "sr-only"} role="status">{feedback}</p>
        {status === "loading" && (
          <p className="status-line history-status" role="status">
            <LoaderCircle className="spinner" aria-hidden="true" />
            Đang tải lịch sử…
          </p>
        )}
        {status === "error" && (
          <div className="history-status">
            <p role="alert">Không tải được lịch sử.</p>
            <button type="button" className="button button-quiet" onClick={onRetry}>Tải lại lịch sử</button>
          </div>
        )}
        {status === "ready" && visible.length === 0 && (
          <p className="history-status" role="status">
            {normalizedFilter ? "Không có cuộc trò chuyện phù hợp." : "Các cuộc trò chuyện đã lưu sẽ xuất hiện ở đây."}
          </p>
        )}
        <ul className="history-list" aria-label="Cuộc trò chuyện đã lưu">
          {visible.map((item) => {
            const date = new Date(item.updatedAt);
            const validDate = !Number.isNaN(date.getTime());
            return (
              <li className="history-row" data-current={item.id === activeId} key={item.id}>
                <button
                  type="button"
                  className="history-item"
                  aria-current={item.id === activeId ? "true" : undefined}
                  title={item.title}
                  disabled={locked}
                  onClick={() => onSelect(item)}
                >
                  <span>{item.title}</span>
                  {validDate && <time dateTime={date.toISOString()}>{dateFormat.format(date)}</time>}
                </button>
                <button
                  type="button"
                  className="button icon-button delete-item"
                  aria-label={`Xóa cuộc trò chuyện ${item.title}`}
                  title="Xóa cuộc trò chuyện"
                  disabled={locked}
                  onClick={(event) => onDelete(item, event.currentTarget)}
                >
                  <Trash2 aria-hidden="true" />
                </button>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
