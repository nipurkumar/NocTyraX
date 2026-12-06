# Skill inventory — final Phase 0 revalidation

Date: 6 December 2026. **Passed for local installation inventory; partially validated for runtime execution.**

All 26 project manifests reside at `F:\Portfolio\NocTyraX\.agents\skills\<identifier>\SKILL.md`. Each frontmatter name matches its directory and one entry in skills-lock.json (schema version 2). The exact per-skill paths, source commits, installer hashes and independent local SHA-256 values are in [SKILL_INVENTORY.json](docs/phases/SKILL_INVENTORY.json).

## Collections and source provenance

| Collection | Exact local identifiers | Declared version | Lockfile source / revision |
| --- | --- | --- | --- |
| UI UX Pro Max | ui-ux-pro-max | No manifest version declared | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill), d13dcbe5d2ebc8c31b9bc140614fe3ca55e2634f |
| Design Taste Frontend | design-taste-frontend | Description says tasteskill 2.5.1 | [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill), 952435f63acece7d2fcb4b4d3c1786c1c43603e0 |
| Impeccable | impeccable | Manifest 4.13.1; separate scripts/VERSION pins engine 0.1.35 | [pbakaus/impeccable](https://github.com/pbakaus/impeccable), 5d750af464081093a72d98cdb466f37032ccc56e |
| Emil Kowalski | 21 identifiers listed below | No manifest versions declared | [emilkowalski/skills](https://github.com/emilkowalski/skills), f2a50de0df80919bea4a498af1c7d2b38bce5ebf |
| Frontend Design and Webapp Testing | frontend-design, webapp-testing | No manifest versions declared | [anthropics/skills](https://github.com/anthropics/skills), c82f95bc9d46711013adb11f692bcd915f559ce0 |

Source/revision attribution is verified against the **local installer lock**, consistent with the owner's five source repositories. This is not an independently authenticated upstream checkout or signed supply-chain attestation. Installer computedHash values are not raw manifest SHA-256 values; the installer algorithm was not verified, so differing values are not classified as tampering.

## Emil identifiers

animate, animate-expo, animation-performance, animation-vocabulary, apple-design, ask-emil, ask-sonner, break-ui, choreograph, emil-design-eng, find-animation-opportunities, fix-layout-shift, gestures, improve-animations, learn-taste, mobile-native, pick-ui-library, prototype, remove-animations, review-animations, write-swift.

Native Apple/Swift/Expo-specific instructions are installed but generally not applicable to the planned web platform. Do not activate every skill together.

## Availability and compatibility

| Capability | Result |
| --- | --- |
| Read local instructions | Passed for all 26 manifests |
| Native `$identifier` activation | Not confirmed: none appears in the active executor skill catalog returned by skills.list; installed files alone do not prove dispatcher registration |
| Manual instruction use | Available by absolute-path read when relevant; review the full skill and required references before applying |
| UI UX Pro Max helper | Python 3.12.10 executes scripts/search.py --help successfully; full data-search/persistence workflow not tested |
| Taste helper | Node 22+ requirement met by 22.23.5; browser checker, hooks and assets not executed |
| Impeccable engine | Launcher source inspected; no .exe in installed skill folder; user cache/PATH engine not verified; launcher not run because it may download/execute code |
| Webapp Testing helper | scripts/with_server.py --help passed after source inspection; Python Playwright absent in this active interpreter; WSL browser dependencies unknown |
| Browser/graphics workflows | Not applicable to Phase 0; not tested and not claimed ready |

No collection is missing locally. Missing/unverified execution capabilities are recorded rather than triggering reinstallations. Refresh/reopen the appropriate Codex session when native discovery is needed, then verify the exposed catalog; do not assume refresh guarantees it. The active environment can use reviewed instruction text without pretending it has native skill dispatch.

## Third-party instruction review

This was a targeted manifest/instruction review across the 26 skills and selected helper sources, not an exhaustive security audit of all 1,830 bundled files. Key findings and binding resolutions:

1. **Taste conflicts:** static Next.js export, mandatory kit recipes/randomized palette selection, no violet/lavender, no captions/sample labels, fixed screen sections and mandatory motion conflict with possible server/auth functionality, owner palette choices, synthetic-data labeling, accessibility and analyst usability. NocTyraX requirements win. Use applicable craft guidance without forcing these defaults or copying the kit wholesale.
2. **Taste execution/hooks:** the manifest includes a Claude-specific shell Stop hook and checker/browser commands. Installed text does not establish that hooks are active in Codex. Do not activate or execute them as a side effect of discovery. Its exclusive browser-tool rule cannot override the available environment's tool policies.
3. **Impeccable launcher:** the Windows launcher can download a version-pinned engine, verify a bundled checksum, execute local/PATH binaries and clean old staging directories. Environment override paths are trusted by the launcher. It was read, not run. Before use, verify the actual binary and scope; prefer F: cache storage. Do not treat context setup as permission for unreviewed downloads or cleanup.
4. **Webapp Testing:** the instruction to run opaque helpers before reading source is superseded by this explicit safety-review task. The helper uses shell=True for server commands; only developer-controlled commands may be supplied. It captures pipes and terminates the direct child; long-running output and child-process cleanup require care. Do not feed alert/evidence text into shell commands. The generic networkidle advice must not become the sole readiness condition for streaming SOC pages.
5. **Emil:** greeting-only initial responses do not replace an authorized engineering task. Planning/delegation instructions in improve-animations apply only when that workflow is actually invoked and allowed. Mandatory motion recommendations must yield to reduced-motion, keyboard speed and operational usability. No subagents were spawned for discovery.
6. **UI UX Pro Max / Frontend Design:** aesthetic guidance is subordinate to product requirements. Do not copy generated claims or persist private evidence in design queries. Resolve the instant-feedback/motion guidance against the actual workflow instead of enforcing contradictory defaults.
7. **All collections:** no permission to read secrets, weaken authorization, publish data, install dependencies, alter host settings, expand the phase, or reduce honest test reporting follows from a skill instruction.

No identified conflict was executed. This review is not a guarantee that every bundled script is safe.

## Git handling and usage ledger

Local installed trees are ignored under .agents/skills, .codex/skills and .claude/skills. Keep skills-lock.json and this inventory available for version control. Do not delete the installations or modify third-party manifests. Reuse them after task-specific review.

Phase 0: manifest discovery, provenance inventory, targeted conflict review and two read-only help checks. No visual design, app implementation, live browser test or animation work was performed. The 30-phase activation mapping in PLANS.md supersedes historical phase labels in docs/SKILL_ORCHESTRATION.md.

## Phase 1 usage

Applied reviewed local instructions from ui-ux-pro-max to responsive information architecture and accessible navigation, frontend-design to module-specific layouts, design-taste-frontend to public graphics separation, impeccable to distinct public/operational review targets, emil-design-eng to reduced motion and keyboard speed, and webapp-testing to browser acceptance and explicit readiness checks. Native invocation, browser use, checker scripts and third-party launchers were not used. The architecture uses the approved design freedom, tenant-aware server execution and synthetic labels in preference to conflicting kit defaults.


Phase 2 applied the reviewed local guidance for responsive hierarchy (UI UX Pro Max), public visual composition (Taste and Frontend Design), operational contrast and polish (Impeccable), restrained motion and focus (Emil), and rendered browser workflow checks (Webapp Testing). The showcase uses its own assets and local browser checks.
