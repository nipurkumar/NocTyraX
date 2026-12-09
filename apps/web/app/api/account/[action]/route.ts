
import { NextRequest, NextResponse } from "next/server";

const postActions = new Set([
  "profile", "register", "login", "verify-email", "resend-verification",
  "forgot-password", "reset-password", "change-password",
  "accept-invitation", "csrf", "logout",
  "mfa-start", "mfa-confirm", "mfa-recovery", "mfa-disable",
  "revoke-session",
  "passkey-register-start",
  "passkey-register-finish",
  "passkey-login-start",
  "passkey-login-finish",
  "passkey-remove",
]);

const getActions = new Set([
  "me", "security", "passkeys",
]);

async function forward(request: NextRequest, action: string) {
  const webOrigin =
    process.env.NOCTYRAX_WEB_ORIGIN ?? "http://localhost:8731";

  const headers = new Headers({
    Accept: "application/json",
  });

  let body: string | undefined;

  if (request.method === "POST") {
    if (
      request.headers.get("origin") !== webOrigin ||
      request.headers.get("x-noctyrax-request") !== "1"
    ) {
      return NextResponse.json(
        { title: "Request rejected" },
        { status: 403 }
      );
    }

    const limit =
      action === "passkey-register-finish" ||
      action === "passkey-login-finish"
        ? 32768
        : 4096;

    const reader = request.body?.getReader();
    let total = 0;
    const decoder = new TextDecoder();

    body = "";

    if (reader) {
      try {
        while (true) {
          const { done, value } = await reader.read();

          if (done) break;

          total += value.byteLength;

          if (total > limit) {
            await reader.cancel();

            return NextResponse.json(
              { title: "Request too large" },
              { status: 413 }
            );
          }

          body += decoder.decode(value, { stream: true });
        }

        body += decoder.decode();
      } finally {
        reader.releaseLock();
      }
    }

    headers.set("origin", webOrigin);
    headers.set("x-noctyrax-request", "1");
    headers.set("content-type", "application/json");

    const csrf = request.headers.get("x-csrf-token");

    if (csrf) headers.set("x-csrf-token", csrf);
  }

  const name = webOrigin.startsWith("https://")
    ? "__Host-noctyrax"
    : "noctyrax_local";

  const value = request.cookies.get(name)?.value;

  if (value && /^[A-Za-z0-9_-]{43}$/.test(value)) {
    headers.set("cookie", name + "=" + value);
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

    const upstream = await fetch(
      new URL("/api/v1/auth/" + action, origin),
      {
        method: request.method,
        headers,
        body,
        cache: "no-store",
        redirect: "error",
        signal: AbortSignal.timeout(10000),
      }
    );

    const response = new NextResponse(upstream.body, {
      status: upstream.status,
      headers: {
        "content-type":
          upstream.headers.get("content-type") ??
          "application/json",
        "cache-control": "no-store",
      },
    });

    const cookie = upstream.headers.get("set-cookie");

    if (cookie) response.headers.set("set-cookie", cookie);

    return response;
  } catch {
    return NextResponse.json(
      { title: "Account service unavailable" },
      { status: 503 }
    );
  }
}

type Context = {
  params: Promise<{ action: string }>;
};

export async function POST(
  request: NextRequest,
  context: Context
) {
  const { action } = await context.params;

  if (!postActions.has(action)) {
    return new NextResponse(null, { status: 404 });
  }

  return forward(request, action);
}

export async function GET(
  request: NextRequest,
  context: Context
) {
  const { action } = await context.params;

  if (!getActions.has(action)) {
    return new NextResponse(null, { status: 404 });
  }

  return forward(request, action);
}
