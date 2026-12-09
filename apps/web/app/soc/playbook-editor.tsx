"use client";

import { useState } from "react";

const severity = ["info","low","medium","high","critical"];
const actions = { review_endpoint: "Endpoint review", review_network: "Network review", review_account: "Account review" } as const;
type Action = keyof typeof actions;

export function PlaybookEditor() {
  const [minimum,setMinimum] = useState("high");
  const [action,setAction] = useState<Action>("review_network");
  return <div className="phase24-editor">
    <div className="phase24-flow" aria-label="Playbook execution path">
      <div className="phase24-node"><span>01 / TRIGGER</span><strong>Open incident</strong></div>
      <div className="phase24-connector" aria-hidden="true">→</div>
      <div className="phase24-node"><span>02 / CONDITION</span><strong>Severity ≥ {minimum}</strong><small>Below threshold: stop</small></div>
      <div className="phase24-connector" aria-hidden="true">→</div>
      <div className="phase24-node phase24-gate"><span>03 / REQUIRED GATE</span><strong>Independent approval</strong><small>Rejected: stop</small></div>
      <div className="phase24-connector" aria-hidden="true">→</div>
      <div className="phase24-node"><span>04 / INTERNAL ACTION</span><strong>{actions[action]}</strong><small>Record once · audited</small></div>
    </div>
    <div className="phase24-editor-fields">
      <label>Minimum severity<select name="minimum_severity" value={minimum} onChange={e=>setMinimum(e.target.value)}>{severity.map(s=><option key={s}>{s}</option>)}</select></label>
      <label>Internal recommendation<select name="action" value={action} onChange={e=>setAction(e.target.value as Action)}>{Object.entries(actions).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
    </div>
    <p className="muted">The approval gate cannot be removed. This editor configures the supported conditional workflow; no shell commands or external actions.</p>
  </div>;
}
