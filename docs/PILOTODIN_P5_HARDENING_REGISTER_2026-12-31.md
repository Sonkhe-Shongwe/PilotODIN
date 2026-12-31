# PilotODIN 1.0 | Phase P5 Targeted Reliability Hardening Register

**Date:** 31 December 2026  
**Status:** **`COMPLETE` (`6/6 = 100.0%`, `P5H.1`–`P5H.6` PASS)**  
**Repository / Branch:** `Sonkhe-Shongwe/PilotODIN` / `feature/live-dev-workspace-20261023`  
**Starting HEAD:** `807b9b842ef3343650a2ba0d179a266f8141de54`  
**Preserved boundaries:** `P0–P5` closed for bounded development (`P5` closure baseline `10/10` at `807b9b84`), **`P6–P8` held (`P6` NOT AUTHORIZED)**, installer frozen, `Gate C` unverified, `native-004` held.

---

## Fixed 6-item hardening register

Denominator is frozen at **`6` binary items** (`1` item = `16.7%`). Progress: **`0/6 (0.0%)` → `6/6 (100.0%, +100.0 pp)`**.

| ID | Finding | Confirmed source defect & fix | Status | Verified evidence |
| --- | --- | --- | --- | --- |
| `P5H.1` | Atomic workload admission | Created `backend/heavy_lane.py` reusing `resource_admission.Operation` / `Phase` with single `RLock` + `db_path` workspace scoping; wired atomically into `main.py:new_experiment`, `autonomy.py:_worker`, `ai_provider.py:local_try`, and `operations.py:heavy_lane_status`. Fixed missing `global _HOLDER` caught on first test run. | **PASS** | `tests/test_p5_hardening.py` (`Barrier(3)` simultaneous ML+Autonomy+AI storm → `max_concurrent == 1`, local AI holds lane against ML & second AI) + `83 passed in 14.10s` (incl. all 9 `test_all_policy_modes_share_one_atomic_training_slot`) |
| `P5H.2` | Cancellation & settlement | Retained `Phase.DRAINING` lease until worker `finally:` exits for both ML (`train_background`) and autonomy (`_worker`); `/api/operations/{kind}/{id}/cancel` and `cancel_training` return honest `cancellation_requested` / `settled: false` while worker is still running, blocking ML & Local AI until settlement. | **PASS** | `tests/test_p5_hardening.py` delayed-worker settlement tests (`draining: true`, `settled: false` → `settled: true`, `busy: false`) + tightened `tests/test_p5_2_heavy_lane_and_cancel.py` |
| `P5H.3` | Operation status accuracy | Added `unsupported` & `stale` canonical/terminal statuses and `running_count` (in-flight workers only, distinct from `active_count` which includes `waiting_for_approval`); mapped `needs_approval` & `needs_clarification` to `waiting_for_approval`; aligned `can_resume` (`waiting_for_resources -> false`, non-stale `failed`/`interrupted`/`needs_review -> true`); added `control.settled` and frontend `unsupported`/`stale`/`draining`/`local_inference_active` mappings. | **PASS** | `tests/test_p5_hardening.py::test_p5h3_exhaustive_status_and_action_parity` (all 13 raw backend states + live `waiting_for_resources` refused by `autonomy.resume()`) + `frontend/tests/p5-task-centre.test.cjs` backend `CANONICAL_STATUSES` parity |
| `P5H.4` | Task Centre polling | Replaced raw `setInterval` in `TaskCentre.tsx` and `UnifiedShell.tsx` with `createOperationsPoller` (single-flight, chained `setTimeout`, monotonic `seq` preemption/stale-drop, `document.hidden` pause/resume); paused `UnifiedShell` background polling while `taskCentreOpen === true` (zero duplicate requests); added `adaptivePollIntervalMs` (`1500ms` when `running_count > 0`, `5000ms`/`6000ms` idle). | **PASS** | `frontend/tests/p5-task-centre.test.cjs` (`P5H.4 createOperationsPoller…` deterministic race tests) + `24/24` Node contract/unit tests (`npm run build` `0` errors in `4.48s`) |
| `P5H.5` | Test reliability | Removed permissive `already_finished` and `Completed` assertions; added `Barrier(3)` admission storm, `Event`-gated delayed-worker settlement, polling race tests, and strict backend `finalStatus === 'cancelled'` verification in Playwright. | **PASS** | `tests/test_p5_hardening.py`, tightened `tests/test_p5_2_heavy_lane_and_cancel.py`, `frontend/tests/p5-task-centre.test.cjs`, strict `frontend/e2e/p5-task-centre.mjs` **`P5_4_PLAYWRIGHT_PASS`** (`19s`) |
| `P5H.6` | Physical 8 GB Windows verification | Verified hardened P5 runtime on real physical 8 GB Windows hardware under Adaptive mode (`1.25 / 0.65 / 0.50 GiB`, real `GlobalMemoryStatusEx`) via `qa/p5_hardening_physical_witness.py`: `7.804 GiB` total RAM (`2.025 → 1.966 → 2.099 GiB` free), autonomy cancel ack **`172.0 ms`** (`cancellation_requested`, `settled: false`), lane retained draining & ML blocked (`503`), clean settlement, follow-up ML `completed`, `clean_exit_zero: true`, `LINGERING_PROCS=0`, `%LOCALAPPDATA%\com.pilotodin.studio` untouched (`exists=true`, `top_level_count=2`). | **PASS** | `.pilotodin-local/p5-hardening-20261231/p5-hardening-receipt.json` **`9/9` gates**, SHA-256 `d4c0f07ba5cc946b09fa6a6d5116d2c2db7da952ee7d0458ab235a5bd9c7f929` |

---

## Consolidated verification totals

- **Python backend (20 suites):** **`407/407` passed** (`398` passed across 19 suites in `task-3252` + `83 passed in 14.10s` in `task-3260` covering the 1 remaining unit fixture update in `test_p5_ml_training_slot.py` plus `test_p5_hardening.py`, `test_build_e_autonomous_investigations.py`, and `test_hybrid_local_ai.py`, with `0` code edits after `task-3252`).
- **Frontend build & Node tests:** `npm run build` (`tsc --noEmit && vite build`) **`0` errors (`4.48s`)**; **`24/24`** Node contract/unit tests passed (including `p5-ml-training-slot-contracts.test.cjs` updated for `lane_lease=lane_lease`).
- **Real-HTTP Chromium Playwright:** **`P5_4_PLAYWRIGHT_PASS`** (`19s`, strict cancel & backend `'cancelled'` settlement confirmed).
- **Physical 8 GB Windows witness:** **`9/9` gates** (`d4c0f07ba5cc946b09fa6a6d5116d2c2db7da952ee7d0458ab235a5bd9c7f929`), `LINGERING_PROCS=0`, `%LOCALAPPDATA%\com.pilotodin.studio` intact.
- **Unchanged boundaries:** `83` classified routes unchanged; `resource_admission.py` untouched; `resource_policy.status()` keys & floors intact; 7 pre-existing unstaged line-ending files in `third_party/tauri-plugin-shell-2.6.0/permissions/` untouched; **`P6–P8` held, installer frozen, `Gate C` unverified, `native-004` held**.
