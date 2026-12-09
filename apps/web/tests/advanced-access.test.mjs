import test from "node:test";
import assert from "node:assert/strict";
import { allowed, has } from "../lib/advanced-access.ts";

const access = (permissions, privileged = false, factor_level = "mfa", mfa_enrolled = true) =>
  ({ permissions, privileged, factor_level, mfa_enrolled });

test("L2 correlation does not imply hunting or rule authoring", () => {
  const a = access(["correlation.read", "events.read"]);
  assert.equal(allowed(a, "correlation"), true);
  assert.equal(allowed(a, "hunt"), false);
  assert.equal(allowed(a, "sigma"), false);
});
test("hunter can hunt and test rules but not approve responses", () => {
  const a = access(["events.read", "hunting.execute", "detection.read", "detection.test"]);
  assert.equal(allowed(a, "hunt"), true);
  assert.equal(allowed(a, "sigma"), true);
  assert.equal(allowed(a, "playbook-runs"), false);
});
test("independent approver can see runs without automation.read", () => {
  const a = access(["incidents.read", "automation.approve"], true);
  assert.equal(allowed(a, "playbooks"), true);
  assert.equal(allowed(a, "playbook-runs"), true);
  assert.equal(has(a, "automation.execute"), false);
});
test("privileged account fails closed without MFA", () => {
  const a = access(["assets.read", "integrations.manage"], true, "password", true);
  assert.equal(allowed(a, "assets"), false);
  assert.equal(allowed(a, "integrations"), false);
  assert.equal(allowed(a, "training"), false);
});
test("training is available only after tenant access is established", () => {
  assert.equal(allowed(null, "training"), false);
  assert.equal(allowed(access([]), "training"), true);
});
