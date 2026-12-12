"use client";

import { BookOpen, LibraryBig, PanelLeft, SlidersHorizontal } from "lucide-react";

interface AppHeaderProps {
  onHistory: (opener: HTMLButtonElement) => void;
  onEvidence: (opener: HTMLButtonElement) => void;
  onSettings: (opener: HTMLButtonElement) => void;
}

export function AppHeader({ onHistory, onEvidence, onSettings }: AppHeaderProps) {
  return (
    <header className="topbar">
      <a className="skip-link" href="#research">Đến nội dung tra cứu</a>
      <div className="topbar-inner">
        <div className="brand">
          <BookOpen aria-hidden="true" className="brand-mark" />
          <span>BLHS<span className="brand-full"> Legal GraphRAG V2</span></span>
        </div>
        <div className="topbar-actions">
          <button type="button" className="button header-button compact-nav" aria-haspopup="dialog" onClick={(event) => onHistory(event.currentTarget)}>
            <PanelLeft aria-hidden="true" />
            Lịch sử
          </button>
          <button type="button" className="button header-button compact-nav" aria-haspopup="dialog" onClick={(event) => onEvidence(event.currentTarget)}>
            <LibraryBig aria-hidden="true" />
            Căn cứ
          </button>
          <button type="button" className="button header-button settings-button" aria-haspopup="dialog" aria-label="Cài đặt mô hình" title="Cài đặt mô hình" onClick={(event) => onSettings(event.currentTarget)}>
            <SlidersHorizontal aria-hidden="true" />
            <span>Cài đặt</span>
          </button>
        </div>
      </div>
    </header>
  );
}
