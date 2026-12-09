import Link from "next/link";
import type { ReactNode } from "react";

export function PublicFooter() {
  return <footer className="public-footer"><div className="wrap footer-inner"><div><Link className="brand" href="/"><span className="mark" aria-hidden="true"/>NocTyraX</Link><p className="muted">Detect the unseen. Investigate the unknown.</p></div><nav aria-label="Footer navigation"><Link href="/docs">Documentation</Link><Link href="/status">Service status</Link><Link href="/about">About</Link></nav><span className="mono muted">DEVELOPMENT PREVIEW</span></div></footer>;
}
export function PublicPage({ label, title, description, children }: { label: string; title: string; description: string; children: ReactNode }) {
  return <div className="public-page"><div className="wrap public-content"><header className="editorial-head"><p className="eyebrow">NOC TYRAX / {label}</p><h1>{title}</h1><p>{description}</p></header>{children}</div><PublicFooter/></div>;
}
export function DemoLink() { return <Link className="button primary" href="/demo">Open synthetic workspace <span aria-hidden="true">↗</span></Link>; }
