import { Vector3, Matrix4 } from "three";
import gsap from "gsap";
import data from "./references.json";
import readings from "./readings.json";

type Article = (typeof data.articles)[number];
type Paint = string | CanvasGradient;
type XY = { x: number; y: number };
const bodyText: Record<string, string[]> = readings;
export function textOf(number: string) {
  return bodyText[number] ?? [];
}
const { sin, cos, PI } = Math;
const serif = '"Source Serif 4 Variable",Georgia,serif';
const width = 890,
  height = 550;
const leaves = 28;

// Print actual excerpts onto the curved leaves. Page numbers refer to the
// original PDF, even when a reference is placed alongside its source.
function typeset(a: Article, linked: boolean) {
  const page = document.createElement("canvas");
  page.width = 800;
  page.height = 1080;
  const ctx = page.getContext("2d")!;
  ctx.textAlign = "center";
  ctx.fillStyle = "#70302c";
  ctx.font = "600 21px " + serif;
  ctx.fillText(linked ? "D Ẫ N   C H I Ế U" : "B Ộ   L U Ậ T   H Ì N H   S Ự", 400, 82);
  ctx.fillRect(80, 108, 640, 1.8);
  ctx.font = "580 56px " + serif;
  ctx.fillText("Điều " + a.number, 400, 201);
  function lines(text: string) {
    const lines: string[] = [];
    for (const word of text.split(/\s+/)) {
      const i = lines.length - 1;
      if (i < 0 || ctx.measureText(lines[i] + " " + word).width > 604) lines.push(word);
      else lines[i] += " " + word;
    }
    return lines;
  }
  ctx.fillStyle = "#38271f";
  ctx.font = "600 32px " + serif;
  let y = 256;
  for (const line of lines(a.title)) {
    ctx.fillText(line, 400, y);
    y += 39;
  }
  y += 37;
  ctx.textAlign = "left";
  ctx.fillStyle = "#271f18";
  ctx.font = "420 29px " + serif;
  const body = lines(textOf(a.number).join(" ").slice(0, 1000));
  for (let i = 0; i < body.length && y < 940; i++) {
    const cut = y + 41 >= 940 && i + 1 < body.length;
    ctx.fillText(cut ? body[i] + "…" : body[i], 98, y);
    y += 41;
  }
  ctx.textAlign = "center";
  ctx.fillStyle = "#7a5040";
  ctx.font = "500 24px " + serif;
  ctx.fillText("—   " + a.page + "   —", 400, 1006);
  return page;
}

export function bindBook(canvas: HTMLCanvasElement, read: (n: string) => void) {
  const ctx = canvas.getContext("2d")!;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const transform = new Matrix4(),
    camera = new Matrix4(),
    tmp = new Vector3();
  const state = { turn: 0, angle: -0.155, pitch: 0.56, zoom: 1 };
  let motion: gsap.core.Tween | undefined, flip: gsap.core.Tween | undefined;
  let print: HTMLCanvasElement[] = [],
    key = "",
    facing = "";
  let frame = 0;
  function project(x: number, y: number, z: number): XY {
    tmp.set(x, y, z).applyMatrix4(transform);
    const perspective = 2650 / (2650 - tmp.z);
    return { x: width / 2 + tmp.x * perspective, y: 268 - tmp.y * perspective };
  }
  function fill(points: XY[], color: Paint, edge?: string, lineWidth = 0.6) {
    ctx.beginPath();
    points.forEach((p, i) => (i === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)));
    ctx.closePath();
    ctx.fillStyle = color;
    ctx.fill();
    if (edge) {
      ctx.strokeStyle = edge;
      ctx.lineWidth = lineWidth;
      ctx.stroke();
    }
  }
  function wash(a: XY, b: XY, stops: [number, string][]) {
    const gradient = ctx.createLinearGradient(a.x, a.y, b.x, b.y);
    for (const [t, c] of stops) gradient.addColorStop(t, c);
    return gradient;
  }
  function base() {
    const board = (x: number, h: number, z: number) => project(x, h + Math.min(1, Math.abs(x) / 30) * 5, z);
    for (const [blur, offset, alpha] of [
      [29, 15, 0.3],
      [10, 8, 0.27],
      [4, 4, 0.23],
    ]) {
      ctx.save();
      ctx.shadowBlur = (blur * canvas.width) / width;
      ctx.shadowOffsetY = (offset * canvas.width) / width;
      ctx.shadowColor = "rgba(51,29,13," + alpha + ")";
      fill(
        [-1, 1].flatMap((s) => [board(s * 305, 0, -s * 210), board(s * 305, 0, s * 210)]),
        "#734233",
      );
      ctx.restore();
    }
    const cover = (h: number, w = 318, d = 217) => {
      const line = (z: number) => [-w, -30, -19, -12, 0, 12, 19, 30, w].map((x) => board(x, h, z));
      return [...line(d), ...line(-d).reverse()];
    };
    for (let i = -7; i <= 4; i++) {
      fill(
        cover(i),
        [
          "#4d1624",
          "#330d1c",
          "#591520",
          "#57111d",
          "#8d402f",
          "#d29b5d",
          "#672432",
          "#752831",
          "#69202c",
          "#944039",
          "#ae5a46",
          "#762634",
        ][i + 7],
        "#52182255",
      );
    }
    fill(cover(5, 314, 213), "#762532", "#c49559", 1.5);
    fill(cover(6, 309, 208), "#64222b", "#d7aa75", 0.7);
  }
  // Each leaf is a ruled surface from the binding to the fore edge.
  function leaf(side: number, t: number, u: number, z: number) {
    const lift = Math.max(0, (t - 0.8) / 0.2);
    const curl = sin(PI * Math.pow(u, 0.78));
    const rise = (6 + 21 * t + 10 * lift * lift) * (curl + 0.15 * sin(u * PI * 2));
    const h = 12 + t * (24 + 8 * u) + rise + lift * lift * (8 * u + (5 * u * u * z) / 200);
    const x = side * (3 + u * (301 - 7 * t - 12 * lift * lift));
    return project(x, h, z);
  }
  function outline(side: number, t: number) {
    const edge = (z: number) => Array.from({ length: 37 }, (_, i) => leaf(side, t, i / 36, z));
    return [...edge(201), ...edge(-201).reverse()];
  }
  function stack(side: number) {
    const spine = leaf(side, 1, 0, 0),
      edge = leaf(side, 1, 1, 0);
    for (let i = 0; i < leaves; i++) {
      const t = i / (leaves - 1);
      const paper = wash(spine, edge, [
        [0, "#876343"],
        [0.07, "#baa082"],
        [0.2, "#e6d5b9"],
        [0.42, "#fff8e9"],
        [0.68, "#e9dabc"],
        [0.91, "#b49976"],
        [1, "#e1cbaa"],
      ]);
      const points = outline(side, t);
      fill(points, paper, i % 5 === 0 ? "#8266478a" : "#78543850", 0.55);
      if (i % 5 === 2) fill(points, "#62360723");
    }
    // A few individually separated sheets cast shadows on the stack.
    for (const t of [1.027, 1.055]) {
      const points = outline(side, t);
      ctx.save();
      ctx.shadowBlur = (5 * canvas.width) / width;
      ctx.shadowColor = "#53301373";
      ctx.shadowOffsetY = (4 * canvas.width) / width;
      fill(
        points,
        wash(spine, edge, [
          [0, "#866144"],
          [0.09, "#c0a88a"],
          [0.28, "#f4e8d2"],
          [0.64, "#fffaec"],
          [0.94, "#e4d4b6"],
          [1, "#af966f"],
        ]),
        "#a68862",
        0.65,
      );
      ctx.restore();
    }
  }
  function face(side: number) {
    const t = 1.081;
    const p = (u: number, z: number) => leaf(side, t, u, z);
    const pts = outline(side, t);
    fill(
      pts,
      wash(p(0, 0), p(0.98, 0), [
        [0, "#997e61"],
        [0.047, "#cbb699"],
        [0.15, "#f7f0df"],
        [0.42, "#fffefb"],
        [0.69, "#fcf8ee"],
        [1, "#f4eddb"],
      ]),
      "#b29468",
      0.65,
    );
    const texture = print[side < 0 ? 0 : 1];
    if (!texture) return;
    ctx.save();
    ctx.globalAlpha = 0.92;
    ctx.globalCompositeOperation = "multiply";
    for (let i = 0; i < 100; i++) {
      const a = p(side === 1 ? i / 100 : 1 - i / 100, -201),
        b = p(side === 1 ? (i + 1) / 100 : 1 - (i + 1) / 100, -201);
      const c = p(side === 1 ? i / 100 : 1 - i / 100, 201);
      ctx.save();
      ctx.transform((b.x - a.x) / 8, (b.y - a.y) / 8, (c.x - a.x) / 1080, (c.y - a.y) / 1080, a.x, a.y);
      ctx.drawImage(texture, 8 * i, 0, 8, 1080, 0, 0, 8.1, 1080);
      ctx.restore();
    }
    ctx.restore();
  }

  function ribbon() {
    const points: XY[] = [];
    for (const s of [1, -1]) {
      for (let i = 0; i <= 42; i++) {
        const t = s === 1 ? i / 42 : 1 - i / 42;
        const z = -200 + 503 * t;
        const y = 40 - 43 * (1 / (1 + Math.exp(-(t - 0.82) * 53))) + 2 * sin(t * 13);
        points.push(project(s * 9 + Math.pow(t, 6) * 48, y, z));
      }
      if (s === 1) points.push(project(32, 0, 280));
    }
    ctx.save();
    ctx.shadowColor = "#33110970";
    ctx.shadowOffsetX = 2;
    ctx.shadowOffsetY = 2;
    ctx.shadowBlur = 4;
    fill(
      points,
      wash(points[0], points[42], [
        [0, "#39151e"],
        [0.38, "#913142"],
        [0.47, "#ae4c55"],
        [0.62, "#53111f"],
        [0.91, "#852036"],
        [1, "#641924"],
      ]),
    );
    ctx.restore();
  }
  function turning() {
    const progress = state.turn;
    if (Math.abs(progress) < 0.001 || Math.abs(progress) > 0.999) return;
    const rotation = PI * Math.abs(progress);
    const side = Math.sign(progress);
    function surface(z: number) {
      return Array.from({ length: 40 }, (_, i) => {
        const u = i / 39;
        const a = rotation + 0.27 * sin(PI * u) * sin(rotation);
        return project(side * u * 250 * cos(a), 38 + u * 241 * sin(a) + 42 * sin(PI * u) * (1 - sin(rotation)), z);
      });
    }
    const line = surface(201);
    fill(
      [...line, ...surface(-201).reverse()],
      wash(line[0], line[39], [
        [0, "#b69a79"],
        [0.3, "#ede0c7"],
        [0.75, "#fffaee"],
        [1, "#e2cfac"],
      ]),
      "#ccb899",
    );
  }
  function draw() {
    frame = 0;
    const ratio = canvas.width / width;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, width, height);
    transform.makeRotationX(state.pitch).multiply(camera.makeRotationY(state.angle));
    transform.scale(tmp.setScalar(Math.min(state.zoom, 1.14 - 0.18 * Math.abs(state.angle))));
    base();
    const near = state.angle < 0 ? 1 : -1;
    for (const s of [-near, near]) {
      stack(s);
      face(s);
    }
    ribbon();
    turning();
  }
  function schedule() {
    if (!frame) frame = requestAnimationFrame(draw);
  }
  function resize() {
    const size = Math.round(canvas.clientWidth * Math.min(window.devicePixelRatio * 2.5, 3));
    if (!size) return;
    canvas.width = Math.min(2400, size);
    canvas.height = Math.round((canvas.width * height) / width);
    schedule();
  }
  let start: { id: number; x: number; y: number; yaw: number; tilt: number } | undefined;
  function down(e: PointerEvent) {
    if (e.button !== 0 || start) return;
    motion?.kill();
    start = { id: e.pointerId, x: e.clientX, y: e.clientY, yaw: state.angle, tilt: state.pitch };
    canvas.setPointerCapture(e.pointerId);
  }
  function move(e: PointerEvent) {
    if (e.pointerId !== start?.id) return;
    state.angle = gsap.utils.clamp(-0.38, 0.38, start.yaw + ((e.clientX - start.x) / canvas.clientWidth) * 1.6);
    state.pitch = gsap.utils.clamp(0.32, 0.65, start.tilt + (e.clientY - start.y) / canvas.clientWidth);
    schedule();
  }
  function end(e: PointerEvent) {
    if (!start || e.pointerId !== start.id) return;
    const tap = Math.hypot(e.clientX - start.x, e.clientY - start.y) < 6;
    start = undefined;
    if (tap && e.type === "pointerup" && key) {
      const x = (e.offsetX * width) / canvas.clientWidth,
        y = (e.offsetY * height) / canvas.clientHeight;
      const left = project(0, 36, -201),
        right = project(0, 36, 201);
      const gutter = left.x + ((right.x - left.x) * (y - left.y)) / (right.y - left.y);
      read(x < gutter ? key : facing);
    }
  }
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  canvas.addEventListener("pointerdown", down);
  canvas.addEventListener("pointermove", move);
  canvas.addEventListener("pointerup", end);
  canvas.addEventListener("pointercancel", end);
  resize();
  return {
    textOf,
    show(left: Article, right: Article, dir: number) {
      if (left.number === key) return;
      const prev = key;
      key = left.number;
      facing = right.number;
      flip?.kill();
      state.turn = 0;
      const next = [
        typeset(left, false),
        typeset(
          right,
          Object.keys(data.edges).some((p) => p.split("/")[0] === left.number),
        ),
      ];
      if (!prev || reduced.matches) {
        print = next;
        schedule();
        return;
      }
      flip = gsap.to(state, {
        turn: dir,
        duration: 0.53,
        ease: "power2.inOut",
        onUpdate() {
          if (Math.abs(state.turn) >= 0.49) print = next;
          schedule();
        },
        onComplete() {
          state.turn = 0;
          print = next;
          schedule();
        },
      });
    },
    adjust(delta: number) {
      motion?.kill();
      const target = delta
        ? { zoom: gsap.utils.clamp(0.8, 1.16, state.zoom + delta) }
        : { angle: -0.155, pitch: 0.56, zoom: 1 };
      motion = gsap.to(state, {
        ...target,
        duration: reduced.matches ? 0 : 0.38,
        ease: "power2.out",
        onUpdate: schedule,
      });
    },
    destroy() {
      motion?.kill();
      flip?.kill();
      observer.disconnect();
      cancelAnimationFrame(frame);
      canvas.removeEventListener("pointerdown", down);
      canvas.removeEventListener("pointermove", move);
      canvas.removeEventListener("pointerup", end);
      canvas.removeEventListener("pointercancel", end);
    },
  };
}
