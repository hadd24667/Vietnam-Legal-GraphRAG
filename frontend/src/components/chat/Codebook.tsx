"use client";
import { useRef, useState, useEffect } from "react";
import {
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Minus,
  Plus,
  RotateCcw,
  Search,
  SquarePen,
  List,
  GitBranch,
} from "lucide-react";
import gsap from "gsap";
import { useGSAP } from "@gsap/react";
import { WorkspaceDialog } from "../layout/WorkspaceDialog";
import type { OpenAtlas } from "./ReferenceAtlas";
import type { bindBook } from "./book";
import data from "./references.json";

gsap.registerPlugin(useGSAP);
const articles = data.articles;
const position = new Map(articles.map((a, i) => [a.number, i]));
const origins = Object.keys(data.edges);
const edges: Record<string, string[]> = data.edges;
const plain = (s: string) =>
  s
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/đ/g, "d");
const pdf = data.spans["59"].url.split("#")[0];
const title = (n: string) => articles[position.get(n)!].title;
const anchor = (path: string) => path.split("/")[0];
const sourcesFor = (n: string) => origins.filter((k) => anchor(k) === n);
const clause = (path: string) => path.split("/")[1];

type Leaf = { number: string; origin: string; path: string; caption: string };
function linksFor(n: string): Leaf[] {
  const sources = sourcesFor(n);
  if (!sources.length) return [];
  const points: Leaf[] = [{ number: n, origin: sources[0], path: sources[0], caption: "" }];
  for (const origin of sources) {
    for (const path of edges[origin]) {
      const number = anchor(path);
      const match = points.find((l) => l.number === number);
      if (match) {
        if (!match.caption.slice("Khoản ".length).split(", ").includes(clause(path)))
          match.caption += ", " + clause(path);
      } else points.push({ number, origin, path, caption: "Khoản " + clause(path) });
    }
  }
  // Follow a second step only when the cited clause itself is an origin.
  if (points.length === 2) {
    const origin = points[1].path;
    for (const path of edges[origin] ?? []) {
      points.push({ number: anchor(path), origin, path, caption: "Khoản " + clause(path) });
    }
  }
  return points;
}

function Lineage({ items, open }: { items: Leaf[]; open: OpenAtlas }) {
  const root = useRef<HTMLDivElement>(null);
  useGSAP(
    () => {
      const media = gsap.matchMedia();
      media.add("(prefers-reduced-motion: no-preference)", () => {
        const timeline = gsap.timeline({ defaults: { ease: "power2.out" } });
        timeline
          .from(".citation-line", { strokeDashoffset: 1, duration: 0.58, stagger: 0.1 })
          .from(".direction", { opacity: 0, duration: 0.14, stagger: 0.1 }, "<.16")
          .from(
            ".folio-node",
            { opacity: 0, y: 6, duration: 0.36, stagger: 0.08, clearProps: "opacity,transform" },
            "<",
          );
      });
      return () => media.revert();
    },
    { scope: root },
  );
  const chain = items.length === 3 && items[2].origin === items[1].path;
  const coords =
    items.length === 4
      ? [
          [50, 12],
          [12, 70],
          [50, 70],
          [88, 70],
        ]
      : items.length === 2
        ? [
            [28, 57],
            [72, 38],
          ]
        : chain
          ? [
              [16, 59],
              [50, 26],
              [84, 59],
            ]
          : [
              [50, 25],
              [16, 57],
              [84, 57],
            ];
  const connections = items.slice(1).map((item, i) => {
    const [x, y] = coords[chain ? i : 0],
      [to, end] = coords[i + 1];
    const mid = (x + to) / 2,
      control = x === to ? (y + end) / 2 : Math.min(y, end) - 15;
    return {
      key: item.path,
      d: `M${x} ${y} Q${mid} ${control} ${to} ${end}`,
      // The tangent at the midpoint is parallel to the chord. Account for the wide diagram.
      left: mid + "%",
      top: (y + end + 2 * control) / 4 + "%",
      rotate: Math.atan2(end - y, (to - x) * 3.6) + "rad",
    };
  });
  return (
    <div className="lineage" data-size={items.length} ref={root} aria-label="Các điều dẫn chiếu">
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        {connections.map(({ key, d }) => (
          <path key={key} d={d} className="citation-line" pathLength="1" strokeDasharray="1" />
        ))}
      </svg>
      {connections.map(({ key, top, left, rotate }) => (
        <i aria-hidden="true" key={key} className="direction" style={{ top, left, rotate }} />
      ))}
      {items.map(({ number, origin, path, caption }, i) => {
        const [x, y] = coords[i];
        const label = (i ? "Điều " + number + ", " + caption : "Điều " + number) + " · " + title(number);
        return (
          <button
            className="folio-node"
            key={number}
            data-article={number}
            style={{ left: x + "%", top: y + "%" }}
            aria-label={label}
            title={label}
            onClick={(e) => open({ origin, selected: path, opener: e.currentTarget })}
          >
            <span>Điều</span>
            <b>{number}</b>
            {caption && <small>{caption}</small>}
          </button>
        );
      })}
    </div>
  );
}

export function Codebook({
  open,
  draft,
  compose,
  disabled,
}: {
  open: OpenAtlas;
  draft: string;
  compose: (s: string) => void;
  disabled: boolean;
}) {
  const [selected, setSelected] = useState("59");
  const current = useRef(position.get("59")!);
  const canvas = useRef<HTMLCanvasElement>(null);
  const book = useRef<ReturnType<typeof bindBook>>();
  const readButton = useRef<HTMLButtonElement>(null);
  const [reading, setReading] = useState<string | null>(null);
  const page = reading ? articles[position.get(reading)!] : undefined;
  const [ready, setReady] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const [index, setIndex] = useState<HTMLElement | null>(null);
  const [search, setSearch] = useState("");
  const searchRef = useRef<HTMLInputElement>(null);
  const article = articles[position.get(selected)!];
  const links = linksFor(selected);
  const query = plain(search.trim()).replace(/^dieu\s+(?=\d)/, "");
  const results = index
    ? articles.filter((a) => a.number.startsWith(query) || plain(a.title).includes(query))
    : [];
  function showIndex(opener: HTMLElement) {
    setSearch("");
    setIndex(opener);
  }
  function choose(n: string) {
    setSelected(n);
  }
  function step(dir: number) {
    setSelected((prev) => articles[(position.get(prev)! + dir + articles.length) % articles.length].number);
  }
  useEffect(() => {
    if (index && matchMedia("(pointer:fine)").matches) searchRef.current?.focus();
  }, [index]);
  useEffect(() => {
    let cancelled = false;
    Promise.all([import("./book"), document.fonts.ready])
      .then(([module]) => {
        if (cancelled || !canvas.current) return;
        book.current = module.bindBook(canvas.current, setReading);
        setReady(true);
      })
      .catch(() => {
        if (!cancelled) setUnavailable(true);
      });
    return () => {
      cancelled = true;
      book.current?.destroy();
      book.current = undefined;
    };
  }, []);
  useEffect(() => {
    const i = position.get(selected)!;
    const next = linksFor(selected)[1];
    const right = next ? position.get(next.number)! : i === articles.length - 1 ? i - 1 : i + 1;
    book.current?.show(articles[i], articles[right], i >= current.current ? 1 : -1);
    current.current = i;
  }, [ready, selected]);
  const mentioned = draft.match(/(?:điều|dieu)\s+(\d+[a-z]?)/i)?.[1]?.toLowerCase();
  useEffect(() => {
    if (!mentioned || !position.has(mentioned)) return;
    const timer = setTimeout(() => choose(mentioned), 300);
    return () => clearTimeout(timer);
  }, [mentioned]);

  return (
    <section className="codebook" aria-label="Khám phá các điều luật">
      <div className="spread" data-ready={ready}>
        {links.length ? (
          <Lineage key={selected} items={links} open={open} />
        ) : (
          <div className="chapter-note">
            <small>{article.chapter ? "Chương " + article.chapter : "Điều khoản thi hành"}</small>
            <b>Điều {selected}</b>
            <span>{article.title}</span>
          </div>
        )}
        <canvas ref={canvas} className="volume" title="Chọn một trang để đọc" aria-hidden="true" />
        {unavailable && <p className="no-scene">Chọn điều luật trong mục lục để xem văn bản gốc.</p>}
      </div>
      <div className="folio-bar">
        <button className="index-open" onClick={(e) => showIndex(e.currentTarget)} aria-haspopup="dialog">
          <List />
          Mục lục
        </button>
        <div className="turner">
          <button aria-label="Điều trước" title="Điều trước" onClick={() => step(-1)}>
            <ChevronLeft />
          </button>
          <button
            ref={readButton}
            className="open-leaf"
            aria-label={"Đọc Điều " + selected}
            title="Đọc điều luật"
            onClick={() => setReading(selected)}
            disabled={!ready}
          >
            <span aria-live="polite">Điều {selected}</span>
          </button>
          <button aria-label="Điều tiếp theo" title="Điều tiếp theo" onClick={() => step(1)}>
            <ChevronRight />
          </button>
        </div>
        <div className="view-tools">
          <button title="Thu nhỏ" aria-label="Thu nhỏ" onClick={() => book.current?.adjust(-0.09)}>
            <Minus />
          </button>
          <button title="Phóng to" aria-label="Phóng to" onClick={() => book.current?.adjust(0.09)}>
            <Plus />
          </button>
          <button
            title="Về góc nhìn ban đầu"
            aria-label="Về góc nhìn ban đầu"
            onClick={() => {
              choose("59");
              book.current?.adjust(0);
            }}
          >
            <RotateCcw />
          </button>
        </div>
      </div>
      <div className="inspector">
        <div className="pin-caption" aria-live="polite">
          <span className="sr-only">Điều {selected}</span>
          <b>{article.title}</b>
        </div>
        <div className="pin-links">
          {links.length ? (
            <button
              className="atlas-go"
              aria-label="Mở bản đồ dẫn chiếu"
              onClick={(e) => open({ origin: links[0].origin, selected: links[0].path, opener: e.currentTarget })}
            >
              <GitBranch />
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
      {page && readButton.current && (
        <WorkspaceDialog
          variant="reading"
          title={"Điều " + page.number}
          opener={readButton.current}
          onDismiss={() => setReading(null)}
        >
          <article className="text-leaf">
            <small>{page.chapter ? "Chương " + page.chapter : "Điều khoản thi hành"} · 135/VBHN-VPQH</small>
            <h3>{page.title}</h3>
            {book.current?.textOf(page.number).map((text, i) => <p key={i}>{text}</p>)}
            {page.count === 0 && <p>Chỉ có tiêu đề trong bản lập chỉ mục. Hãy kiểm tra văn bản gốc.</p>}
          </article>
          <div className="leaf-actions">
            <a className="button source-link" href={pdf + "#page=" + page.page} target="_blank" rel="noreferrer">
              Bản gốc · Trang {page.page} <ArrowUpRight />
            </a>
            {page.number !== selected && (
              <button
                className="button button-primary"
                onClick={() => {
                  setReading(null);
                  choose(page.number);
                }}
              >
                Đến Điều {page.number}
              </button>
            )}
            {page.number === selected && !draft.trim() && (
              <button
                className="button button-primary"
                disabled={disabled}
                onClick={() => {
                  setReading(null);
                  requestAnimationFrame(() => compose("Trích Điều " + page.number));
                }}
              >
                Soạn câu hỏi
              </button>
            )}
          </div>
        </WorkspaceDialog>
      )}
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
            Chọn một điều để mở sách. Trang bên phải hiển thị trích đoạn của điều được dẫn chiếu hoặc điều liền kề.
            Chọn số trang để đối chiếu bản gốc.
          </p>
        </WorkspaceDialog>
      )}
    </section>
  );
}
