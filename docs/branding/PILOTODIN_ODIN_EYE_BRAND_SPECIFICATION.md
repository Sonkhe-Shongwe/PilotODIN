# PilotODIN Odin Eye brand specification

The owner approved Odin Eye as the canonical PilotODIN identity at the [Gate B brand checkpoint](https://github.com/Sonkhe-Shongwe/PilotODIN/commit/7f310ca5e31c7184e0d4aa8be653d77194d4e5d4). Use it consistently on application surfaces and future release materials. Preserve the PilotODIN spelling, indigo navigation, violet selection, cyan instrumentation and live SAST clock and date.

## Authoritative artwork

The owner-supplied `PilotODIN-Odin-Eye-Brand-Kit.zip` has SHA-256 `3b603bc403a482e1b73900908b126a09fee542d450f56f2481f34e697dfd004d`. The supplied SVGs define the violet outer contours, cyan faceted iris, transparent diamond aperture and outlined Manrope Bold wordmark. Use the supplied masters at their original proportions and preserve the outline geometry and fill colours. The browser assets and supplied Manrope OFL notice are in [frontend/public/brand](../../frontend/public/brand/). The release-only artwork is retained with the owner kit.

| Surface | Canonical asset and treatment |
| --- | --- |
| Persistent indigo shell in Light, Dark and System | `pilotodin-lockup-dark.svg` at 32 CSS px high. |
| Compact shell | `odin-eye-dark.svg` at 28 CSS px from 760 CSS px down. |
| Startup and standalone workspace navigation | Match the actual surface with the dark or light lockup. Use its matching eye where the standalone navigation is compact. |
| Forced colours | Use the matching black or white lockup or eye on the system canvas. |
| Browser tab | Use `pilotodin-favicon.svg` with the supplied 16, 32 and 48 px `favicon.ico` fallback. |
| Future print and release materials | Choose an approved horizontal or stacked master for the available space and background. Use black or white where one-colour production requires it. |
| Windows executable, taskbar, shortcuts and installer | Use the supplied application icon and ICO after separate P8 authorization. Verify integration against the installed product. |

The mark colours are `#A692FF`, `#67DEE5` and `#F4F5FA` on the dark variant, and `#5537BE`, `#087E8B` and `#14182C` on the light variant. Keep those values within the mark. Workspace controls, charts and status colours continue to use PilotODIN's semantic theme tokens. Keep brand assets local for offline use.

## Accessibility and motion

Expose one accessible name, PilotODIN, at each visible brand surface. The logo adds no keyboard stop to the shell. At mount the persistent shell uses the supplied 220 ms opacity and scale reveal. It plays once per shell mount and is static under reduced motion and forced colours. Navigation and analytical controls retain their existing feedback.

## Release acceptance

Local Windows staging contains `pilotodin-app-icon.svg`, nine PNG sizes from 16 to 1024 px and `pilotodin.ico` with 16, 24, 32, 48, 64, 128 and 256 px PNG frames. ICO SHA-256 is `a87e2b09bb8be5b43fba3c76257ed1d84811e37b4379c813ba3670462d32682e`. Carry the pinned assets into P8 input review, packaging, offline native startup and installed DPI verification. Maintain all installer, native-004, Gate C and P8 holds. [P8 acceptance plan](../PILOTODIN_P8_IMPLEMENTATION_AND_ACCEPTANCE_PLAN_2027-01-01.md)

[Neural Horizon](NEURAL_HORIZON_DIRECTION.md) is retained as historical design evidence.
