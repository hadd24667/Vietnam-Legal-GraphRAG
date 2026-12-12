"use client";

import { useRef, useState } from "react";
import { ArrowUpRight, BookOpen, Network, RotateCcw } from "lucide-react";
import { gsap } from "gsap";
import { useGSAP } from "@gsap/react";
import snapshot from "./references.json";
import { WorkspaceDialog } from "../layout/WorkspaceDialog";

gsap.registerPlugin(useGSAP);

const links: Record<string, string[]> = snapshot.edges;
const passages: Record<string, { text: string; title: string; url: string }> = snapshot.spans;
const sources = Object.keys(links).sort((a, b) => a.localeCompare(b, "vi", { numeric: true }));
const total = Object.values(links).flat().length;

function label(path: string) {
  const [article, clause, point] = path.split("/");
  return ["Điều " + article, clause && "khoản " + clause, point && "điểm " + point].filter(Boolean).join(", ");
}

export interface AtlasState {
  origin: string;
  selected: string;
  opener: HTMLElement;
}
export type OpenAtlas = (state: AtlasState) => void;

export function referenceFor(path: string) {
  return sources.includes(path);
}

function Diagram({
  origin,
  selected,
  onPick,
}: {
  origin: string;
  selected: string;
  onPick: (path: string, opener: HTMLButtonElement) => void;
}) {
  const frame = useRef<HTMLDivElement>(null);
  const targets = links[origin];
  const position = (index: number) => (index + 0.5) / targets.length;
  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add("(prefers-reduced-motion: no-preference)", () => {
        const root = frame.current!;
        gsap.from(root.querySelectorAll(".branch"), {
          strokeDashoffset: 1,
          duration: 0.48,
          stagger: 0.05,
          ease: "power2.out",
        });
        gsap.from(root.querySelectorAll(".destination"), {
          opacity: 0,
          x: -10,
          duration: 0.3,
          stagger: 0.05,
          delay: 0.13,
          clearProps: "opacity,transform",
        });
      });
      return () => media.revert();
    },
    { scope: frame, dependencies: [origin], revertOnUpdate: true },
  );
  function node(path: string, fraction: number, seed = false) {
    return (
      <button
        type="button"
        key={path}
        className={seed ? "vertex seed" : "vertex destination"}
        style={{ top: fraction * 100 + "%" }}
        aria-pressed={selected === path}
        aria-label={label(path)}
        onClick={(event) => onPick(path, event.currentTarget)}
      >
        {path.includes("/") ? path : "Điều " + path}
      </button>
    );
  }
  return (
    <div className="network" ref={frame} style={{ minHeight: targets.length * 66 }}>
      <svg className="wires" viewBox="0 0 400 200" preserveAspectRatio="none" fill="none" aria-hidden="true">
        {targets.map((path, i) => {
          const y = position(i) * 200;
          return (
            <path
              key={path}
              className="branch"
              pathLength="1"
              strokeDasharray="1 1"
              d={`M88 100 C202 100 191 ${y} 304 ${y}`}
            />
          );
        })}
      </svg>
      {node(origin, 0.5, true)}
      {targets.map((path, i) => node(path, position(i)))}
    </div>
  );
}

export function AtlasPreview({ open, origin = "59" }: { open: OpenAtlas; origin?: string }) {
  return (
    <section className="atlas-preview" aria-label={"Dẫn chiếu từ " + label(origin)}>
      <div className="atlas-top">
        <h2>
          <Network aria-hidden="true" /> Bản đồ dẫn chiếu
        </h2>
        <button
          className="atlas-go"
          aria-label="Mở bản đồ dẫn chiếu"
          onClick={(e) => open({ origin, selected: origin, opener: e.currentTarget })}
        >
          <ArrowUpRight />
        </button>
      </div>
      <Diagram
        origin={origin}
        selected={origin}
        onPick={(selected, opener) => open({ origin, selected, opener })}
      />
      <p>
        {origin === "59"
          ? "Điều 59 dẫn chiếu đến hai khoản của Điều 54."
          : "Chọn một nút để đọc đoạn luật tương ứng."}
      </p>
    </section>
  );
}

export function ReferenceAtlas({
  initial,
  close,
  insert,
  disabled,
  hasDraft,
}: {
  initial: AtlasState;
  close: () => void;
  insert: (q: string) => void;
  disabled: boolean;
  hasDraft: boolean;
}) {
  const [origin, setOrigin] = useState(initial.origin);
  const [selected, setSelected] = useState(initial.selected);
  const picker = useRef<HTMLSelectElement>(null);
  function change(path: string) {
    setOrigin(path);
    setSelected(path);
    picker.current?.focus();
  }
  const passage = passages[selected];
  const [a, c, p] = selected.split("/");
  const locator = [p && "điểm " + p, c && "khoản " + c, "Điều " + a].filter(Boolean).join(" ");
  return (
    <WorkspaceDialog variant="atlas" title="Bản đồ dẫn chiếu" opener={initial.opener} onDismiss={close}>
      <div className="atlas-layout">
        <div className="atlas-controls">
          <label htmlFor="atlas-source">Vị trí dẫn chiếu</label>
          <select id="atlas-source" ref={picker} value={origin} onChange={(e) => change(e.target.value)}>
            {sources.map((path) => (
              <option key={path} value={path}>
                {label(path)}
              </option>
            ))}
          </select>
          <div className="atlas-board">
            <Diagram origin={origin} selected={selected} onPick={setSelected} />
          </div>
          <p>
            Bản hợp nhất 135/VBHN-VPQH. Sơ đồ hiển thị {total} dẫn chiếu trực tiếp được nhận diện từ{" "}
            {sources.length} vị trí, không bao quát mọi liên hệ pháp lý.
          </p>
        </div>
        <div className="atlas-reader" aria-live="polite">
          <div className="atlas-location">
            <BookOpen size={18} />
            {label(selected)}
          </div>
          <h3>{passage.title}</h3>
          <blockquote key={selected} tabIndex={0}>
            {passage.text}
          </blockquote>
          <a className="source-link button" href={passage.url} target="_blank" rel="noreferrer">
            Đọc văn bản gốc <ArrowUpRight />
          </a>
          {origin !== selected && referenceFor(selected) && (
            <button className="button" onClick={() => change(selected)}>
              <Network />
              Xem dẫn chiếu từ {selected}
            </button>
          )}
          {origin !== "59" && (
            <button className="button" onClick={() => change("59")}>
              <RotateCcw />
              Về Điều 59
            </button>
          )}
          <button
            className="button button-primary"
            disabled={disabled || hasDraft}
            onClick={() => insert("Trích " + locator)}
          >
            Soạn câu hỏi về {selected}
          </button>
          {hasDraft && <p className="answer-note">Gửi hoặc xóa bản nháp hiện tại để soạn câu hỏi mới.</p>}
        </div>
      </div>
    </WorkspaceDialog>
  );
}
