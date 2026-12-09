"use client";

import { useState } from "react";
import { initialOrbit, projectSphere, spherePoint, type Orbit } from "../../lib/orbit-scene";
import { OrbitViewport } from "./orbit-viewport";

export type TimelineEvent = { id: string; category: string; severity: string; occurred_at: string };
export type CorrelationGroup = { source: string; window_start: string; event_count: number; categories: string[]; risk_score: number; event_ids: string[]; timeline: TimelineEvent[] };
const tones: Record<string, string> = { critical: "var(--critical)", high: "var(--high)", medium: "var(--medium)", low: "var(--low)", info: "var(--info)" };

export function CorrelationScene({ group }: { group: CorrelationGroup }) {
  const [orbit, setOrbit] = useState<Orbit>({...initialOrbit});
  const [cursor, setCursor] = useState(0);
  const events = group.timeline.slice(0, 48);
  const selected = events[Math.min(cursor, events.length - 1)];
  const nodes = events.map((event, i) => ({
    event, ...projectSphere(spherePoint(i % 2 ? 22 : -22, -150 + i * 300 / Math.max(1, events.length - 1)), orbit),
  }));
  const center = projectSphere([0,0,0], orbit);
  return <section className="nx-panel phase24-spatial">
    <div className="phase24-heading"><div><span className="mono mission-kicker">RECORDED RELATIONSHIPS / LOGICAL 3D</span><h2>{group.source}</h2></div><span className="r5-chip">Risk {group.risk_score}/100</span></div>
    <p>Edges represent shared source identity, not proven causality. {events.length} of {group.event_count} chronological events shown.</p>
    <OrbitViewport orbit={orbit} onChange={setOrbit} label={`Logical relationship graph for ${group.source}`}>
      <g>{nodes.map(n => <line key={n.event.id} x1={center.x} y1={center.y} x2={n.x} y2={n.y} stroke={tones[n.event.severity] ?? "var(--muted)"} opacity={n.event.id === selected?.id ? .95 : .3} strokeWidth={n.event.id === selected?.id ? 2 : 1}/>)}</g>
      <circle cx={center.x} cy={center.y} r="18" fill="var(--panel)" stroke="var(--accent)" strokeWidth="2"/>
      <text x={center.x} y={center.y+4} textAnchor="middle" fill="var(--fg)" fontSize="9">SRC</text>
      {[...nodes].sort((a,b)=>a.depth-b.depth).map(n => <g key={n.event.id}>
        <circle cx={n.x} cy={n.y} r={n.event.id === selected?.id ? 10 : 5} fill={tones[n.event.severity] ?? "var(--muted)"} opacity={n.event.id === selected?.id ? 1 : .75}/>
        {n.event.id === selected?.id && <circle cx={n.x} cy={n.y} r="15" fill="none" stroke="var(--accent)" className="phase24-pulse"/>}
      </g>)}
    </OrbitViewport>
    {selected && <div className="phase24-timeline"><label>Timeline position {Math.min(cursor,events.length-1)+1}/{events.length}<input type="range" min="0" max={events.length-1} value={Math.min(cursor,events.length-1)} onChange={e=>setCursor(Number(e.target.value))}/></label><div className="phase24-heading"><strong>{selected.category} · {selected.severity}</strong><time>{new Date(selected.occurred_at).toLocaleString()}</time></div><small className="mono">Event {selected.id}</small></div>}
  </section>;
}
