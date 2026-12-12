import {
  AdditiveBlending,
  BufferGeometry,
  Float32BufferAttribute,
  OrthographicCamera,
  Points,
  Quaternion,
  Scene,
  ShaderMaterial,
  Vector3,
  WebGLRenderer,
} from "three";
import gsap from "gsap";
import data from "./references.json";

const { cos, sin, sqrt, pow } = Math;
const articles = data.articles;
const index = new Map(articles.map((a, i) => [a.number, i]));
const links = Object.entries(data.edges).flatMap(([source, targets]) =>
  targets.map((target) => [source.split("/")[0], target.split("/")[0]]),
);

const ice = [0.55, 0.91, 1];
const sea = [0.045, 0.39, 0.98];

// Each article occupies one strand of the sphere. Tilt and curvature belong
// to the layout. Only paths read from the snapshot connect two headings.
function strand(y: number, a: number, r = 1) {
  const width = sqrt(1 - y * y);
  const t =
    Math.asin(y) + width * (0.32 * sin(2 * a + 3 * y) + 0.128 * cos(3 * a - y * 6) + 0.047 * sin(a * 5 + 6 * y));
  const radius = r * (1 + 0.025 * sin(a * 3 + 5 * y) * width);
  return new Vector3(sin(a) * cos(t) * radius, sin(t) * radius, cos(a) * cos(t) * radius).applyAxisAngle(
    axis,
    0.12,
  );
}
const axis = new Vector3(0, 0, 1);
function layout(i: number) {
  const n = articles.length;
  const y = (2 * (((i * 163) % n) + 0.5)) / n - 1;
  const a = ((i * 163) % n) * 2.399963;
  return { a, y };
}
const coords = articles.map(({ number }, i) => {
  // Spread the introductory example out so each label can be read.
  if (number === "59") return new Vector3(0.23, 0.49, 0.84).normalize();
  if (number === "54") return new Vector3(-0.62, -0.04, 0.78).normalize();
  if (number === "51") return new Vector3(0.37, -0.5, 0.78).normalize();
  const { a, y } = layout(i);
  return strand(y, a);
});

function buildCloud() {
  const routes: number[] = [];
  const positions: number[] = [],
    colors: number[] = [],
    sizes: number[] = [];
  let seed = 135;
  const rand = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  function dot(p: Vector3, size: number, col: number[], power: number, from = 0, t = 0) {
    routes.push(from, t);
    positions.push(p.x, p.y, p.z);
    colors.push(col[0] * power, col[1] * power, col[2] * power);
    sizes.push(size);
  }
  for (const [i, article] of articles.entries()) {
    const { a, y } = layout(i);
    const len = 1.1 + rand() * 2.9;
    const tone = rand();
    const color = tone > 0.85 ? ice : tone > 0.56 ? [0.07, 0.7, 1] : sea;
    const strength = 0.23 + pow(rand(), 2) * 0.85;
    const samples = Math.round(len * 222);
    for (let k = 0; k < samples; k++) {
      const u = k / samples;
      const angle = a + (u - 0.5) * len;
      const t = strand(y, angle, 1 + (rand() - 0.5) * 0.004);
      const energy = pow(sin(u * Math.PI), 1.4) * strength;
      dot(t, 1.65 + rand() * 0.74, color, energy);
      if (rand() > 0.58)
        dot(t.multiplyScalar(0.87 + rand() * 0.27), 1.45 + rand() * 1.35, color, energy * rand() * 0.78);
    }
    // One pin per indexed heading. The luminous footprint grows with the
    // number of spans indexed beneath it.
    const s = Math.min(7, 2 + sqrt(article.count) * 0.75);
    const p = coords[i];
    dot(p, s * 5, sea, 0.24);
    dot(p, s * 1.5, ice, 0.92);
    dot(p, s, [1, 1, 1], 1.7);
    for (let k = 0; k < article.count; k++) {
      const t = (k + 1) * 2.39996;
      const v = new Vector3(cos(t), sin(t), cos(t * 1.6)).multiplyScalar(0.015 + sqrt(k) * 0.008);
      dot(v.add(p), 1.4 + rand() * 1.7, ice, 0.8);
    }
  }
  // Direct references sharing endpoints use adjacent parallel paths.
  const lanes = new Map<string, number>();
  for (const [from, to] of links) {
    const key = from + "/" + to;
    const lane = lanes.get(key) || 0;
    lanes.set(key, lane + 1);
    const p = coords[index.get(from)!],
      q = coords[index.get(to)!];
    const bend = new Vector3().crossVectors(p, q).normalize();
    const focus = from === "59" || from === "54";
    const steps = 740;
    const id = index.get(from)! + 1;
    for (let i = 0; i <= steps; i++) {
      const t = i / steps,
        h = sin(Math.PI * t);
      const pos = p
        .clone()
        .lerp(q, t)
        .normalize()
        .multiplyScalar(1 + h * (0.18 + lane * 0.047));
      pos.addScaledVector(bend, h * (focus ? 0.245 + lane * 0.05 : 0.08 + lane * 0.012));
      dot(pos, 1.85, ice, 0.32, id, t);
      dot(pos, 8, sea, 0.012, id, t);
    }
    for (const node of [p, q]) {
      dot(node, 18, ice, 0.32, id, node === p ? 0 : 1);
      dot(node, 6, ice, 1.6, id, node === p ? 0 : 1);
    }
  }
  return { positions, colors, sizes, routes };
}

type Cloud = ReturnType<typeof buildCloud>;
function renderCloud(canvas: HTMLCanvasElement, cloud: Cloud) {
  const { positions, colors, sizes, routes } = cloud;
  const gl = canvas.getContext("webgl2", { alpha: true, antialias: false });
  if (!gl) {
    // Browsers without WebGL keep the same projections and picking logic.
    const ctx = canvas.getContext("2d")!;
    const v = new Vector3();
    return {
      draw(q: Quaternion, scale: number, px: number, selected: string, progress: number) {
        const c = canvas.width / 2;
        ctx.clearRect(0, 0, c * 2, c * 2);
        ctx.globalCompositeOperation = "lighter";
        const origin = index.get(selected)! + 1;
        for (let i = 0; i < sizes.length; i++) {
          const s = sizes[i];
          if (!routes[i * 2] && s < 3 && i % 3) continue;
          if (s === 8 && routes[i * 2]) continue;
          v.fromArray(positions, i * 3).applyQuaternion(q);
          if (v.z < -0.22) continue;
          const k = Math.min(1, colors[3 * i + 2] + colors[3 * i]) * (s < 2 ? 0.92 : 0.62);
          ctx.globalAlpha = k * (v.z < 0 ? 0.32 : 1) * (routes[i * 2] && routes[i * 2] !== origin ? 0.55 : 1);
          ctx.fillStyle =
            routes[i * 2] === origin || (selected === "59" && routes[i * 2] === index.get("54")! + 1)
              ? "#ff892f"
              : colors[i * 3] > 0.14
                ? "#b9efff"
                : "#2076db";
          const r = Math.min(6, s) * px * 0.75;
          ctx.fillRect(c + v.x * scale * c - r / 2, c - v.y * scale * c - r / 2, r, r);
        }
      },
      dispose() {},
    };
  }
  const renderer = new WebGLRenderer({ canvas, context: gl, alpha: true, antialias: false });
  const scene = new Scene();
  const camera = new OrthographicCamera(-1, 1, 1, -1, 0.1, 10);
  camera.position.z = 4;
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new Float32BufferAttribute(positions, 3));
  geometry.setAttribute("tone", new Float32BufferAttribute(colors, 3));
  geometry.setAttribute("size", new Float32BufferAttribute(sizes, 1));
  geometry.setAttribute("route", new Float32BufferAttribute(routes, 2));
  const material = new ShaderMaterial({
    transparent: true,
    premultipliedAlpha: true,
    blending: AdditiveBlending,
    depthWrite: false,
    depthTest: false,
    uniforms: { pixel: { value: 1 }, focusIndex: { value: 0 }, secondHop: { value: -1 }, progress: { value: 1 } },
    vertexShader: `
      attribute vec3 tone;
      attribute float size;
      attribute vec2 route;
      uniform float focusIndex,secondHop,progress;
      uniform float pixel;
      varying vec3 tint;
      void main(){
        vec4 p=modelMatrix*vec4(position,1.);
        float z=normalize(p.xyz).z;
        float front=smoothstep(-.4,.38,z);
        float edge=pow(1.-abs(z),3.);
        tint=tone*(.085+.78*front+edge*.14);
        gl_PointSize=max(1.,size*pixel);
        if(route.x==focusIndex || route.x==secondHop){
          float t=route.x==secondHop ? .48+route.y*.52 : route.y*.52;
          if(secondHop<0.) t=route.y;
          float phase=smoothstep(t-.07,t,progress);
          float pulse=1.-smoothstep(0.,.08,abs(progress*1.12-t));
          float glow=size==8. ? .048 : size>4. ? .55 : .88;
          vec3 accent=vec3(1.,.38,.096)*(glow+pulse*.6);
          tint=mix(tint,accent,phase);
          gl_PointSize*=1.+.44*phase;
        }
        gl_Position=projectionMatrix*viewMatrix*p;
      }`,
    fragmentShader: `
      varying vec3 tint;
      void main(){
        vec2 d=gl_PointCoord-.5;
        float a=max(0.,1.-4.*dot(d,d));
        gl_FragColor=vec4(tint*a*a,0.);
      }`,
  });
  const stars = new Points(geometry, material);
  scene.add(stars);
  let previous = 0;
  return {
    draw(q: Quaternion, scale: number, px: number, selected: string, progress: number) {
      if (previous !== canvas.width) {
        previous = canvas.width;
        renderer.setSize(previous, previous, false);
      }
      material.uniforms.pixel.value = px;
      material.uniforms.focusIndex.value = index.get(selected)! + 1;
      material.uniforms.secondHop.value = selected === "59" ? index.get("54")! + 1 : -1;
      material.uniforms.progress.value = progress;
      stars.quaternion.copy(q);
      stars.scale.setScalar(scale);
      renderer.render(scene, camera);
    },
    dispose() {
      geometry.dispose();
      material.dispose();
      renderer.dispose();
    },
  };
}

export function mountGlobe(canvas: HTMLCanvasElement, pick: (n: string) => void) {
  const parent = canvas.parentElement!;
  const renderer = renderCloud(canvas, buildCloud());
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const labels = Array.from(parent.querySelectorAll<HTMLElement>("[data-pin-number]"));
  const tip = parent.querySelector<HTMLElement>(".pin-tip")!;
  const orientation = new Quaternion(),
    v = new Vector3();
  const state = { scale: 0.715, progress: 1 };
  const curve = gsap.parseEase("power3.inOut");
  let px = 1,
    selected = "59",
    drag: { x: number; y: number; base: Quaternion; moved: boolean; id: number } | null = null;
  let anim: gsap.core.Tween | undefined,
    frame = 0;
  function render() {
    frame = 0;
    renderer.draw(orientation, state.scale, px, selected, state.progress);
    const used: { x: number; y: number }[] = [];
    for (const [i, label] of labels.entries()) {
      const n = i === 0 ? selected : label.dataset.pinNumber!;
      v.copy(coords[index.get(n)!]).applyQuaternion(orientation);
      const x = 50 + 50 * v.x * state.scale,
        y = 50 - 50 * v.y * state.scale;
      const hidden =
        v.z < -0.07 ||
        x < 6 ||
        x > 94 ||
        y < 7 ||
        y > 93 ||
        (i > 0 && (selected !== "59" || used.some((p) => Math.abs(p.x - x) < 23 && Math.abs(p.y - y) < 15)));
      label.hidden = hidden;
      if (hidden) continue;
      used.push({ x, y });
      label.style.left = x + "%";
      label.style.top = y + "%";
      label.dataset.side = x > 68 ? "left" : x < 24 ? "right" : i === 1 ? "left" : "right";
      label.dataset.down = y > 53 ? "true" : "false";
    }
  }
  function schedule() {
    if (!frame) frame = requestAnimationFrame(render);
  }
  function resize() {
    const width = canvas.clientWidth;
    if (!width) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2, 1600 / width);
    const size = Math.round(width * dpr);
    if (canvas.width !== size) {
      canvas.width = canvas.height = size;
    }
    px = dpr * Math.max(0.7, Math.min(width / 720, 1.4));
    schedule();
  }
  function locate(e: PointerEvent) {
    const box = canvas.getBoundingClientRect();
    const x = e.clientX - box.left,
      y = e.clientY - box.top,
      c = box.width / 2;
    let best = -1,
      distance = Math.max(10, box.width * 0.019);
    for (let i = 0; i < coords.length; i++) {
      v.copy(coords[i]).applyQuaternion(orientation);
      if (v.z < 0) continue;
      const d = Math.hypot(x - c * (1 + v.x * state.scale), y - c * (1 - v.y * state.scale));
      if (d < distance) {
        distance = d;
        best = i;
      }
    }
    return { a: articles[best], x, y, c };
  }
  function move(e: PointerEvent) {
    if (drag) {
      if (drag.id !== e.pointerId) return;
      const dx = e.clientX - drag.x,
        dy = e.clientY - drag.y;
      const dist = Math.hypot(dx, dy);
      if (!drag.moved && dist < 5) return;
      drag.moved = true;
      orientation
        .setFromAxisAngle(v.set(dy, dx, 0).normalize(), (dist * 3.7) / canvas.clientWidth)
        .multiply(drag.base);
      schedule();
      return;
    }
    if (e.pointerType === "touch") return;
    const { a, x, y, c } = locate(e);
    canvas.style.cursor = a ? "pointer" : "grab";
    tip.hidden = !a;
    if (a) {
      tip.textContent = "Điều " + a.number + " · " + a.title;
      tip.style.left = Math.min(Math.max(x, 122), 2 * c - 122) + "px";
      tip.style.top = (y < 90 ? y + 100 : y - 12) + "px";
    }
  }
  function hide() {
    tip.hidden = true;
  }
  function start(e: PointerEvent) {
    if (e.button !== 0 || drag) return;
    hide();
    anim?.kill();
    state.progress = 1;
    schedule();
    canvas.style.cursor = "grabbing";
    canvas.setPointerCapture(e.pointerId);
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY, base: orientation.clone(), moved: false };
  }
  function end(e: PointerEvent) {
    if (drag?.id !== e.pointerId) return;
    const tap = !drag.moved && e.type === "pointerup";
    drag = null;
    canvas.style.cursor = "grab";
    if (tap) {
      const { a } = locate(e);
      if (a) pick(a.number);
    }
  }
  function rotate(to: Quaternion, scale: number, trace = false) {
    anim?.kill();
    hide();
    const from = orientation.clone(),
      start = state.scale;
    const obj = { t: 0 };
    anim = gsap.to(obj, {
      t: 1,
      duration: reduced.matches ? 0 : trace ? 1.5 : 0.38,
      ease: "none",
      onUpdate() {
        state.progress = trace ? Math.max(0, (obj.t - 0.32) / 0.68) : 1;
        const amount = curve(Math.min(1, obj.t * (trace ? 2 : 1)));
        orientation.slerpQuaternions(from, to, amount);
        state.scale = start + (scale - start) * amount;
        schedule();
      },
    });
  }
  function focus(n: string) {
    selected = n;
    const q = new Quaternion();
    if (n !== "59")
      q.setFromUnitVectors(coords[index.get(n)!].clone().normalize(), new Vector3(-0.1, 0.12, 0.98).normalize());
    rotate(
      q,
      0.715,
      links.some(([origin]) => origin === n),
    );
  }
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  resize();
  canvas.addEventListener("webglcontextrestored", schedule);
  canvas.addEventListener("pointermove", move);
  canvas.addEventListener("pointerdown", start);
  canvas.addEventListener("pointerup", end);
  canvas.addEventListener("pointercancel", end);
  canvas.addEventListener("pointerleave", hide);
  return {
    focus,
    zoom(delta: number) {
      rotate(orientation.clone(), Math.min(1.24, Math.max(0.5, state.scale + delta)));
    },
    destroy() {
      observer.disconnect();
      anim?.kill();
      cancelAnimationFrame(frame);
      renderer.dispose();
      canvas.removeEventListener("webglcontextrestored", schedule);
      canvas.removeEventListener("pointermove", move);
      canvas.removeEventListener("pointerdown", start);
      canvas.removeEventListener("pointerup", end);
      canvas.removeEventListener("pointercancel", end);
      canvas.removeEventListener("pointerleave", hide);
    },
  };
}
