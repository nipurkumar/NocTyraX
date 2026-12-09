
import type { Metadata } from "next";
import { OrganizationWorkspace } from "./workspace";
import "../soc/soc.css";
import "../soc/studio-final.css";
import "./workspace.css";

export const metadata: Metadata = {
  title: "Security operations",
  robots: { index: false, follow: false },
};

export default function WorkspacePage() {
  return <OrganizationWorkspace />;
}
