import { notFound } from "next/navigation";
import { AccountForm } from "../account-form";
import { flows, type Flow } from "../flows";

export default async function IdentityPage({ params }: { params: Promise<{ flow: string }> }) {
  const { flow } = await params;
  if (!Object.hasOwn(flows, flow)) notFound();
  return <AccountForm key={flow} flow={flow as Flow} />;
}
