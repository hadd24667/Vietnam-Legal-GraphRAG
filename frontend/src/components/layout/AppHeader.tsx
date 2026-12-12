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
          <svg className="seal" viewBox="0 0 48 48" aria-hidden="true" fill="currentColor">
            <path d="M24 2 46 12V15H2V12ZM5 17H13V33L5 30ZM16 17H22V38L16 35ZM26 17H32V35L26 38ZM35 17H43V30L35 33ZM2 32L24 41L46 32V37L24 46L2 37Z" />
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
            <span>Cài đặt</span>
          </button>
        </nav>
      </div>
    </header>
  );
}
