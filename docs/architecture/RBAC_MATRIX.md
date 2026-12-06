# Authorization and ten default role categories

| Role | Scope | Default grants | Restrictions |
| --- | --- | --- | --- |
| Super Administrator | Platform | platform.manage platform.health platform.audit | No implicit org membership |
| Organization Administrator | Organization | organization.manage users.manage roles.manage teams.manage integrations.manage assets.read | Cannot grant privileges outside delegable set |
| SOC Manager | Organization | alerts.read alerts.triage alerts.assign alerts.escalate incidents.read incidents.create incidents.assign reports.read reports.generate automation.approve | Case content still policy scoped |
| SOC L1 Analyst | Team or assigned | alerts.read alerts.triage alerts.escalate incidents.read | No evidence access or closure |
| SOC L2 Analyst | Assigned case or team | alerts.read alerts.triage alerts.escalate incidents.read incidents.create incidents.investigate evidence.read evidence.upload events.read correlation.read | Case ACL and classification required |
| SOC L3 Analyst | Assigned case or team | alerts.read alerts.triage alerts.assign alerts.escalate incidents.read incidents.investigate evidence.read evidence.upload events.read correlation.read intelligence.read detection.read detection.create detection.test automation.read automation.create automation.execute | No self approval |
| Threat Hunter | Authorized dataset | events.read hunting.execute intelligence.read intelligence.manage attack.read detection.read detection.create detection.test correlation.read | No SOAR or evidence access |
| Incident Commander | Assigned case | alerts.read alerts.escalate incidents.read incidents.create incidents.assign incidents.investigate incidents.close evidence.read evidence.upload evidence.export reports.read reports.generate automation.read automation.approve | Evidence export requires independent approval |
| Security Auditor | Organization approved scope | audit.read reports.read detection.read detection.publish | Independent tested-version approval under delegated policy |
| Demo Visitor / Trainee | Synthetic session or assigned attempt | demo.read or training.read training.run training.score.read | No live grants |


Enforce default deny for all unlisted permissions. Explicit composable grants may add assets.manage, ai.request, evidence.exchange and connector capabilities after authorized delegation. Ordinary authenticated members get self-account access and assigned notifications. Deployment-specific synthetic roles use explicit read grants on published synthetic routes. An Org Admin may delegate only approved grants within their authority, never grant platform privileges or independently approve their own elevation. Roles do not inherit implicitly. Multiple memberships union eligible role grants only within the selected tenant, then intersect with capability, team, resource ACL, classification, session MFA and environment policy. Explicit policy deny wins.

Resolve tenant from URL or connector identity, cross-check active membership and resource tenant, and recheck at asynchronous execution, stream delivery, export and download. Return 404 for hidden objects and 403 for visible actions denied. Validate assignees against active allowed team membership. Revoke sessions or refresh policy context on deactivation and audit permission changes, denials and evidence access. Elevated break-glass is named, expiring, independently approved and audited. Never combine requester and approver for the same restricted action. No broad platform or org administrator evidence grant.
