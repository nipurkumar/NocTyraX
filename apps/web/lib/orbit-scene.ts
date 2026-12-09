import type { sourceTopology } from "./telemetry-view";

export type Orbit = { yaw: number; pitch: number; zoom: number };
export type Vector = readonly [number, number, number];
export const initialOrbit: Orbit = { yaw: 24, pitch: -12, zoom: 1 };
const clamp = (n: number, min: number, max: number) => Math.max(min, Math.min(max, n));
export function boundedOrbit(next: Orbit): Orbit {
  return {
    yaw: clamp(Number.isFinite(next.yaw) ? next.yaw : 24, -180, 180),
    pitch: clamp(Number.isFinite(next.pitch) ? next.pitch : -12, -65, 65),
    zoom: clamp(Number.isFinite(next.zoom) ? next.zoom : 1, .8, 1.3),
  };
}
export function dragOrbit(start: Orbit, dx: number, dy: number): Orbit {
  return boundedOrbit({ ...start, yaw: start.yaw + dx * .45, pitch: start.pitch + dy * .35 });
}
const rad = Math.PI / 180;
export function spherePoint(latitude: number, longitude: number): Vector {
  const lat = latitude * rad, lon = longitude * rad;
  return [Math.cos(lat) * Math.sin(lon), Math.sin(lat), Math.cos(lat) * Math.cos(lon)];
}
export function projectSphere(point: Vector, orbit: Orbit, radius = 116) {
  const { yaw, pitch, zoom } = boundedOrbit(orbit);
  const a = yaw * rad, b = pitch * rad;
  const [x,y,z] = point;
  const xx = x*Math.cos(a) + z*Math.sin(a);
  const zz = -x*Math.sin(a) + z*Math.cos(a);
  const yy = y*Math.cos(b) - zz*Math.sin(b);
  const depth = y*Math.sin(b) + zz*Math.cos(b);
  return { x: 300 + xx*radius*zoom, y: 160 - yy*radius*zoom, depth };
}
type Topology = ReturnType<typeof sourceTopology>;

// Coordinates are a deterministic display layout, never geographic coordinates.
export function logicalScene(topology: Topology) {
  const sources = topology.sources.map((source, index) => ({
    id: `source:${source.name}`, label: source.name, kind: "source" as const,
    count: source.count, point: spherePoint(30, -135 + index * 270 / Math.max(1, topology.sources.length - 1)),
  }));
  const categories = topology.categories.map((category, index) => ({
    id: `category:${category}`, label: category, kind: "category" as const,
    count: topology.links.filter(link => link.category === category).reduce((n, link) => n + link.count, 0),
    point: spherePoint(-30, -120 + index * 240 / Math.max(1, topology.categories.length - 1)),
  }));
  return {
    nodes: [...sources, ...categories],
    edges: topology.links.map(link => ({
      from: `source:${link.source}`, to: `category:${link.category}`, count: link.count,
    })),
  };
}

export function sphereGrid(): Vector[][] {
  const lines: Vector[][] = [];
  for (let lat = -60; lat <= 60; lat += 30) {
    lines.push(Array.from({length: 49}, (_, i) => spherePoint(lat, i * 7.5)));
  }
  for (let lon = 0; lon < 360; lon += 30) {
    lines.push(Array.from({length: 25}, (_, i) => spherePoint(-90 + i * 7.5, lon)));
  }
  return lines;
}

// Keep all graph nodes inside the viewport even at extreme orbit angles.
export function fitInvestigation<T extends { x: number; y: number; scale: number }>(
  nodes: readonly T[], zoom: number,
) {
  const maxX = Math.max(1,...nodes.map(node=>Math.abs(node.x-300)+24*node.scale));
  const maxY = Math.max(1,...nodes.map(node=>Math.abs(node.y-150)+24*node.scale));
  const fit = Math.min(1,260/(maxX*1.3),130/(maxY*1.3));
  const scale = fit*boundedOrbit({...initialOrbit,zoom}).zoom;
  return nodes.map(node=>({...node,x:300+(node.x-300)*scale,y:160+(node.y-150)*scale,scale:node.scale*scale}));
}
