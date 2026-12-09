import { DemoLink, PublicPage } from "../../components/public-ui";

export const metadata = { title: "Capabilities" };

const capabilities = [
  ["01", "Identity & account security", "Local implementation", "Registration, verification, recovery and revocable sessions. Authenticator enrollment is under browser validation; passkeys are pending."],
  ["02", "Mission Control & alert triage", "Synthetic preview", "Filter and prioritize alerts, inspect related observations, record local review decisions and explore a timeline."],
  ["03", "Incidents & evidence", "Synthetic preview / planned", "Explore the demo incident board. Inspect fixture artifacts and verify SHA-256. Persistent case management, durable chain of custody and evidence storage are planned."],
  ["04", "Threat intelligence & detection", "Synthetic preview / planned", "Explore local indicator records, example ATT&CK hypotheses and structured hunts. Test a restricted Sigma-style rule locally. External enrichment, live log exploration and full Sigma engineering remain planned."],
  ["05", "Response orchestration", "Synthetic preview / planned", "Build a conditional playbook, simulate approval and preview local adapter records. Real execution and integration health remain planned."],
  ["06", "Training & reporting", "Synthetic preview / planned", "Generate a report from demo review decisions. Practice three guided training scenarios and adjust workspace preferences. Durable training progress and administrative controls remain planned."],
];
export default function Features() { return <PublicPage label="CAPABILITIES" title="Built for the investigation." description="A modular security operations roadmap. Current functionality and planned modules are deliberately distinguished."><div className="capability-list">{capabilities.map(([n,title,status,copy])=><article key={n}><span className="mono muted">{n}</span><div><h2>{title}</h2><p>{copy}</p></div><span className="capability-status mono">{status}</span></article>)}</div><div className="public-cta"><DemoLink/></div></PublicPage>; }
