import type { Metadata } from "next";
import { redirect } from "next/navigation";

export const metadata: Metadata = {
  title: "Security operations",
  robots: { index: false, follow: false },
};

export default function SocPage() {
  redirect("/workspace");
}
