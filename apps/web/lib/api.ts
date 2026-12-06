import type { Health, Readiness } from "../../../packages/contracts/health";

function apiOrigin(): URL {
  const origin = new URL(process.env.NOCTYRAX_API_ORIGIN ?? "http://127.0.0.1:8730");
  if (
    !["http:", "https:"].includes(origin.protocol) ||
    origin.username || origin.password || origin.pathname !== "/" || origin.search || origin.hash
  ) {
    throw new Error("Invalid API origin");
  }
  return origin;
}

function isHealthy(value: unknown): value is Health {
  return typeof value === "object" && value !== null && "status" in value && value.status === "ok";
}

export async function readReadiness(): Promise<Readiness> {
  try {
    const response = await fetch(new URL("/api/v1/health/ready", apiOrigin()), {
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(5000),
      headers: { Accept: "application/json" },
    });
    if (!response.ok) return { ready: false };
    const value: unknown = await response.json();
    return { ready: isHealthy(value) };
  } catch {
    return { ready: false };
  }
}
