# Frontend architecture

Next.js App Router uses public, account/auth, tenant and platform layout boundaries. Tenant pages below are relative to /o/[org]. Account and platform paths are global with self/platform gates. The public graphics bundle loads only on public surfaces with a static and reduced-motion alternative. Route layouts validate server session and capability before rendering. The API independently enforces resource policy.

| Page | Path | Layout |
| --- | --- | --- |
| Landing Page | / | Public |
| Features | /features | Public |
| Architecture | /architecture | Public |
| Documentation | /docs | Public |
| About | /about | Public |
| Sign In | /sign-in | Auth |
| Registration | /register | Auth |
| Email Verification | /verify-email | Auth |
| Forgot Password | /forgot-password | Auth |
| Reset Password | /reset-password | Auth |
| MFA Verification | /mfa | Auth |
| Accept Invitation | /accept-invite | Auth |
| Mission Control | /mission-control | Tenant |
| Alert Queue | /alerts | Tenant |
| Alert Details | /alerts/[id] | Tenant |
| Alert Correlation | /correlation | Tenant |
| Incident Board | /incidents | Tenant |
| Incident Details | /incidents/[id] | Tenant |
| Investigation Graph | /incidents/[id]/graph | Tenant |
| Investigation Timeline | /incidents/[id]/timeline | Tenant |
| Evidence Workspace | /evidence | Tenant |
| Live Event Stream | /events/live | Tenant |
| Threat Intelligence | /intelligence | Tenant |
| IOC Investigation | /indicators/[id] | Tenant |
| IOC Watchlists | /watchlists | Tenant |
| MITRE ATT&CK Matrix | /attack | Tenant |
| Threat Hunting | /hunting | Tenant |
| Log Explorer | /events | Tenant |
| Detection Rules | /detections | Tenant |
| Rule Editor | /detections/[id]/edit | Tenant |
| Rule Testing | /detections/[id]/test | Tenant |
| SOAR Playbooks | /playbooks | Tenant |
| Playbook Builder | /playbooks/[id]/edit | Tenant |
| Execution History | /executions | Tenant |
| Asset Inventory | /assets | Tenant |
| Integrations | /integrations | Tenant |
| SOC Training Lab | /training | Tenant |
| Scenario Workspace | /training/[id] | Tenant |
| Analyst Performance | /training/performance | Tenant |
| Reports Centre | /reports | Tenant |
| Executive Dashboard | /reports/executive | Tenant |
| User Management | /admin/users | Tenant |
| Roles and Permissions | /admin/roles | Tenant |
| Organization Management | /admin/organization | Tenant |
| Audit Logs | /admin/audit | Tenant |
| System Health | /admin/health | Tenant |
| Platform Settings | /platform/settings | Platform |
| Account and Security | /account/security | Account |


Mission Control uses a resizable queue, central incident/alert view, event stream and contextual inspector. Persist schema-versioned layout by user and tenant with safe defaults and reset. Compact view switches panels to labeled tabs or drawers with focus return, keeps the active investigation visible and retains deep links. Graph uses searchable canvas with a keyboard-accessible relationship list. Timeline uses chronological virtualized rows with provenance. Hunting uses query editor plus bounded results. Admin uses forms/tables with plain labels. Command palette indexes permitted actions only and confirms sensitive actions in context.

Use TanStack Query or equivalent with keys that include environment, tenant and session scope. Clear private cache and disconnect streams on logout or tenant switch. Keep filters in the URL, workspace preferences separately and transient UI state local. Invalidate projections on SSE events and resync on reconnect gaps. Favor keyboard, focus restoration, screen-reader announcements with rate limits, responsive information hierarchy and visible status. Each route has loading, empty, denied, error and stale states. Use task-specific layouts and separate graphics/motion budgets. No essential information depends on motion, color or drag. Verify via keyboard and browser assertions rather than network-idle waits on streams.
