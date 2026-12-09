import { readReadiness } from "../../lib/api";

export const metadata = { title: "Service status" };

export const dynamic = "force-dynamic";

export default async function ServiceStatus() {
  const result = await readReadiness();
  return (
    <section className="health-panel stack" aria-labelledby="status-title">
      <h1 id="status-title">Service status</h1>
      <p className="badge" data-tone={result.ready ? "success" : "medium"} role="status">
        {result.ready ? "Backend ready" : "Backend unavailable"}
      </p>
      <p className="muted">{result.ready
        ? "The API and its required dependencies are responding."
        : "The API or a required dependency did not pass its readiness check."}</p>
      <a className="button" href="/status">Refresh status</a>
      <a className="button" href="/sign-in">Sign in</a>
    </section>
  );
}
