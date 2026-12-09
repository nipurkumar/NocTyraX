"use client";

import { useId, useRef, type ReactNode, type PointerEvent } from "react";
import { boundedOrbit, dragOrbit, initialOrbit, type Orbit } from "../../lib/orbit-scene";

export function OrbitViewport({ orbit, onChange, label, children }: {
  orbit: Orbit; onChange: (value: Orbit) => void; label: string; children: ReactNode;
}) {
  const drag = useRef<{ id: number; x: number; y: number; start: Orbit } | null>(null);
  const id = useId();
  function begin(event: PointerEvent<SVGSVGElement>) {
    if (event.button !== 0 || !event.isPrimary) return;
    drag.current = { id: event.pointerId, x: event.clientX, y: event.clientY, start: orbit };
    event.currentTarget.setPointerCapture(event.pointerId);
  }
  function move(event: PointerEvent<SVGSVGElement>) {
    const start = drag.current;
    if (start?.id !== event.pointerId) return;
    onChange(dragOrbit(start.start, event.clientX-start.x, event.clientY-start.y));
  }
  function end(event: PointerEvent<SVGSVGElement>) {
    if (drag.current?.id === event.pointerId) drag.current = null;
  }
  return <div className="r7-viewport">
    <div className="r7-scene">
      <div className="r7-scene-label mono" aria-hidden="true">NX / SPATIAL VIEW</div>
      <svg viewBox="0 0 600 320" role="img" aria-label={label} onPointerDown={begin} onPointerMove={move}
        onPointerUp={end} onPointerCancel={end} onLostPointerCapture={end}>
        <defs>
          <radialGradient id={`${id}-ambient`}><stop stopColor="var(--accent)" stopOpacity=".13"/><stop offset="1" stopColor="var(--bg)" stopOpacity="0"/></radialGradient>
          <pattern id={`${id}-grid`} width="30" height="30" patternUnits="userSpaceOnUse"><path d="M30 0H0V30" fill="none" stroke="var(--line)" strokeWidth=".7"/></pattern>
        </defs>
        <rect width="600" height="320" fill="var(--bg)"/>
        <rect width="600" height="320" fill={`url(#${id}-grid)`}/>
        <ellipse cx="300" cy="160" rx="260" ry="155" fill={`url(#${id}-ambient)`}/>
        {children}
      </svg>
      <span className="r7-scene-hint">Drag to orbit · controls below</span>
    </div>
    <div className="r7-orbit-controls">
      <label>Yaw <input type="range" min="-180" max="180" value={orbit.yaw} onChange={e=>onChange(boundedOrbit({...orbit,yaw:Number(e.target.value)}))}/></label>
      <label>Pitch <input type="range" min="-65" max="65" value={orbit.pitch} onChange={e=>onChange(boundedOrbit({...orbit,pitch:Number(e.target.value)}))}/></label>
      <label>Zoom <input type="range" min=".8" max="1.3" step=".05" value={orbit.zoom} onChange={e=>onChange(boundedOrbit({...orbit,zoom:Number(e.target.value)}))}/></label>
      <button className="button" type="button" onClick={()=>onChange({...initialOrbit})}>Reset view</button>
    </div>
  </div>;
}
