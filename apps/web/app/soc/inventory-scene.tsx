"use client";

import { useState } from "react";
import { initialOrbit, projectSphere, spherePoint, type Orbit } from "../../lib/orbit-scene";
import { OrbitViewport } from "./orbit-viewport";

type Asset = {id:string;name?:string;definition?:Record<string,unknown>};

export function InventoryScene({ items }: { items: Asset[] }) {
  const [orbit,setOrbit] = useState<Orbit>({...initialOrbit});
  const [selected,setSelected] = useState("");
  const assets=items.slice(0,50);
  const kinds=[...new Set(assets.map(a=>String(a.definition?.kind ?? "other")))].sort();
  const groupNodes=kinds.map((kind,i)=>({kind,...projectSphere(spherePoint(35,-140+i*280/Math.max(1,kinds.length-1)),orbit)}));
  const assetNodes=assets.map((asset,i)=>({asset,...projectSphere(spherePoint(i%2 ? -22 : -45,-170+i*340/Math.max(1,assets.length-1)),orbit)}));
  const active=assets.find(a=>a.id===selected);
  return <section className="nx-panel phase24-spatial">
    <span className="mono mission-kicker">REGISTERED ASSETS / CLASSIFICATION</span><h2>Inventory topology</h2>
    <p>Logical asset-to-type relationships for this page, not physical network connectivity.</p>
    <OrbitViewport orbit={orbit} onChange={setOrbit} label="Registered asset classification graph">
      {assetNodes.map(n=>{const group=groupNodes.find(g=>g.kind===String(n.asset.definition?.kind??"other"));return group&&<line key={n.asset.id} x1={n.x} y1={n.y} x2={group.x} y2={group.y} stroke="var(--accent)" opacity={n.asset.id===selected ? 1 : .22}/>})}
      {groupNodes.map(g=><g key={g.kind}><circle cx={g.x} cy={g.y} r="13" fill="var(--panel)" stroke="var(--accent)"/><text x={g.x} y={g.y-17} fontSize="10" textAnchor="middle" fill="var(--fg)">{g.kind}</text></g>)}
      {assetNodes.map(n=><circle key={n.asset.id} cx={n.x} cy={n.y} r={n.asset.id===selected?8:4} fill={n.asset.id===selected?"var(--accent)":"var(--info)"}/>)}
    </OrbitViewport>
    <label className="phase24-group-select">Inspect registered asset<select value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Select an asset</option>{assets.map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
    {active&&<p><strong>{active.name}</strong> · {String(active.definition?.kind??"other")} · {String(active.definition?.description??"")}</p>}
  </section>;
}
