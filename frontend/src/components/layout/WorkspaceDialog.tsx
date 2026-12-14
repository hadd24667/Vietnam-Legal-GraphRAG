"use client";

import { X } from "lucide-react";
import { useEffect, useId, useRef, type ReactNode } from "react";

interface WorkspaceDialogProps {
  title: string;
  variant: "history" | "evidence" | "settings" | "confirm" | "atlas" | "index" | "reading";
  opener: HTMLElement;
  fallbackFocus?: HTMLElement | null;
  description?: string;
  onDismiss: () => void;
  locked?: boolean;
  children: ReactNode;
}

export function WorkspaceDialog({ title, variant, opener, fallbackFocus, description, onDismiss, locked, children }: WorkspaceDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const titleId = useId();
  const descriptionId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    dialog.showModal();
    closeRef.current?.focus({ preventScroll: true });
    return () => {
      dialog.close();
      const target = opener.isConnected && !opener.matches(":disabled") ? opener : fallbackFocus;
      target?.focus({ preventScroll: true });
    };
  }, [opener, fallbackFocus]);

  return (
    <dialog
      ref={dialogRef}
      className={`dialog dialog-${variant}`}
      aria-labelledby={titleId}
      aria-describedby={description ? descriptionId : undefined}
      onKeyDown={(event) => {
        if (event.key !== "Escape" || event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return;
        event.preventDefault();
        event.stopPropagation();
        if (!locked) onDismiss();
      }}
      onCancel={(event) => {
        event.preventDefault();
        if (!locked) onDismiss();
      }}
    >
      <div className="dialog-header">
        <h2 id={titleId}>{title}</h2>
        <button
          ref={closeRef}
          type="button"
          className="button icon-button"
          aria-label={variant === "confirm" ? "Đóng xác nhận" : `Đóng ${title.toLocaleLowerCase("vi")}`}
          disabled={locked}
          onClick={onDismiss}
        >
          <X aria-hidden="true" />
        </button>
      </div>
      <div
        className="dialog-body"
        tabIndex={variant === "evidence" ? 0 : undefined}
        role={variant === "evidence" ? "region" : undefined}
        aria-label={variant === "evidence" ? "Đoạn luật và thông tin trích dẫn" : undefined}
      >
        {description && <p id={descriptionId} className="delete-confirmation">{description}</p>}
        {children}
      </div>
    </dialog>
  );
}
