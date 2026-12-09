# Production candidate — owner-controlled staging only

The default local Compose stack remains unchanged. `compose.production.yaml` is an optional overlay; it is not started by the installer. It uses a separate project and database volume, a built Next.js service, and an HTTPS nginx gateway. Only TCP 443 is published. Do not use the local `.env`, existing local database volume, or a public synthetic demo as a live tenant.

## Prerequisites

- Separate adequately sized host; Docker Compose supporting `!reset`; trusted DNS hostname and valid certificate/key for it. Place `fullchain.pem` and `privkey.pem` in a private directory outside the repository. Provision and renew certificates externally. No automatic ACME setup is included.
- A private production environment file outside source control. Supply unique high-entropy `NOCTYRAX_POSTGRES_PASSWORD`, `NOCTYRAX_OWNER_PASSWORD`, `NOCTYRAX_RUNTIME_PASSWORD`, `NOCTYRAX_REDIS_PASSWORD` (URL-safe for existing DSN interpolation), separate valid Fernet `NOCTYRAX_AUTH_MAIL_KEY` and `NOCTYRAX_AUTH_MFA_KEY`, exact `NOCTYRAX_AUTH_ORIGIN=https://<your-host>`, `NOCTYRAX_PUBLIC_HOST=<your-host>`, `NOCTYRAX_TLS_DIRECTORY=<private directory>`, and authenticated SMTP host/port/user/sender/password. Do not copy local credentials into a new production deployment. If restoring an existing database, retain its original encryption keys and follow an approved recovery plan.
- Review all image tags, pin verified image digests, verify dependency provenance, validate certificate trust, review firewall and access controls, secure backups and data retention. No credentials or certificate files are supplied in this package.

## Preflight (does not start services)

From PowerShell 7.4+, using the actual private production environment path:

```powershell
pwsh -NoProfile -File .\infrastructure\production\preflight.ps1 -ProjectRoot (Get-Location).Path -ProductionEnv 'F:\Private\noctyrax-production.env'
```

The script checks resolved Compose settings without printing secrets. Review the candidate configuration independently. A preflight pass is not deployment acceptance. On an approved staging host only, the operator can use `docker compose -p noctyrax-production --env-file <private-env-path> -f compose.yaml -f compose.production.yaml --profile mail config --quiet`, then `build` and `up -d --wait` with the same flags after approval. Do not run these commands against local development volumes.

## Mandatory live gates

Verify trusted HTTPS, wrong-host rejection, no direct API/database ports, secure cookie flags, CSRF/origin rejection, session revocation, real email links, tenant isolation, independent approval, evidence integrity, external client attribution and proxy rate limiting. The current API sees BFF peer identity; forwarded client IP is not trusted as an authentication identity. Per-client attribution and gateway-level abuse limits need separate validation. CSP, vulnerability review, browser accessibility and load testing remain open. No claim of production-grade security until all gates pass.

## Recovery

The installer performs a real disposable PostgreSQL dump/restore comparison and takes a private local pre-migration dump. Keep encrypted off-host copies of database dumps, original encryption keys, environment configuration and deployment manifest, with access control and rotation policy. Do not put secrets or evidence into Git or public demos. A dump archive listing is not a complete production restore test. Restore into an isolated database on a staging host, verify schema revision, roles, RLS, record fingerprints, evidence bytes/hashes, encrypted mail/MFA data and application login before switching traffic. Never restore over a live database automatically. Define RPO/RTO and rehearse the full recovery procedure with the owner.
