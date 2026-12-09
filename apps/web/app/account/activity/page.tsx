import type { Metadata } from "next";
import { SecurityActivity } from "../../(identity)/security-panel";
import "../../(identity)/identity.css";

export const metadata: Metadata = {
  title: "Security activity",
  robots: { index: false, follow: false },
};

export default function SecurityActivityPage() {
  return <SecurityActivity />;
}
