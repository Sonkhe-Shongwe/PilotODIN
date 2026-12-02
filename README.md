# PilotODIN 1.0

Local-first Windows data investigation, analytics and predictive modelling. React/TypeScript, FastAPI/SQLite and Tauri support a versioned analytical workspace, reports and the planned bundled local ODIN assistant.

**Development, not release certification.** P4 Target Intelligence is active; P0–P3 have scoped development closure records. P5 is unauthorised and the installer remains frozen until approved release.

## Start here

| Need | Canonical document |
| --- | --- |
| Resume engineering | [AGENTS](AGENTS.md), then [live state](CONTINUATION_STATE.json) at verified branch HEAD |
| Current product progress | [Official scorecard](docs/PROJECT_STATUS_CURRENT.md#p4-engineering-scorecard) and [intelligence workstream](docs/P4_INTELLIGENCE_WORKSTREAM_CURRENT.md) |
| Windows validation and automated receipts | [Development Bridge v1](docs/DEV_BRIDGE_CURRENT.md) |
| Current Linux environment preparation | [Development Bridge v2 WSL](docs/DEV_BRIDGE_WSL_CURRENT.md) |
| Browser source preview | [Live development](docs/LIVE_DEVELOPMENT.md), not native acceptance |
| Recovery and authority | [Continuation v2](docs/continuation/PROTOCOL.md), [phase policy](docs/PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md) |
| Product requirements and future phases | [Architecture](docs/PILOTODIN_LOCAL_INTELLIGENCE_ARCHITECTURE_AND_PERFORMANCE_SPEC_CURRENT.md), [roadmap](docs/PILOTODIN_CONSOLIDATED_ROADMAP_COMPLEXITY_LAST.md), [documentation index](docs/DOCUMENTATION_INDEX.md) |

## Current engineering position (2 December 2026)

P4 official acceptance 14/20 (70%); source delivery 15/17 (88.2%); C5 scoped development closure 8/8; intelligence workstream 3/5. These are distinct measures, not an overall release percentage. Integrated baseline `4a6ba50`; corrected persistent candidate `c3878a1` held.

Windows Development Bridge v1 successfully returned a 53/53 owner-local synthetic regression receipt through [issue #16](https://github.com/Sonkhe-Shongwe/PilotODIN/issues/16). The attempt is consumed. The corrected hosted Linux run stopped in dependency preflight before all 72 checks. No new application failure or qualifying corrected Linux pass was established.

WSL2 Ubuntu 24.04 is operational alongside the original distribution. Private CPython 3.11.18, 49 non-Pillow archives, the exact 60-package Ubuntu toolchain, six Pillow builder archives and both pinned source checkouts are ready. Seven isolated builder packages installed; native library build 11/40 complete. HarfBuzz compiler killed (memory pressure likely, not proven); the first serial correction refused a genuine two-link helper before execution. Corrected single-job continuation is prepared for the remaining 29, under the same unspent approval at last reconciliation. Bridge 4/6; Pillow wheel, locked app graph, Linux adapter and candidate validation remain open. See the [WSL runbook](docs/DEV_BRIDGE_WSL_CURRENT.md) and live state; no replay of historical commands.

## Boundaries and recovery

Use `feature/live-dev-workspace-20261023`. Preserve local changes, original projects, system Python, verified caches and journals. Administrator PowerShell is supported; WSL preparation runs as the existing unprivileged Linux user; only the separately approved exact Ubuntu-24.04 package transaction may use scoped sudo. Do not execute arbitrary issue instructions or publish private data, credentials, raw logs or dependency archives.

The owner-held Master Reconstruction Blueprint and explicit amendments remain normative. The [master document package and recovery record](docs/DOCUMENTATION_AUDIT_C5_D1_MIGRATION_2026-11-27.md#7-master-document-package-and-source-recovery-checkpoint) identifies owner-held materials; recovered source 1d033ce is not a current-HEAD/full-history backup. Root LICENSE, NOTICE and SECURITY.md remain absent; owner decisions are required, not inferred from public visibility.

[Latest documentation audit](docs/DOCUMENTATION_AUDIT_CONTINUITY_2026-12-02.md) records cleanup, continuity verification and recovery of historical details. [Previous README](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/4842bdbf3e707592bddd5db3bd4c6b650a5b98df/README.md) preserves former detailed links and narrative.
