"use client";

import { History, Network, LibraryBig, Plus, SlidersHorizontal } from "lucide-react";
import type { OpenAtlas } from "../chat/ReferenceAtlas";

interface AppHeaderProps {
  onHistory: (opener: HTMLElement) => void;
  onEvidence: (opener: HTMLElement) => void;
  onSettings: (opener: HTMLElement) => void;
  onAtlas: OpenAtlas;
  onHome: () => void;
  newSearch: () => void;
  welcome: boolean;
  locked: boolean;
  pinned: boolean;
}

export function AppHeader({
  onHistory,
  onEvidence,
  onSettings,
  onAtlas,
  onHome,
  newSearch,
  welcome,
  locked,
  pinned,
}: AppHeaderProps) {
  return (
    <header className="topbar">
      <a className="skip-link" href="#research">
        Đến nội dung tra cứu
      </a>
      <div className="topbar-inner">
        <button
          type="button"
          className="brand"
          aria-label="BLHS GraphRAG – Về trang chủ"
          title="Về trang chủ"
          onClick={onHome}
          disabled={locked}
        >
          <svg className="seal" viewBox="0 0 44 44" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="3.2">
            <g transform="rotate(35 22 22)">
              <ellipse cx="22" cy="22" rx="18.5" ry="12"/>
              <ellipse cx="22" cy="22" rx="10" ry="19.5"/>
              <path d="M22 2.5v39"/>
            </g>
          </svg>
          <span>
            BLHS <span className="brand-full">GraphRAG</span>
          </span>
        </button>
        <nav className="topbar-actions" aria-label="Không gian tra cứu">
          {!welcome && (
            <button
              type="button"
              className="button header-button start-new"
              disabled={locked}
              aria-label="Tra cứu mới"
              onClick={newSearch}
            >
              <Plus />
              <span>Tra cứu mới</span>
            </button>
          )}
          <button
            type="button"
            className="button header-button history-toggle"
            aria-label="Lịch sử"
            aria-pressed={pinned}
            onClick={(e) => onHistory(e.currentTarget)}
          >
            <History />
            <span>Lịch sử</span>
          </button>
          <button
            type="button"
            className="button header-button"
            aria-label="Bản đồ dẫn chiếu"
            aria-haspopup="dialog"
            onClick={(e) => onAtlas({ origin: "59", selected: "59", opener: e.currentTarget })}
          >
            <Network />
            <span>Bản đồ dẫn chiếu</span>
          </button>
          {!welcome && (
            <button
              type="button"
              className="button header-button compact-nav"
              aria-label="Căn cứ"
              aria-haspopup="dialog"
              onClick={(e) => onEvidence(e.currentTarget)}
            >
              <LibraryBig />
              <span>Căn cứ</span>
            </button>
          )}
          <button
            type="button"
            className="button header-button settings-button"
            aria-haspopup="dialog"
            aria-label="Cài đặt mô hình"
            title="Cài đặt mô hình"
            onClick={(e) => onSettings(e.currentTarget)}
          >
            <SlidersHorizontal />
          </button>
        </nav>
      </div>
    </header>
  );
}
