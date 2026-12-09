import type { Access } from "./organizations";
import type { AdvancedView } from "./soc";

export function has(a: Access | null, ...p: string[]) {
  return !!a && (!a.privileged || (a.mfa_enrolled && a.factor_level === "mfa")) && p.every(x => a.permissions.includes(x));
}
export function allowed(a: Access | null, view: AdvancedView) {
  if (!a || !has(a)) return false;
  switch (view) {
    case "correlation": return has(a, "correlation.read", "events.read");
    case "hunt": return has(a, "hunting.execute", "events.read");
    case "sigma": return has(a, "detection.read");
    case "playbooks": return has(a, "automation.read") || has(a, "automation.approve");
    case "playbook-runs": return has(a, "incidents.read") && (has(a, "automation.read") || has(a, "automation.approve"));
    case "assets": return has(a, "assets.read");
    case "integrations": return has(a, "integrations.manage");
    case "training": return true;
  }
}
