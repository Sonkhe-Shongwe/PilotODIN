# P4 | Final bounded RAQM inspection correction prepared, unissued

10 December 2026 SAST. Owner response "okay lets do it" to correcting the inspection script, finishing dependency qualification and avoiding a project within a project. Interpreted as approval for bounded source preparation under existing authority, not activation of a previously unreviewed exact native candidate. Development 44170c67c1e659ff2d3521a00af42177a6c0318b, state 544dd0dc2f089b311e46de904722692008545ff2, product 88d5f01c278aac7267b8e5b4e8b918787c7c9cbe. Prior [terminal result](./PILOTODIN_P4_PILLOW_SOURCE_GUARD_RESULT_48489655897.md) 08add4fb58d8bcb8977771368e39d0b7b374f62f; run48489655897/job148957137269 consumed. No pending runs or operations. Six selected active document pins and fixed register verified. All historical active-read pins preserved by exact prior state pointer. Native build, wheel repair and hash-locked installation passed; wheel inspection failed at BASIC layout direction. No retained wheel body or verified settlement.

## Minimal test correction and actual focused proof

Exact upstream Pillow ImageFont.py at 35a4496add72b26df649238d84a5be55a0b264ef blob 4ba2fc67806866a6ed98be264999e47883e01f3e: load_default explicitly selects Layout.BASIC, font_variant reuses in-memory font bytes and accepts layout_engine. The new inspector reuses the same embedded font, explicitly selects RAQM and refuses fallback before drawing. No font acquisition, new feature, threshold relaxation, dependency or product source change. Exact new lines:

```python
font=ImageFont.load_default(size=16).font_variant(layout_engine=ImageFont.Layout.RAQM)
need(font.layout_engine==ImageFont.Layout.RAQM,"RAQM_LAYOUT_ENGINE")
ImageDraw.Draw(canvas).text((2,2),"PilotODIN",font=font,direction="ltr",fill="white")
```

Existing disposable Linux environment Pillow12.3.0/RAQM0.10.5, no install/download. Actual seven checks passed: RAQM feature available; default BASIC; old direction exception reproduced; corrected drawing produced nonempty pixels; original font bytes identical; simulated BASIC fallback refused by RAQM_LAYOUT_ENGINE; mocked blank renderer refused by existing RAQM_DRAW check. Observed corrected bbox (4,6,72,18) in initial direct probe. This verifies the test change at scoped existing environment only, not target Pillow13.1.0.dev0 or Windows DLLs. Remaining feature gates, JPEG2000 roundtrip, loaded DLL identity, Brotli version, PE/native inventory and settlement unchanged. No fresh compilation or full Windows inspection.

## Exact detached candidate

P4-D1-PILLOW-RAQM-INSPECTOR-01, [b7208d3a5b1083eb0b3bbfa4663c86e7c44ae40a](https://github.com/Sonkhe-Shongwe/PilotODIN/commit/b7208d3a5b1083eb0b3bbfa4663c86e7c44ae40a), tree 1e5fa7f2a36022c1ff3ee1857620cbb76a0976b5, parent 8da75b54de1e40f7f8cc6d948d57f60c9ee7c2df. Four changed paths, no changes to builder, OpenJPEG patch, portfile, diagnostic runner or capture. Exact changed blobs:
- qa/hosted-engineering/pillow-corrected/inspect_wheel.py 1bc69cf4a79655fd03aa6eefd78da855584edaf3
- qa/hosted-engineering/pillow-corrected/controller.py 2c32f157405f366c964766a2b399c9abc92880fd (operation ID only)
- qa/hosted-engineering/request.json 10f7b1c25d47ffe238836c05523ce33cde13e701
- .github/workflows/standing-hosted-engineering.yml 96dc75abae1e1c993775064c504df378dc717440

Verified exact parent/tree, four changed paths, seven pinned input blobs and workflow pin correspondence, marker correspondence, unchanged limits, zero candidate push runs. One prospective expected-parent non-force activation, after separate exact owner approval and write-ahead. No activation in preparation.

## Endpoint and authority

One final bounded Windows hosted acquisition, compilation and inspection run only, same standard public windows-2022 runner max85min, controller4500s, outer3300s/native3240s, seven direct downloads max8 GETs expected10257846 bytes, three shallow Git fetches, pinned native transitive traffic time-bounded but not independently aggregate byte/GET capped. Rebuild is necessary because prior wheel was not retained and must not be claimed reusable. No paid resources requested; billing uninspected. No cache/uploads/secrets/cross-run transfer/ReportLab acquisition/owner-device/OS-security change/production promotion/redistribution/installer/release. Actual positive RAQM draw, all original inspection and owned settlement expected, else park custom route pending owner-level dependency decision. No automatic retry or extra diagnostics. Even a scoped pass is not complete production kit admission. Maximum immediate official credit0. No checkpoint earned/reopened. P4 package07/12 0/5 (0%) unchanged, passed2/12 excepted0, official14/20 (70%), source15/17 (88.2%), D0/2. Preserve 183 existing detached entries plus new candidate, unknown owner-local custody, PFC06 exhausted,08.1/Qwen/M01 parked, PFC-D unchanged. P5/installer/release held. Full state validator not executed.
