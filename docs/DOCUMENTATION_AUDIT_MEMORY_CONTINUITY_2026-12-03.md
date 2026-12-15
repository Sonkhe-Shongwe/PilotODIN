# PilotODIN | Small documentation audit and ordinary-use memory continuity

3 December 2026. Owner-requested documentation audit only. Prior live HEAD `25518e6bb0090489aed43088c5def2c44c74f938`, tree `a2d4ed5bea63ee1a8a85e09b5fc327e0b88c61f0`; integrated source `cfdeb69fb1b29cad2e543deb03a7e4a086b808ad`. [Authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#3-december-2026--owner-requests-small-memory-continuity-documentation-audit). No new execution or acceptance. [Earlier audit](./DOCUMENTATION_AUDIT_CONTINUITY_2026-12-03.md) remains historical.

## 1. Owner-reported observations, not acceptance evidence

Source: owner-pasted diagnostic output and screenshots in the current 3 December conversation; no independent machine access or raw trace collection. Do not publish private paths, SIDs, serials, credentials, screenshots or full process inventory. Retain historical 18 November 0.936 GiB observation and associated deferral; the later values do not replace it.

| Ordinary-use snapshot | Available physical RAM | Qualification boundary |
|---|---:|---|
| First PowerShell, reported 17:44:40 | 2.104 GiB | 7.804 GiB usable, 5.700 GiB in use, 12.398 GiB committed / 25.804 GiB limit; point-in-time only |
| Second PowerShell | 2088 MiB = 2.039 GiB | Nonpaged 1063.5 MiB, paged 511.7 MiB |
| Service diagnostic | 1467 MiB = 1.433 GiB | Nonpaged 1060.7 MiB; ~54h uptime, no page inputs at sample |
| Task Manager | approx. 1.0 GiB | 6.8/7.8 GB used, 604 MB compressed, 995 MB cached, 13.1/25.8 GB committed, ~1 GB nonpaged |
| RAMMap | 953256 KiB = 0.909 GiB | Standby 667340 + zeroed 250576 + free 35340 KiB; total usable 8183096 KiB (7.804 GiB); not a model run |

Sparse readings span ~0.909–2.104 GiB on 3 December. They show volatility and that ordinary-use RAM can fall below the existing 2 GiB inference screening floor. The owner's 1–1.5 GiB practical design envelope is plausible but **not a measured time-weighted average** or guarantee. No fresh physical admission, model execution or whole-app measurement. Browser active-use load is legitimate, not a requirement to close it. Commit is not physical RAM; compressed pages and kernel categories can overlap other views. Standby is already available; modified pages are not immediately free. No cache clearing benefit assumed.

## 2. Targeted Windows investigation disposition

RAMMap process-private 3648760 KiB total, 3005952 KiB active; mapped file 1683860 KiB total, 1070024 KiB active; nonpaged 1138616 KiB (~1111.9 MiB). Eight visible Chrome processes ~1398.4 MiB private pages in a later view; browser task footprints for the long ChatGPT tab and YouTube ~1075.2 and 477.0 MiB, not additive to physical categories. Most measured optional services individually small; no large proven service recovery. No confirmed memory leak. Do not disable compression, security, page file, drivers or essential services. RAMMap snapshots differ in time and scope.

Pool-tag readout using owner-run internal Windows API (not independently verified PoolMon): ismc 321.07 MiB, EtwB 164.50 MiB, ConT 103.27 MiB. Tags are attribution leads, not verified allocating modules or safely recoverable bytes. Intel RST VMD 9A0B version 18.7.0.1002 dated December 2021; iaStorVD running Boot; no confirmed safe OEM update or causal leak on this machine. Do not uninstall storage controller, change BIOS RAID/VMD or force generic driver. Active ETW sessions reported; WPR -status collectors -details reports not recording, does not imply no ETW. No arbitrary tracing stops. No further Windows investigation recommended absent new concrete evidence or separately approved scope. No confirmed permanent RAM recovery. No claims that startup settings were changed or restart performed. Prior web comparisons are not independent owner-machine evidence. R0 additional spend target.

## 3. Architectural implications, not new milestones

The integrated source already supplies deterministic-first verified answers and bounded persistent analytical investigations; [O5](./P4_O5_OPTIMISATION_EVIDENCE_CONSOLIDATION_2026-12-03.md) retains all failed optimisation screens. Materialisation was dominant; no optimisation promoted. Historical model observations: Qwen3 1.7B ~2068.9 MiB worker peak, 2/5 strict; Qwen3 0.6B 934.9 MiB, 2/4; SmolLM2 420 MiB, 1/4; Granite 652.1 MiB, 0/5 analytics; Liquid LIA-2 ~784 MiB sampled peak, 0/2 exact grades and long-context timeout, CSI-4 2/8. Different conditions, not comparable whole-app fit. No new candidate selected; CPU A/B parked.

The proposed M1/M2 review is a decision option, not an approved engineering or testing stage: whole-app budget (pre-app, idle, request, incremental, working-set/commit/paging and post-settlement; no overlapping sums), task inventory of what deterministic routing already covers versus genuine language/ambiguity/interpretation needs, evidence and independent verification. M3–M5 remain conditional ideas (compact plan, on-demand/context management, physical proof); do not create progress counters or duplicate LIA. Illustrative 512 MiB reserve leaves 512/768/1024 MiB at 1/1.25/1.5 GiB available, not established safe reserve or model-only budget. Mapping/page file/quantisation/shared GPU do not create new RAM; quality and latency tradeoffs require proof. Existing owned coordinator FLOORS: 2 GiB LOCAL_INFERENCE; 0.75 GiB other heavy operations; one lane even Performance. Legacy mode-specific resource_policy helper and isolated 1.50 GiB QA profile do not override owned admission. Preserve all privacy, licensing, version/consent, source, cancellation/settlement, physical acceptance and R0. No automatic cloud or model-free substitution for R03.3. No model download, new runtime, threshold change, candidate or new qualification.

## 4. Active-document reconciliation

Replaced stale O1 planning/current-action pointers in README, index, architecture and tracker; relabelled historical CPU and O1 proposals rather than deleting evidence. Added current low-memory evidence and bounded design option to architecture and navigation; AGENTS points here without changing authority; live state records this audit while retaining prior R06.1 next owner decision. [Prioritisation](./P4_REMAINING_ACCEPTANCE_PRIORITISATION_2026-12-03.md) remains unchanged and is authoritative for its reviewed date; later memory snapshots supplement, not rewrite, it. Root START_HERE.md was absent; README and AGENTS are the actual entry points. No invented file or new handoff protocol. No change to official scorecard, blueprint, original evidence, implementation, workflow or frozen installer. Existing documents' historical blob pins refer to their recorded revision, not claims of current content. Original versions retained at exact pre-audit commit above.

Updated document pins (new / previous):
- `docs/PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md`: `9b058483280af1a894c9d3ad5177a50adbe148d1` / `ae869088484ddcbbf0ae0bc48bbf809efd898816`
- `docs/PILOTODIN_LOCAL_INTELLIGENCE_ARCHITECTURE_AND_PERFORMANCE_SPEC_CURRENT.md`: `643b1f1dd0fa4ee4f7e556bf6371ed3cd6709fad` / `efb91b1a447c44d752f2af2bac5ea6d8498f59cc`
- `docs/P4_INTELLIGENCE_WORKSTREAM_CURRENT.md`: `5b06d86a9bb28c5758a3d64611ec984f352d6aa0` / `133a798aee941521ad132df6262cf60dba0afa48`
- `README.md`: `2d3fa3600977d3c4918ee2a4e7a8094f3cc1a915` / `9b1baa7e0fa9f9690a4c36778af2a992bf2621a4`
- `docs/DOCUMENTATION_INDEX.md`: `015d678d4ae9bc1f5340c82dd5729acd3c78e7ba` / `9e7dde22ccd75ff749f411d507a0f4d5b0b07e52`
- `AGENTS.md`: `50091499b65691534cd892c9cf49ed5be88ecf9f` / `b8eee4f683c5e30a9dc9800348e4ff34fc1a05d1`

Reviewed source/evidence pins at pre-audit HEAD:
- `backend/resource_admission.py` `8b8ebf06e4e530bad18799124e1020281c37d3d1`
- `backend/resource_policy.py` `cc0e40e331eff122162ab2fe9a7ad19aca88fa0e`
- `backend/autonomy.py` `ac0483a7d0b0fe0362fb6b741f39020f45d7a1b9`
- `backend/ai_provider.py` `9620f682eb1a590514a9b847eaf5738e293c5787`
- `docs/P4_REMAINING_ACCEPTANCE_PRIORITISATION_2026-12-03.md` `64a4193dc35bc2aa9913cce60957de377b400c68`
- `docs/P4_O5_OPTIMISATION_EVIDENCE_CONSOLIDATION_2026-12-03.md` `14d40eac4e2a33ed49b66edba8fa60b358afae3e`
- `docs/P4_CPU_AB_FINAL_PREPARATION_AND_STOP_2026-12-01.md` `ef646a955b9e24bf215ca8fb4a39ee7dedaa377b`
- `docs/P4_CSI4_NATIVE_QUALITY_RESULT_46636161240.json` `9cb27ccb955a9970ad91fe9671c1e7430d2b370c`
- `docs/PROJECT_STATUS_CURRENT.md` `e067ba0c3c2a2d2df20db78226e9c1bb9509bb96`

## 5. Handoff and boundaries

P4 official 14/20 (70%), source 15/17 (88.2%, D0/2), C5 8/8 scoped, intelligence 5/5 scoped, WSL 6/6 scoped, optimisation 1/5 qualified. Six open: R02.5, R02.6, R03.3, R03.4, R06.1, R06.2. G2 BLOCKED, G3/G4 PENDING; Gate C unverified. O2/O3/O4 deferred, O5 documentary only. R06.1 historical strict FAIL, 74 differences, writer UNKNOWN and owner-reported absence of incident-time evidence unchanged; no incident disposition approved. 85 detached candidates and 141 consumed/disarmed grants retained. Unrelated C5-HDP-01 approval not activated. Owner-local unpublished work uninspected. P5 held, installer frozen, release uncertified. Default next owner decision still R06.1; owner may explicitly choose bounded read-only M1/M2 feasibility instead. Generic next cannot override halt. No new execution, implementation, benchmark, scan, driver change, promotion or acceptance credit. Exact live publication and structural checks to be verified separately; no independent device, billing or raw-evidence attestation.
