"use client";

import { useRef } from "react";
import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import type { Citation } from "@/types/chat";

function location(c: Citation) {
  if (!c.article) return c.label || c.sourceLabel || "Trích dẫn";
  if (c.isHeading) return "Tên điều";
  return [c.clause && "Khoản " + c.clause, c.point && "điểm " + c.point].filter(Boolean).join(" · ") || "Nội dung";
}

// These branches encode article membership, never inferred retrieval edges.
export function EvidenceTree({
  citations,
  active,
  open,
}: {
  citations: Citation[];
  active?: string;
  open: (id: string, button: HTMLButtonElement) => void;
}) {
  const tree = useRef<HTMLElement>(null);
  const groups = new Map<string, Citation[]>();
  for (const c of citations) {
    const group = c.article ? "Điều " + c.article : "Nguồn";
    const refs = groups.get(group) ?? [];
    refs.push(c);
    groups.set(group, refs);
  }
  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add("(prefers-reduced-motion: no-preference)", () => {
        gsap.from(".tree-row", {
          opacity: 0,
          x: -8,
          stagger: { amount: 0.16 },
          duration: 0.4,
          ease: "power2.out",
          clearProps: "opacity,transform",
        });
      });
      return () => media.revert();
    },
    { scope: tree },
  );
  return (
    <nav className="source-index" aria-label="Tra theo căn cứ" ref={tree}>
      {[...groups].map(([label, group]) => (
        <div key={label} className="tree-row" data-current={group.some((c) => c.id === active)}>
          <span className="tree-origin">{label}</span>
          <div className="tree-branches">
            {group.map((c) => (
              <button
                type="button"
                key={c.id}
                aria-label={label + ", " + location(c) + ", căn cứ " + c.id}
                aria-expanded={c.id === active}
                onClick={(e) => open(c.id, e.currentTarget)}
              >
                <b>[{c.id}]</b>
                {location(c)}
              </button>
            ))}
          </div>
        </div>
      ))}
    </nav>
  );
}
