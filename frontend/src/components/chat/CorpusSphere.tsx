"use client";
import { useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  ChevronRight,
  Crosshair,
  ListFilter,
  Minus,
  Plus,
  Search,
  Orbit,
  SquarePen,
} from "lucide-react";
import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import type { mountGlobe } from "./globe";
import { WorkspaceDialog } from "../layout/WorkspaceDialog";
import type { OpenAtlas } from "./ReferenceAtlas";
import data from "./references.json";

gsap.registerPlugin(useGSAP);
const articles = data.articles;
const byNumber = new Map(articles.map((a) => [a.number, a]));
const origins = Object.keys(data.edges);
const sample = [
  { number: "59", source: "59", path: "59" },
  { number: "54", source: "59", path: "54/1" },
  { number: "51", source: "54/1", path: "51/1" },
];
const plain = (s: string) =>
  s
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/đ/g, "d");
const pdf = data.spans["59"].url.split("#")[0];

export function CorpusSphere({
  open,
  draft,
  compose,
  disabled,
}: {
  open: OpenAtlas;
  draft: string;
  compose: (q: string) => void;
  disabled: boolean;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const system = useRef<ReturnType<typeof mountGlobe>>();
  const section = useRef<HTMLElement>(null);
  const [selected, setSelected] = useState("59");
  const current = useRef("59");
  const [index, setIndex] = useState<HTMLElement | null>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (index && matchMedia("(pointer:fine)").matches) searchRef.current?.focus();
  }, [index]);
  const [search, setSearch] = useState("");
  const [ready, setReady] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const article = byNumber.get(selected)!;
  const source = origins.find((n) => n.split("/")[0] === selected);
  const query = plain(search.trim()).replace(/^dieu\s+(?=\d)/, "");
  const results = index
    ? articles.filter((a) => a.number.startsWith(query) || plain(a.title).includes(query))
    : [];
  function choose(n: string) {
    current.current = n;
    setSelected(n);
    system.current?.focus(n);
  }
  useEffect(() => {
    let cancelled = false;
    import("./globe")
      .then(({ mountGlobe }) => {
        if (cancelled || !canvas.current) return;
        const instance = mountGlobe(canvas.current, choose);
        system.current = instance;
        instance.focus(current.current);
        setReady(true);
      })
      .catch(() => {
        if (!cancelled) setUnavailable(true);
      });
    return () => {
      cancelled = true;
      system.current?.destroy();
      system.current = undefined;
    };
  }, []);
  const mentioned = draft.match(/(?:điều|dieu)\s+(\d+[a-z]?)/i)?.[1]?.toLowerCase();
  useEffect(() => {
    if (!mentioned || !byNumber.has(mentioned)) return;
    const timer = setTimeout(() => choose(mentioned), 300);
    return () => clearTimeout(timer);
  }, [mentioned]);
  useGSAP(
    () => {
      if (!ready) return;
      const media = gsap.matchMedia();
      media.add("(prefers-reduced-motion: no-preference)", () => {
        const tl = gsap.timeline({ defaults: { ease: "power3.out" } });
        tl.from(".orb canvas", { scale: 0.89, opacity: 0, duration: 0.94, clearProps: "opacity,transform" })
          .from(
            ".instrument",
            {
              opacity: 0,
              rotation: -10,
              duration: 1,
              transformOrigin: "50% 50%",
              clearProps: "opacity,transform",
            },
            "<",
          )
          .from(
            ".sky-label",
            { opacity: 0, y: 7, stagger: 0.085, duration: 0.4, clearProps: "opacity,transform" },
            "-=.55",
          );
      });
      return () => media.revert();
    },
    { scope: section, dependencies: [ready], revertOnUpdate: true },
  );
  function showIndex(opener: HTMLElement) {
    setSearch("");
    setIndex(opener);
  }
  return (
    <section ref={section} className="universe" aria-label="Khám phá các điều luật">
      <div className="sky">
        <div className="orb" data-ready={ready}>
          <svg className="instrument" viewBox="0 0 800 800" fill="none" aria-hidden="true">
            <g stroke="currentColor">
              <circle cx="400" cy="400" r="335" opacity=".16" strokeDasharray="2 6" />
              <circle cx="400" cy="400" r="357" opacity=".12" />
              <circle cx="400" cy="400" r="359" strokeWidth="6" strokeDasharray=".9 9.8" opacity=".36" />
              {[0, 90, 180, 270].map((t) => (
                <path key={t} transform={"rotate(" + t + " 400 400)"} d="M400 31V55M393 43H407" opacity=".78" />
              ))}
              <g transform="rotate(-27 400 400)">
                <ellipse cx="400" cy="400" rx="421" ry="133" opacity=".27" />
                <ellipse cx="400" cy="400" rx="439" ry="138" strokeDasharray="1 9" opacity=".66" />
              </g>
            </g>
          </svg>
          <canvas ref={canvas} aria-hidden="true" />
          <div className="pin-tip" hidden />
          {sample.map(({ number, path, source: origin }, i) => {
            const active = i === 0 ? selected : number;
            return (
              <button
                key={number}
                type="button"
                className="sky-label"
                data-pin-number={number}
                title={byNumber.get(active)?.title}
                aria-label={
                  "Điều " + active + " · " + (selected === "59" || source ? "Xem dẫn chiếu" : "Đọc văn bản gốc")
                }
                onClick={(e) => {
                  const opener = e.currentTarget;
                  if (selected === "59") open({ origin, selected: path, opener });
                  else if (source) open({ origin: source, selected: source, opener });
                  else window.open(pdf + "#page=" + article.page, "_blank", "noopener,noreferrer");
                }}
              >
                <i />
                <span>
                  Điều {active}
                  <ArrowUpRight />
                </span>
              </button>
            );
          })}
        </div>
        {unavailable && <p className="no-scene">Không tải được hình 3D. Chọn điều luật trong mục lục.</p>}
      </div>
      <div className="orb-tools">
        <button type="button" className="index-open" onClick={(e) => showIndex(e.currentTarget)}>
          <ListFilter />
          Mục lục
        </button>
        {ready && (
          <div>
            <button title="Thu nhỏ" aria-label="Thu nhỏ" onClick={() => system.current?.zoom(-0.15)}>
              <Minus />
            </button>
            <button title="Phóng to" aria-label="Phóng to" onClick={() => system.current?.zoom(0.15)}>
              <Plus />
            </button>
            <button title="Về góc nhìn ban đầu" aria-label="Về góc nhìn ban đầu" onClick={() => choose("59")}>
              <Crosshair />
            </button>
          </div>
        )}
      </div>
      <div className="inspector">
        <div className="pin-caption" aria-live="polite">
          <span>Điều {selected}</span>
          <b>{article.title}</b>
        </div>
        <div className="pin-links">
          {source ? (
            <button
              className="atlas-go"
              aria-label="Mở bản đồ dẫn chiếu"
              onClick={(e) => open({ origin: source, selected: source, opener: e.currentTarget })}
            >
              <Orbit />
              Dẫn chiếu
            </button>
          ) : (
            <button
              disabled={disabled || !!draft.trim()}
              title={draft.trim() ? "Đang có bản nháp" : "Soạn câu hỏi"}
              onClick={() => compose("Trích Điều " + selected)}
            >
              <SquarePen />
              Soạn câu hỏi
            </button>
          )}
          <a href={pdf + "#page=" + article.page} target="_blank" rel="noreferrer">
            Trang {article.page}
            <ArrowUpRight />
          </a>
        </div>
      </div>
      {index && (
        <WorkspaceDialog variant="index" title="Mục lục điều luật" opener={index} onDismiss={() => setIndex(null)}>
          <label className="lookup">
            <Search />
            <input
              ref={searchRef}
              type="search"
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.nativeEvent.isComposing && results.length) {
                  e.preventDefault();
                  setIndex(null);
                  choose(results[0].number);
                }
              }}
              aria-label="Số hoặc tên điều luật"
              placeholder="Số hoặc tên điều luật…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </label>
          <div key={query} className="index-rows">
            {results.map((a) => (
              <button
                key={a.number}
                title={a.chapter ? "Chương " + a.chapter : "Điều khoản thi hành"}
                aria-current={a.number === selected}
                onClick={() => {
                  setIndex(null);
                  choose(a.number);
                }}
              >
                <span>Điều {a.number}</span>
                {a.title}
                <ChevronRight />
              </button>
            ))}
            {!results.length && <p>Không tìm thấy điều luật phù hợp.</p>}
          </div>
          <p className="map-note">
            Mỗi nút là một điều luật. Kích thước phản ánh số đoạn được lập chỉ mục. Đường cam chỉ dẫn chiếu từ điều
            đã chọn. Điều 59 có thêm bước từ khoản 1 Điều 54 đến khoản 1 Điều 51. Khoảng cách không thể hiện mức độ
            liên quan.
          </p>
        </WorkspaceDialog>
      )}
    </section>
  );
}
