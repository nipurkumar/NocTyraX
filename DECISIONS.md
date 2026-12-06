# Decisions

| ID | Decision | Reason / status |
| --- | --- | --- |
| D0001 | Use the 30 phases in PLANS.md | Owner directive supersedes historical sequencing; product scope preserved. |
| D0002 | Keep full master text in MASTER_SPEC.md and skill directive in docs/SKILL_ORCHESTRATION.md | Avoid duplicated specifications; preserve supplied text and provenance. |
| D0003 | Work at F:\Portfolio\NocTyraX | Owner-selected location; avoids placing project data on C:. |
| D0004 | Do not relocate Docker/WSL or alter host settings | Docker and Ubuntu virtual disks already reside on F:; no privileged changes authorized. |
| D0005 | Defer dependency versions and architecture choices | Phase 1 and later remain unauthorized; installed versions are observations, not compatibility guarantees. |
| D0006 | Do not bypass protected .git paths | git init was denied; record a blocker and use an owner-controlled terminal to finish initialization. |
| D0007 | No duplicate skill installs | Accessible locations lack the requested collections, but WSL is inaccessible; resolve location before installing. |

Future project-local cache preference: ignored .cache/npm and .cache/uv under this F: workspace, configured per process when installing dependencies. No global cache settings have been changed.


## Final Phase 0 revalidation decisions

| ID | Decision | Reason / status |
| --- | --- | --- |
| D0008 | Accept explicit owner runtime verification with clear attribution | Docker/WSL restrictions affect this sandbox; they do not invalidate owner-observed health. No exact unseen Ubuntu/uv version asserted. |
| D0009 | Close initialization blockers; retain execution limits | Git/main and 26 local skill manifests independently verified. Phase 0 passes; no later phase authorized. D0006 remains the rule against bypassing Git permissions. |
| D0010 | Recommend uv-managed Python 3.12 | Provisional backend baseline; resolve and test dependencies during authorized backend work. Do not alter system Python or reinstall uv. |
| D0011 | Retain modular Docker profiles and F: storage preference | Limited physical RAM and owner-reported 3.827 GiB Docker allocation; guest virtual capacity does not increase host free disk. |
| D0012 | Separate installed instructions from native dispatcher registration | All local instructions are readable; current executor catalog does not expose their identifiers. Do not claim automatic/native invocation. |
| D0013 | Track installer lock and audit inventory; ignore local skill trees | Preserve version provenance without committing 1,830 third-party files. No installed files deleted or modified. |
| D0014 | Project requirements supersede conflicting skill defaults | Preserve authentication architecture, synthetic-data labels, owner design freedom, accessibility and execution authorization. Details in SKILLS.md. |
| D0015 | Defer helper engine/browser setup until relevant phase | Impeccable can download/execute binaries; Playwright absent in current Python. Two safe helper help checks passed; full workflows not claimed. |

D0007's initial missing-skill observation is superseded: all five collections are now present in the project. No duplicate installation was needed.
