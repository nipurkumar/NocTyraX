import assert from "node:assert/strict";
import { test } from "node:test";
import { readReadiness } from "../lib/api.ts";

test("accepts only the readiness contract and keeps the request server scoped", async (t) => {
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(url.pathname, "/api/v1/health/ready");
    assert.equal(options.cache, "no-store");
    assert.equal(options.redirect, "error");
    assert.ok(options.signal instanceof AbortSignal);
    return Response.json({ status: "ok" });
  });
  assert.deepEqual(await readReadiness(), { ready: true });
});

test("reports unavailable for failure, malformed data, or network rejection", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => new Response("", { status: 503 }));
  assert.deepEqual(await readReadiness(), { ready: false });
  fetch.mock.mockImplementation(async () => Response.json({ status: "unexpected" }));
  assert.deepEqual(await readReadiness(), { ready: false });
  fetch.mock.mockImplementation(async () => { throw new Error("private transport detail"); });
  assert.deepEqual(await readReadiness(), { ready: false });
});

test("rejects a malformed server origin before fetching", async (t) => {
  const previous = process.env.NOCTYRAX_API_ORIGIN;
  process.env.NOCTYRAX_API_ORIGIN = "http://synthetic:password@localhost/";
  t.after(() => {
    if (previous === undefined) delete process.env.NOCTYRAX_API_ORIGIN;
    else process.env.NOCTYRAX_API_ORIGIN = previous;
  });
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json({ status: "ok" }));
  assert.deepEqual(await readReadiness(), { ready: false });
  assert.equal(fetch.mock.callCount(), 0);
});
