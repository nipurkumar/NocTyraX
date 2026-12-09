"use client";

import { useMemo, useState } from "react";
import { sourceTopology } from "../../lib/telemetry-view";
import { initialOrbit, logicalScene, projectSphere, sphereGrid } from "../../lib/orbit-scene";
import type { TelemetryEvent } from "../../lib/soc";
import { OrbitViewport } from "./orbit-viewport";

const grid = sphereGrid();
export function LogicalGlobe({ events, source }: { events: readonly TelemetryEvent[]; source: string }) {
  const [orbit, setOrbit] = useState(initialOrbit);
  const scene = useMemo(()=>logicalScene(sourceTopology(events)),[events]);
  const projected = scene.nodes.map(node=>({...node,...projectSphere(node.point,orbit)}));
  const byId = new Map(projected.map(node=>[node.id,node]));
  const radius = 116*orbit.zoom;
  const selected = source ? `source:${source}` : "";
  return <OrbitViewport orbit={orbit} onChange={setOrbit} label="Logical sphere of reported source and category associations. Positions are illustrative, not geographic. Exact relationships are listed below.">
    <circle cx="300" cy="160" r={radius+10} fill="none" stroke="var(--accent)" strokeOpacity=".15" strokeDasharray="2 8"/>
    <circle cx="300" cy="160" r={radius} fill="var(--panel)" stroke="var(--edge)" strokeWidth="1.2"/>
    {grid.map((line,index)=>{
      const points = line.map(point=>projectSphere(point,orbit));
      const paths = { front:"", back:"" };
      points.slice(1).forEach((point,i)=>{
        const prev=points[i], side=point.depth+prev.depth>=0 ? "front" : "back";
        paths[side] += `M${prev.x.toFixed(2)} ${prev.y.toFixed(2)}L${point.x.toFixed(2)} ${point.y.toFixed(2)}`;
      });
      return <g key={index}><path d={paths.back} stroke="var(--accent)" strokeWidth=".65" opacity=".055" fill="none"/><path d={paths.front} stroke="var(--accent)" strokeWidth=".65" opacity=".24" fill="none"/></g>;
    })}
    {scene.edges.map(edge=>{
      const from=byId.get(edge.from), to=byId.get(edge.to);
      if (!from || !to) return null;
      return <path key={`${edge.from}:${edge.to}`} d={`M${from.x} ${from.y} Q300 160 ${to.x} ${to.y}`} stroke="var(--accent)" fill="none" strokeWidth={Math.min(3,1+edge.count/5)} opacity={selected && selected!==edge.from ? .12 : .68}><title>{from.label} → {to.label}: {edge.count}</title></path>;
    })}
    {[...projected].sort((a,b)=>a.depth-b.depth).map(node=><g key={node.id} opacity={selected && node.kind==="source" && selected!==node.id ? .3 : node.depth<0 ? .58 : 1}>
      <circle cx={node.x} cy={node.y} r={node.id===selected?12:8} fill={node.kind==="source"?"var(--accent)":"var(--info)"} opacity=".15"/>
      <circle cx={node.x} cy={node.y} r={node.kind==="source"?5:4} fill={node.kind==="source"?"var(--accent)":"var(--info)"} stroke="var(--bg)" strokeWidth="1.2"/>
      <title>{node.label}: {node.count} sampled records</title>
    </g>)}
    <g fontSize="11" fill="var(--muted)"><circle cx="25" cy="285" r="4" fill="var(--accent)"/><text x="36" y="289">Reported source</text><circle cx="25" cy="304" r="4" fill="var(--info)"/><text x="36" y="308">Category</text><text x="580" y="304" textAnchor="end">LOGICAL / NOT GEOGRAPHIC</text></g>
  </OrbitViewport>;
}
