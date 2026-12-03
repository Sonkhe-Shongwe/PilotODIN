# P4 O5 | Bounded optimisation evidence consolidation

Date: 2026-12-03. [Exact owner authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#3-december-2026--owner-defers-o4-and-authorises-o5-documentary-consolidation). Reviewed live HEAD `1bdda3b65e489f0d15c7ea9c8bab17c386bfad8e`. Integrated product `cfdeb69fb1b29cad2e543deb03a7e4a086b808ad`, exact product tree `5576a022f69ba3ffe3993a80fcc197401270587d`. Documentation only.

## Disposition and earned progress

The bounded optimisation investigation is administratively concluded. **Only O1 is qualified (1/5, 20%). O5 documentary consolidation is complete; O5 consolidated performance qualification is NOT earned.** No successful optimisation is integrated or claimed. O2/O3 remain detached and explicitly owner-deferred without promotion; O4 owner-deferred without implementation. Original integrated source and its scoped 102-check acceptance remain unchanged, not broader acceptance. Original 30% latency/20% peak-memory aspirations remain unachieved/unverified, not relaxed or deleted.

| Milestone | Evidence and disposition | Earned |
|---|---|---:|
| O1 baseline | Scoped synthetic WSL baseline accepted, one-use invocation consumed/disarmed. | 1 |
| O2 materialisation | Correctness passed; performance screening failed; owner deferred, consumed/disarmed. | 0 |
| O3 calculation reduction | Correctness passed; performance screening failed; owner deferred, consumed/disarmed. | 0 |
| O4 controlled reuse | Static design review complete, no-go under current contract; owner deferred without implementation. | 0 |
| O5 consolidated qualification | Documentation complete, no combined candidate or new comparison; performance qualification not earned. | 0 |

## Historical evidence and workload scope

O1: 18 cells, 90 measured + 18 warmups = 108 investigations. 1k/10k/100k rows, 8/50 columns, 2/24 groups and three objectives (missingness association, group comparison, denominator comparison). Reported medians 161.405–4294.757 ms; largest measured max 6631.728 ms; largest sampled RSS 328.11 MiB, cumulative RSS 335.73 MiB. 100k × 50 materialisation/total median ratios 89.2%, 88.0%, 91.6%, parse 86.2%, 85.5%, 87.4%; registry 4.8%, 6.1%, 3.4% respectively. Inclusive phase medians are not additive CPU profiles. No claim of a global SLA or physical 8 GB Windows performance. Historical RSS counter discrepancies preserved.

O2 correctness: 136 top-level tests and 24 subtests passed; 18 stages. Exact detached candidate `2d97de5a09d8926f18d6df090403a219e39d679c`, tree `e806a8d39d23df8506db4fcf2724e2e0f70b7ee1`. O3 correctness: 47 top-level tests and 49 subtests passed; 18 stages. Exact detached candidate `cc7cd542cfbcf78a0754349ed97047cd3b76f84d`, tree `44118445b64508b34f96fba06ea65b7bc10f0bb7`. Both comparisons used the original integrated product independently, not cumulative O2+O3. Each A/B: 18 matched cells, 180 measured + 36 warmups, 30 measured + 6 warmup fallback controls, 26 stages, 18/18 facts/counters parity and reported preservation. O2/O3 correctness does not override performance failures.

Totals across completed historical executions: 540 investigations (450 measured, 90 warmups), 72 fallback calls (60 measured, 12 warmups), 183 top-level correctness test executions and 73 subtest executions. These are counts of executions, not distinct tests/coverage or additional acceptance points. No new execution in O5.

| Screen | O2 | O3 |
|---|---|---|
| Primary | Wide 100k three-objective end-to-end geometric B/A 0.8245396922; 17.546% lower latency; pass. | Two 100k missingness inclusive registry medians geometric B/A 1.0248970923; 2.490% higher; fail. |
| Target end-to-end | Within O2 primary screen (all three wide medians no worse). | Narrow +4.188%, wide -2.026%; fail. |
| General latency | 10k wide missingness +23.073%; fail. | 10k wide missingness +14.785%, 100k wide denominator +12.421%; fail. |
| Fallback | CRLF +10.852%, excess over bound 0.204801 ms; fail. | All three variants pass. |
| Memory | Narrow 100k cumulative +13.341%, sampled group +13.624%, sampled denominator +13.372%; fail. | Narrow 100k cumulative +16.960%, sampled missingness +13.269%, group +28.971%, denominator +16.766%; fail. |
| Faster medians | 15/18 | 10/18 |
| Largest measured maxima | A 3.583s, B 2.932s | A 3.155s, B 4.471s |
| Overall | Three of four screens failed | Four of five screens failed |

Common general median ceiling 1.10× baseline; per fallback allowed increase max(10%,2ms); sampled and cumulative RSS separately max(10%,5MiB). O2 and O3 primary targets differ, so do not compare the primary ratios as like-for-like speedups. Both A/B minimum guest headrooms reported above 2GiB. Same per-profile cumulative peak is repeated across its three cells, not three independent observations. No causal attribution to one allocation or kernel; separate baseline runs, five measured repeats/cell, profile order, process history, cache/thermal/load/allocator variation, no independent raw machine attestation. Original O1 is historical reference, not a substituted A/B arm. Owner-local digests and preservation checks retained at original receipts. No retrospective threshold change or selective acceptance.

## O4 architectural finding and future conditions

The static review found four/five materialisations and nine/eleven instrumented source-read calls across 3/4-step investigations, with 100k arm-A materialisation shares approximately 74–90%, compile shares below 0.08%. Source reads are counted calls, not necessarily equal-byte scans. A plan cache offers negligible measured opportunity. Deriving facts from prior receipts may make independent coverage tautological. Raw frames, masks or byte caches across independent DATA leases violate current lifetime/ownership protections. No frame, result or plan cache was introduced. A bounded same-lease multi-step topology is only a future architectural option: distinct approval and design proof required, fresh equivalent memory/policy admission, exact project/version/lifecycle/lineage/source verification and permission witnesses, opaque lease identity, cancellation/deadline, independent fact checks, per-step atomic publication and journal integrity, fairness, resume and confirmed cleanup. No relaxed source/digest/permission or memory floor, no second engine, schema or dependency change. No O4 measurement or performance claim. Owner explicitly chose deferral; no future implementation or benchmark scheduled.

## Remaining P4 acceptance (unchanged; not authorised by this record)

The [official scorecard](./PROJECT_STATUS_CURRENT.md#p4-engineering-scorecard) remains sole acceptance authority. Recomputed 20 rows, 14 earned, six open; no scorecard edit.

| Check | Required outcome | Current disposition |
|---|---|---|
| R02.5 | Complete calibrated hosted N12 mutation/filesystem audit | FAIL / coverage BLOCKED; prohibited operations and unresolved attribution remain. |
| R02.6 | Complete hosted N12 startup-to-exit network isolation | FAIL; unexpected loopback and non-loopback traffic, validated attribution and egress control outstanding. |
| R03.3 | Physical 8 GB Windows Qwen starts and answers offline | Hosted PASS / physical startup DEFERRED; previous physical headroom insufficient. |
| R03.4 | Physical 8 GB coexistence with analytics/WebView2 within resource/responsiveness limits | NOT RUN. |
| R06.1 | Evidence-supported historical original app-data incident disposition | OPEN; 74 historical differences and unknown writer. |
| R06.2 | Separately approved owner-device original-tree preservation endpoint/interval test | NOT RUN. |

Source A/B/C each 5/5; D 0/2; total 15/17 (88.2%). Official 14/20 (70%). Intelligence 5/5 scoped; WSL 6/6 scoped; C5 8/8 scoped. R02.5 subchecks 0/5; N12 0/2; four-gate 1/4; mutation preparation 3/4; G2 BLOCKED, G3/G4 PENDING, Gate C UNVERIFIED REQUIRED FOR REAL PREDICTION USE. P4 active; P5 and later held, installer frozen, release not certified. Prior physical R03.2 credit preserved, no contradiction with unearned R03.3/R03.4. No weighted combined progress or conflation of source with acceptance. Unrelated C5-HDP-01 approval unchanged, no invocation implied. All 85 detached candidates preserved; owner-local unpublished work remains UNINSPECTED_PRESERVE.

## Evidence inventory (original immutable blob pins)

- [P4_O1_BASELINE_MEASUREMENTS_2026-12-03.json](./P4_O1_BASELINE_MEASUREMENTS_2026-12-03.json) `57d3694785372fd083204320dfac05d952c9457f`
- [P4_O2_VALIDATION_RESULT_2026-12-03.json](./P4_O2_VALIDATION_RESULT_2026-12-03.json) `f4f795328816f4db216a581b33804d2b657d8002`
- [P4_O2_AB_EXECUTION_RESULT_2026-12-03.json](./P4_O2_AB_EXECUTION_RESULT_2026-12-03.json) `bf562b988cc0ed71671888c2386f58d457f2fbe1`
- [P4_O3_VALIDATION_RESULT_2026-12-03.json](./P4_O3_VALIDATION_RESULT_2026-12-03.json) `ebd7074f673cb3c0699461127e859556d0357e71`
- [P4_O3_AB_EXECUTION_RESULT_2026-12-03.json](./P4_O3_AB_EXECUTION_RESULT_2026-12-03.json) `66e2008ea05b835ea290ec50e9801215874473e2`
- [P4_O4_CONTROLLED_ANALYTICAL_REUSE_DESIGN_REVIEW_2026-12-03.md](./P4_O4_CONTROLLED_ANALYTICAL_REUSE_DESIGN_REVIEW_2026-12-03.md) `7fc17e0c798e94d33dd4c47559ee6334e4a0c271`
- [PROJECT_STATUS_CURRENT.md](./PROJECT_STATUS_CURRENT.md) `e067ba0c3c2a2d2df20db78226e9c1bb9509bb96`

## Next decision and limitations

Recommend a bounded P4 remaining-acceptance prioritisation and evidence-readiness review only after explicit owner direction; use governing requirements, current blockers and original evidence, assess prerequisites, cost, owner-device constraints and feasible next task. Do not authorise any native or hosted run, diagnostic, implementation, candidate preparation, source retrieval or phase advance here. Do not reopen O2/O3/O4 or adjust their thresholds automatically. No new credit. Documentation-only review; no independent owner device, private raw files, physical RAM, network isolation, license redistribution or billing attestation. Historical macro rights unresolved. R0 additional-expenditure target; no new paid acquisition or compute. This is an administrative closure of this bounded investigation, not product optimisation acceptance or phase closure.
