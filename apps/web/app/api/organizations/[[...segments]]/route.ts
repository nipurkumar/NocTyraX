
import { NextRequest, NextResponse } from "next/server";

type Context = {
  params: Promise<{ segments?: string[] }>;
};

const uuid =
  "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}";

const routes: [RegExp, string[]][] = [
  [new RegExp(`^${uuid}/team-candidates$`), ["GET"]],
  [new RegExp(`^${uuid}/teams/${uuid}/details$`), ["PATCH"]],
  [new RegExp(`^${uuid}/profile$`), ["PATCH"]],
  [new RegExp(`^${uuid}/summary$`), ["GET"]],
  [new RegExp(`^${uuid}/roles$`), ["GET"]],
  [/^$/, ["GET", "POST"]],
  [/^invitations\/accept$/, ["POST"]],
  [new RegExp(`^${uuid}/access$`), ["GET"]],
  [new RegExp(`^${uuid}/members$`), ["GET"]],
  [new RegExp(`^${uuid}/members/${uuid}$`), ["DELETE"]],
  [new RegExp(`^${uuid}/members/${uuid}/status$`), ["PATCH"]],
  [new RegExp(`^${uuid}/members/${uuid}/roles$`), ["PATCH"]],
  [new RegExp(`^${uuid}/teams$`), ["GET", "POST"]],
  [new RegExp(`^${uuid}/teams/${uuid}$`), ["PATCH", "DELETE"]],
  [
    new RegExp(`^${uuid}/teams/${uuid}/members/${uuid}$`),
    ["PUT", "DELETE"],
  ],
  [new RegExp(`^${uuid}/invitations$`), ["GET", "POST"]],
  [new RegExp(`^${uuid}/invitations/${uuid}$`), ["DELETE"]],
  [new RegExp(`^${uuid}/branding$`), ["GET", "PUT", "DELETE"]],
];

function failure(title: string, status: number) {
  return NextResponse.json(
    { title },
    { status, headers: { "cache-control": "no-store" } }
  );
}

async function forward(request: NextRequest, context: Context) {
  const { segments = [] } = await context.params;
  const path = segments.join("/");
  const method = request.method;

  if (!routes.some(([pattern, methods]) =>
    pattern.test(path) && methods.includes(method)
  )) {
    return failure("Route unavailable", 404);
  }

  const webOrigin =
    process.env.NOCTYRAX_WEB_ORIGIN ?? "http://127.0.0.1:8731";

  const headers = new Headers({
    Accept: "application/json",
  });

  const cookieName = webOrigin.startsWith("https://")
    ? "__Host-noctyrax"
    : "noctyrax_local";

  const session = request.cookies.get(cookieName)?.value;

  if (!session || !/^[A-Za-z0-9_-]{43}$/.test(session)) {
    return failure("Sign in required", 401);
  }

  headers.set("cookie", `${cookieName}=${session}`);

  let body: string | undefined;

  if (method !== "GET") {
    if (
      request.headers.get("origin") !== webOrigin ||
      request.headers.get("x-noctyrax-request") !== "1"
    ) {
      return failure("Request rejected", 403);
    }

    const csrf = request.headers.get("x-csrf-token");

    if (!csrf || !/^[A-Za-z0-9_-]{43}$/.test(csrf)) {
      return failure("Request verification required", 403);
    }

    headers.set("origin", webOrigin);
    headers.set("x-noctyrax-request", "1");
    headers.set("x-csrf-token", csrf);
    headers.set("content-type", "application/json");

    const reader = request.body?.getReader();

    if (reader) {
      const decoder = new TextDecoder();
      let total = 0;
      body = "";

      try {
        while (true) {
          const { done, value } = await reader.read();

          if (done) break;

          total += value.byteLength;

          const bodyLimit =
            method === "PUT" &&
              new RegExp(`^${uuid}/branding$`).test(path)
              ? 360000
              : 4096;

          if (total > bodyLimit) {
            await reader.cancel();
            return failure("Request too large", 413);
          }

          body += decoder.decode(value, { stream: true });
        }

        body += decoder.decode();
      } finally {
        reader.releaseLock();
      }
    }
  }

  try {
    const origin = new URL(
      process.env.NOCTYRAX_API_ORIGIN ??
      "http://127.0.0.1:8730"
    );

    if (
      !["http:", "https:"].includes(origin.protocol) ||
      origin.username ||
      origin.password
    ) {
      throw new Error("Invalid backend configuration");
    }

    const url = new URL(
      "/api/v1/auth/organizations" + (path ? "/" + path : ""),
      origin
    );

    if (method === "GET") {
      if (path.endsWith("/team-candidates")) {
        const search = request.nextUrl.searchParams.get("search") ?? "";
        if (search.length > 100) return failure("Invalid search", 422);
        url.searchParams.set("search", search);
      }
      for (const key of ["limit", "offset"]) {
        const value = request.nextUrl.searchParams.get(key);

        if (value !== null) {
          if (!/^\d{1,6}$/.test(value)) {
            return failure("Invalid pagination", 422);
          }

          url.searchParams.set(key, value);
        }
      }
    }

    const upstream = await fetch(url, {
      method,
      headers,
      body,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(10000),
    });

    return new NextResponse(upstream.body, {
      status: upstream.status,
      headers: {
        "content-type":
          upstream.headers.get("content-type") ?? "application/json",
        "cache-control": "no-store",
      },
    });
  } catch {
    return failure("Organization service unavailable", 503);
  }
}

export const GET = forward;
export const POST = forward;
export const PATCH = forward;
export const PUT = forward;
export const DELETE = forward;
