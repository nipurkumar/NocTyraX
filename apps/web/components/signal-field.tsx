
"use client";

import {
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";

type Mode = "globe" | "network";

type Point = {
  x: number;
  y: number;
  z: number;
};

const WIDTH = 680;
const HEIGHT = 560;
const CENTER_X = WIDTH / 2;
const CENTER_Y = HEIGHT / 2;
const COUNT = 54;
const TAU = Math.PI * 2;
const GOLDEN_ANGLE = Math.PI * (3 - Math.sqrt(5));

/* ==========================================
   DETERMINISTIC NETWORK GEOMETRY
========================================== */

const nodes: Point[] = Array.from(
  { length: COUNT },
  (_, i) => {
    const y = 1 - (i / (COUNT - 1)) * 2;
    const radius = Math.sqrt(1 - y * y);
    const angle = i * GOLDEN_ANGLE;

    return {
      x: Math.cos(angle) * radius,
      y,
      z: Math.sin(angle) * radius,
    };
  }
);

const edges: [number, number][] = [];

for (let i = 0; i < nodes.length; i++) {
  for (let j = i + 1; j < nodes.length; j++) {
    const a = nodes[i];
    const b = nodes[j];

    const distance = Math.hypot(
      a.x - b.x,
      a.y - b.y,
      a.z - b.z
    );

    if (distance < 0.65) {
      edges.push([i, j]);
    }
  }
}

/* ==========================================
   ACCESSIBLE MOTION PREFERENCE
========================================== */

function subscribeMotion(callback: () => void) {
  const media = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
  );

  media.addEventListener("change", callback);

  return () =>
    media.removeEventListener("change", callback);
}

function getMotionPreference() {
  return window.matchMedia(
    "(prefers-reduced-motion: reduce)"
  ).matches;
}

function getServerPreference() {
  return false;
}

/* ==========================================
   3D PROJECTION ENGINE
========================================== */

function project(
  point: Point,
  rotation: number,
  zoom: number
): Point {
  const cos = Math.cos(rotation);
  const sin = Math.sin(rotation);

  const x = point.x * cos - point.z * sin;
  const z = point.x * sin + point.z * cos;

  const tilt = -0.22;

  const y =
    point.y * Math.cos(tilt) -
    z * Math.sin(tilt);

  const depth =
    point.y * Math.sin(tilt) +
    z * Math.cos(tilt);

  const perspective = 4 / (4 - depth);

  return {
    x: CENTER_X + x * 180 * zoom * perspective,
    y: CENTER_Y + y * 180 * zoom * perspective,
    z: depth,
  };
}

function networkPoint(
  index: number,
  rotation: number,
  zoom: number
): Point {
  const ring = index % 3;
  const position = Math.floor(index / 3);

  const radius = [72, 135, 204][ring] * zoom;

  const angle =
    (position / 18) * TAU +
    ring * 0.24 +
    rotation;

  return {
    x: CENTER_X + Math.cos(angle) * radius,
    y: CENTER_Y + Math.sin(angle) * radius,
    z: 0.5,
  };
}

function circle(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  radius: number,
  fill: string
) {
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, TAU);
  ctx.fillStyle = fill;
  ctx.fill();
}

function line(
  ctx: CanvasRenderingContext2D,
  a: Point,
  b: Point,
  color: string,
  width = 1
) {
  ctx.beginPath();
  ctx.moveTo(a.x, a.y);
  ctx.lineTo(b.x, b.y);
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.stroke();
}

/* ==========================================
   BACKGROUND RENDERER
========================================== */

function drawBackground(
  ctx: CanvasRenderingContext2D
) {
  ctx.fillStyle = "#10140f";
  ctx.fillRect(0, 0, WIDTH, HEIGHT);

  const halo = ctx.createRadialGradient(
    CENTER_X,
    CENTER_Y,
    15,
    CENTER_X,
    CENTER_Y,
    290
  );

  halo.addColorStop(0, "rgba(215,244,103,0.12)");
  halo.addColorStop(0.6, "rgba(100,140,55,0.05)");
  halo.addColorStop(1, "rgba(0,0,0,0)");

  ctx.fillStyle = halo;
  ctx.fillRect(0, 0, WIDTH, HEIGHT);

  ctx.strokeStyle = "rgba(215,244,103,0.045)";
  ctx.lineWidth = 1;
  ctx.beginPath();

  for (let x = 0; x <= WIDTH; x += 28) {
    ctx.moveTo(x, 0);
    ctx.lineTo(x, HEIGHT);
  }

  for (let y = 0; y <= HEIGHT; y += 28) {
    ctx.moveTo(0, y);
    ctx.lineTo(WIDTH, y);
  }

  ctx.stroke();

  ctx.strokeStyle = "rgba(215,244,103,0.15)";
  ctx.setLineDash([3, 9]);

  ctx.beginPath();
  ctx.moveTo(CENTER_X, 25);
  ctx.lineTo(CENTER_X, HEIGHT - 25);
  ctx.moveTo(25, CENTER_Y);
  ctx.lineTo(WIDTH - 25, CENTER_Y);
  ctx.stroke();

  ctx.setLineDash([]);
}

/* ==========================================
   GLOBE GRID
========================================== */

function drawGlobeGrid(
  ctx: CanvasRenderingContext2D,
  rotation: number,
  zoom: number
) {
  function drawCurve(
    sample: (angle: number) => Point
  ) {
    let previous = project(
      sample(0),
      rotation,
      zoom
    );

    for (let i = 1; i <= 72; i++) {
      const next = project(
        sample((i / 72) * TAU),
        rotation,
        zoom
      );

      const opacity =
        previous.z + next.z > 0 ? 0.16 : 0.035;

      line(
        ctx,
        previous,
        next,
        `rgba(215,244,103,${opacity})`,
        0.7
      );

      previous = next;
    }
  }

  // Latitude lines.
  for (let i = -2; i <= 2; i++) {
    const latitude = i * Math.PI / 6;

    drawCurve(angle => ({
      x: Math.cos(latitude) * Math.cos(angle),
      y: Math.sin(latitude),
      z: Math.cos(latitude) * Math.sin(angle),
    }));
  }

  // Longitude lines.
  for (let i = 0; i < 6; i++) {
    const longitude = i * Math.PI / 6;

    drawCurve(angle => ({
      x: Math.cos(angle) * Math.cos(longitude),
      y: Math.sin(angle),
      z: Math.cos(angle) * Math.sin(longitude),
    }));
  }
}

/* ==========================================
   ORBITAL GRAPHICS
========================================== */

function drawOrbits(
  ctx: CanvasRenderingContext2D,
  time: number,
  zoom: number
) {
  ctx.save();
  ctx.translate(CENTER_X, CENTER_Y);
  ctx.rotate(-0.32);

  const rings = [216, 235, 252];

  rings.forEach((radius, i) => {
    ctx.beginPath();

    ctx.ellipse(
      0,
      0,
      radius * zoom,
      radius * zoom * 0.43,
      0,
      0,
      TAU
    );

    ctx.strokeStyle =
      `rgba(215,244,103,${0.22 - i * 0.045})`;

    ctx.lineWidth = 1;
    ctx.setLineDash(i === 1 ? [3, 9] : []);
    ctx.stroke();

    const angle = time * (0.45 + i * 0.12) + i * 2;

    const x = Math.cos(angle) * radius * zoom;
    const y = Math.sin(angle) * radius * zoom * 0.43;

    circle(ctx, x, y, 8, "rgba(215,244,103,0.10)");
    circle(ctx, x, y, 3, "#d7f467");
  });

  ctx.restore();
}

/* ==========================================
   SIGNAL NETWORK RENDERER
========================================== */

function drawConnections(
  ctx: CanvasRenderingContext2D,
  points: Point[],
  time: number
) {
  edges.forEach(([from, to], index) => {
    const a = points[from];
    const b = points[to];

    const depth = (a.z + b.z + 2) / 4;

    line(
      ctx,
      a,
      b,
      `rgba(215,244,103,${0.04 + depth * 0.23})`
    );

    // Selected connections carry animated pulses.
    if (index % 7 === 0) {
      const progress = (time * 0.35 + index * 0.17) % 1;

      const x = a.x + (b.x - a.x) * progress;
      const y = a.y + (b.y - a.y) * progress;

      circle(ctx, x, y, 5, "rgba(215,244,103,0.12)");
      circle(ctx, x, y, 1.8, "#efffc2");
    }
  });
}

function drawNodes(
  ctx: CanvasRenderingContext2D,
  points: Point[],
  time: number
) {
  const ordered = points
    .map((point, index) => ({ ...point, index }))
    .sort((a, b) => a.z - b.z);

  ordered.forEach(point => {
    const depth = (point.z + 1) / 2;
    const highlighted = point.index % 11 === 0;

    const radius = highlighted
      ? 3.6
      : 1.2 + depth * 1.5;

    if (highlighted) {
      const pulse =
        8 + Math.sin(time * 2 + point.index) * 3;

      circle(
        ctx,
        point.x,
        point.y,
        pulse,
        "rgba(215,244,103,0.10)"
      );

      ctx.beginPath();
      ctx.arc(point.x, point.y, 7, 0, TAU);
      ctx.strokeStyle = "rgba(215,244,103,0.45)";
      ctx.lineWidth = 1;
      ctx.stroke();
    }

    circle(
      ctx,
      point.x,
      point.y,
      radius,
      highlighted
        ? "#efffc2"
        : `rgba(215,244,103,${0.35 + depth * 0.6})`
    );
  });
}

/* ==========================================
   GRAPHICS HUD
========================================== */

function drawHud(
  ctx: CanvasRenderingContext2D,
  mode: Mode,
  zoom: number
) {
  ctx.font = "11px monospace";
  ctx.fillStyle = "#d7f467";

  ctx.fillText("NTX / SIGNAL INTELLIGENCE", 25, 32);

  ctx.fillStyle = "#a9b49c";

  ctx.fillText(
    mode === "globe"
      ? "01 / SPHERICAL NETWORK"
      : "02 / NETWORK TOPOLOGY",
    25,
    50
  );

  ctx.textAlign = "right";
  ctx.fillText("ILLUSTRATIVE MODEL", WIDTH - 25, 32);
  ctx.fillText(
    `ZOOM ${Math.round(zoom * 100)}%`,
    WIDTH - 25,
    50
  );

  ctx.textAlign = "left";

  ctx.fillText(
    `${nodes.length} MODEL NODES`,
    25,
    HEIGHT - 38
  );

  ctx.fillText(
    `${edges.length} MODEL LINKS`,
    25,
    HEIGHT - 20
  );

  ctx.textAlign = "right";
  ctx.fillStyle = "#d7f467";

  ctx.fillText(
    "SYNTHETIC / NON-OPERATIONAL",
    WIDTH - 25,
    HEIGHT - 20
  );

  ctx.textAlign = "left";
}

/* ==========================================
   MAIN SCENE
========================================== */

function renderScene(
  ctx: CanvasRenderingContext2D,
  canvas: HTMLCanvasElement,
  mode: Mode,
  time: number,
  rotation: number,
  zoom: number
) {
  ctx.setTransform(
    canvas.width / WIDTH,
    0,
    0,
    canvas.height / HEIGHT,
    0,
    0
  );

  drawBackground(ctx);

  const angle =
    rotation + (mode === "globe" ? time * 0.18 : 0);

  const points = nodes.map((node, i) =>
    mode === "globe"
      ? project(node, angle, zoom)
      : networkPoint(i, angle, zoom)
  );

  if (mode === "globe") {
    drawGlobeGrid(ctx, angle, zoom);
    drawOrbits(ctx, time, zoom);
  } else {
    [72, 135, 204].forEach(radius => {
      ctx.beginPath();

      ctx.arc(
        CENTER_X,
        CENTER_Y,
        radius * zoom,
        0,
        TAU
      );

      ctx.strokeStyle = "rgba(215,244,103,0.14)";
      ctx.setLineDash([3, 7]);
      ctx.stroke();
      ctx.setLineDash([]);
    });
  }

  drawConnections(ctx, points, time);
  drawNodes(ctx, points, time);
  drawHud(ctx, mode, zoom);
}

/* ==========================================
   REACT COMPONENT
========================================== */

export function SignalField() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const timeRef = useRef(0);

  const [mode, setMode] = useState<Mode>("globe");
  const [paused, setPaused] = useState(false);
  const [rotation, setRotation] = useState(0);
  const [zoom, setZoom] = useState(1);
  const [unavailable, setUnavailable] = useState(false);

  const reducedMotion = useSyncExternalStore(
    subscribeMotion,
    getMotionPreference,
    getServerPreference
  );

  const motionEnabled = !paused && !reducedMotion;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d", {
      alpha: false,
    });

    if (!ctx) {
      setUnavailable(true);
      return;
    }

    let frame: number | null = null;
    let last = 0;
    let visible = true;
    let disposed = false;

    function paint() {
      if (disposed) return;

      renderScene(
        ctx!,
        canvas!,
        mode,
        timeRef.current,
        rotation,
        zoom
      );
    }

    function canAnimate() {
      return (
        !disposed &&
        motionEnabled &&
        visible &&
        !document.hidden
      );
    }

    function animate(now: number) {
      frame = null;

      if (!canAnimate()) return;

      // Limit rendering to approximately 30 FPS.
      if (!last || now - last >= 32) {
        const delta = last
          ? Math.min((now - last) / 1000, 0.1)
          : 0;

        timeRef.current += delta;
        last = now;
        paint();
      }

      frame = requestAnimationFrame(animate);
    }

    function reconcile() {
      if (frame !== null) {
        cancelAnimationFrame(frame);
        frame = null;
      }

      last = 0;

      if (!document.hidden && visible) {
        paint();
      }

      if (canAnimate()) {
        frame = requestAnimationFrame(animate);
      }
    }

    function resize() {
      const rect = canvas!.getBoundingClientRect();

      // Cap pixel density to reduce GPU/CPU workload.
      const dpr = Math.min(
        window.devicePixelRatio || 1,
        1.5
      );

      canvas!.width = Math.max(
        1,
        Math.round(rect.width * dpr)
      );

      canvas!.height = Math.max(
        1,
        Math.round(rect.height * dpr)
      );

      paint();
    }

    const resizeObserver = new ResizeObserver(resize);
    resizeObserver.observe(canvas);

    const intersectionObserver = new IntersectionObserver(
      entries => {
        visible = entries[0]?.isIntersecting ?? false;
        reconcile();
      },
      { threshold: 0.05 }
    );

    intersectionObserver.observe(canvas);

    document.addEventListener(
      "visibilitychange",
      reconcile
    );

    resize();
    reconcile();

    return () => {
      disposed = true;

      if (frame !== null) {
        cancelAnimationFrame(frame);
      }

      resizeObserver.disconnect();
      intersectionObserver.disconnect();

      document.removeEventListener(
        "visibilitychange",
        reconcile
      );
    };
  }, [mode, motionEnabled, rotation, zoom]);

  return (
    <figure className="signal-figure ntx-cinema">
      <div className="ntx-cinema-header">
        <span className="mono">
          <span className="ntx-status-dot" />
          SIGNAL VISUALIZATION
        </span>

        <span className="ntx-cinema-tag mono">
          SYNTHETIC
        </span>
      </div>

      <div className="ntx-canvas-stage">
        <canvas
          ref={canvasRef}
          className="ntx-canvas"
          width={WIDTH}
          height={HEIGHT}
          hidden={unavailable}
          role="img"
          aria-label={
            mode === "globe"
              ? "Illustrative rotating spherical security network"
              : "Illustrative concentric network topology"
          }
        >
          Abstract visualization of interconnected
          fictional security signals.
        </canvas>

        {unavailable && (
          <p className="ntx-graphics-fallback">
            Graphics rendering is unavailable.
            You can still explore Mission Control.
          </p>
        )}

        <div
          className="ntx-canvas-vignette"
          aria-hidden="true"
        />
      </div>

      <div className="ntx-graphics-controls">
        <div
          className="ntx-mode-switch"
          role="group"
          aria-label="Visualization mode"
        >
          <button
            type="button"
            aria-pressed={mode === "globe"}
            onClick={() => setMode("globe")}
          >
            Globe
          </button>

          <button
            type="button"
            aria-pressed={mode === "network"}
            onClick={() => setMode("network")}
          >
            Topology
          </button>
        </div>

        <div
          className="ntx-view-controls"
          role="group"
          aria-label="View controls"
        >
          <button
            type="button"
            className="button"
            aria-label="Rotate left"
            onClick={() => setRotation(r => r - 0.25)}
          >
            ↶
          </button>

          <button
            type="button"
            className="button"
            aria-label="Rotate right"
            onClick={() => setRotation(r => r + 0.25)}
          >
            ↷
          </button>

          <button
            type="button"
            className="button"
            aria-label="Zoom out"
            disabled={zoom <= 0.8}
            onClick={() =>
              setZoom(z => Math.max(0.8, z - 0.1))
            }
          >
            −
          </button>

          <button
            type="button"
            className="button"
            aria-label="Zoom in"
            disabled={zoom >= 1.12}
            onClick={() =>
              setZoom(z => Math.min(1.12, z + 0.1))
            }
          >
            +
          </button>
        </div>
      </div>

      <figcaption>
        <span className="mono">
          {reducedMotion
            ? "REDUCED MOTION"
            : paused
              ? "MOTION PAUSED"
              : "PROCEDURAL GRAPHICS"}
        </span>

        <button
          type="button"
          className="button"
          disabled={reducedMotion || unavailable}
          onClick={() => setPaused(p => !p)}
        >
          {reducedMotion
            ? "Motion disabled"
            : paused
              ? "Resume motion"
              : "Pause motion"}
        </button>
      </figcaption>
    </figure>
  );
}
