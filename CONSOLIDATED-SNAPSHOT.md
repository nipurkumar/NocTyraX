# NocTyraX consolidated source snapshot

Contains the uploaded Phase 0-4 repository, Phase 5A update, public pages update and investigation update in chronological order. All 54 update manifest entries were checked against their predecessor and payload hashes. Original source files and lockfiles are preserved unless changed by an existing update. Five static design previews are in `docs/previews/`.

## Existing installation (recommended)

Extract this archive into a temporary directory outside your existing repository. Stop the running frontend. From the extracted `NocTyraX` directory run:

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\scripts\merge-consolidated.ps1 -RepoRoot 'F:\Portfolio\NocTyraX'
```

The script merges only known update files and previews, accepting any previously delivered version. It checks all hashes before writing and refuses unexpected local changes. Review the script before executing it. It does not copy the merge tooling into the existing repository, change credentials, delete files, change Git history or touch volumes. If conflicts are reported, reconcile rather than force overwrite. The original ZIPs and temporary folders can be archived after verification.

## Fresh source copy

The single top-level `NocTyraX` folder is the full source snapshot, not a running installation. Git metadata, secrets, local databases, installed dependencies and build output are not included. Follow the existing README and environment setup instructions for a new installation; do not replace an existing live repository with this snapshot.

## Validation and limits

Phase 5A automated owner validation passed. Initial authenticator enrollment and passkeys remain unresolved. Public and investigation pages use synthetic fixtures; full owner-side Next.js build and browser verification remain outstanding unless subsequently completed locally. This packaging operation verifies source integrity, not runtime functionality. No new feature or dependency changes were made.
