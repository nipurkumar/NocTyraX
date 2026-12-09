import { NextRequest, NextResponse } from "next/server";

type Context = { params: Promise<{ tenant: string; action: string }> };
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const token = /^[A-Za-z0-9_-]{43}$/;
const fail = (title: string, status: number) => NextResponse.json({ title }, { status, headers: { "cache-control": "no-store" } });

async function forward(request: NextRequest, context: Context) {
  const { tenant, action } = await context.params;
  const method = request.method;
  const reads = ["studio-report-kinds", "studio-reports", "case-notes", "case-tasks", "case-inbox", "evidence-files", "studio-admin", "correlation", "hunt-saved", "sigma-rules", "playbooks", "playbook-runs", "assets", "integrations", "training-catalog", "training-attempts", "attack-catalog", "summary", "operations-summary", "events", "detection", "alerts", "incidents", "graph", "evidence", "responses", "reports", "audit", "indicators", "indicator-observations", "attack-assessments"];
  const writes = ["studio-report-generate", "studio-report-open", "case-note-add", "case-task-add", "case-task-change", "evidence-file-add", "evidence-file-export", "hunt-query", "hunt-save", "hunt-run", "sigma-save", "sigma-test", "playbook-save", "playbook-request", "playbook-decide", "playbook-execute", "asset-register", "integration-register", "training-submit", "indicator-create", "indicator-retire", "indicator-link", "attack-assess", "events", "backfill", "triage", "assign", "incident-create", "incident-close", "evidence-capture", "response-request", "response-decide", "report-generate"];
  if (!uuid.test(tenant) || !(method === "GET" ? reads.includes(action) : method === "POST" && writes.includes(action))) return fail("Route unavailable", 404);
  const webOrigin = process.env.NOCTYRAX_WEB_ORIGIN ?? "http://127.0.0.1:8731";
  const name = webOrigin.startsWith("https://") ? "__Host-noctyrax" : "noctyrax_local";
  const session = request.cookies.get(name)?.value;
  if (!session || !token.test(session)) return fail("Sign in required", 401);
  const headers = new Headers({ Accept: "application/json", cookie: `${name}=${session}` });
  let body: string | undefined;
  if (method === "POST") {
    if (request.headers.get("origin") !== webOrigin || request.headers.get("x-noctyrax-request") !== "1") return fail("Request rejected", 403);
    const csrf = request.headers.get("x-csrf-token");
    if (!csrf || !token.test(csrf)) return fail("Request verification required", 403);
    if (request.headers.get("content-type")?.split(";")[0] !== "application/json") return fail("JSON required", 415);
    headers.set("origin", webOrigin); headers.set("x-noctyrax-request", "1"); headers.set("x-csrf-token", csrf); headers.set("content-type", "application/json");
    const reader = request.body?.getReader();
    let total = 0; body = "";
    if (reader) {
      const decoder = new TextDecoder();
      try {
        while (true) {
          const { done, value } = await reader.read(); if (done) break;
          total += value.byteLength;
          if (total > (action === "evidence-file-add" ? 360000 : action === "case-note-add" ? 10000 : 4096)) { await reader.cancel(); return fail("Request too large", 413); }
          body += decoder.decode(value, { stream: true });
        }
        body += decoder.decode();
      } catch { return fail("Invalid request", 400); } finally { reader.releaseLock(); }
    }
  }
  try {
    const origin = new URL(process.env.NOCTYRAX_API_ORIGIN ?? "http://127.0.0.1:8730");
    if (!["http:", "https:"].includes(origin.protocol) || origin.username || origin.password) return fail("Service unavailable", 503);
    const url = new URL(`/api/v1/auth/soc/${tenant}/${action}`, origin);
    if (method === "GET" && ["studio-reports", "case-notes", "case-tasks", "case-inbox", "evidence-files", "hunt-saved", "sigma-rules", "playbooks", "playbook-runs", "assets", "integrations", "training-attempts", "events", "alerts", "incidents", "evidence", "responses", "reports", "audit", "indicators", "indicator-observations", "attack-assessments"].includes(action)) for (const key of ["limit", "offset"]) {
      const value = request.nextUrl.searchParams.get(key);
      if (value !== null) { if (!/^\d{1,5}$/.test(value)) return fail("Invalid pagination", 422); url.searchParams.set(key, value); }
    }
    if (method === "GET" && ["graph", "case-notes", "case-tasks", "evidence-files"].includes(action)) {
      const id = request.nextUrl.searchParams.get("id");
      if (!id || !uuid.test(id)) return fail("Invalid incident", 422);
      url.searchParams.set("id", id);
    }
    const upstream = await fetch(url, { method, headers, body, cache: "no-store", redirect: "error", signal: AbortSignal.timeout(10000) });
    return new NextResponse(upstream.body, { status: upstream.status, headers: { "content-type": upstream.headers.get("content-type") ?? "application/json", "cache-control": "no-store" } });
  } catch { return fail("Operational service unavailable", 503); }
}
export const GET = forward;
export const POST = forward;
