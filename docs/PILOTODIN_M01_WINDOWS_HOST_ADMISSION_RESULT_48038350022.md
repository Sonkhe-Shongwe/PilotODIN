# M01 Windows host-admission terminal result — 8 December 2026

## Binding and observed result
- Development write-ahead: `735259874ee072e18a1dd1b305b2214e4b2feeb5`; control parent `911e0b0cd83c8c48bbf7a74f87730a26327430f0`; actual activation `5d3ddc3fcaa1e253394622f4842755dc84f3ca7c`; tree `ba1624654d86d35fc6feb01baf3dad5c80a37998`.
- Workflow blob `58c576ab2be8ddbb4c8b7b3e98dd96e8c5e6501b`; request blob `d71d49918d5ecc74b1faf4a6db5cc5fcf157b59f`; binding `docs/PILOTODIN_M01_WINDOWS_HOST_ADMISSION_BINDING_2026-12-08.md` (`d3e1ad88803297b24bf805cdf0512c372dce3856`).
- [Provider run 48038350022](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/48038350022), job 147380838332: terminal failure, setup and complete-job success; host admission step failure, exit 1. Artifacts endpoint returned an empty list.
- Actual log evidence (not echoed workflow instructions):
```text
2026-12-08T10:18:50.1149945Z M01_HOST {"platform":"windows|x86_64","docker":"29.7.2","activeWindowsLicenses":1,"edition":"Microsoft Windows Server 2022 Datacenter","image":"20261129.381.1","build":"20348","localDaemon":true}
2026-12-08T10:18:50.1770434Z M01_CACHED_IMAGE {"osVersion":"10.0.20348.5873","os":"windows","arch":"amd64","repoDigestMatch":true,"imageId":"sha256:c098b835fc159430a8f2c0bd2d7d5fe832b009a8695cfd8b23c34a2886c87a00"}
2026-12-08T10:19:15.8739028Z M01_PROBE {"isolated":true,"exit":0,"connected":false,"defaultRouteCount":1,"nonLoopbackAddressCount":2,"mode":"nat"}
2026-12-08T10:19:16.0121718Z M01_SETTLEMENT {"listenerStopped":true,"noPull":true,"remaining":0,"owned":1,"noArtifactUpload":true}
2026-12-08T10:19:16.1498283Z CONNECTION_ORACLE_MISMATCH
2026-12-08T10:19:16.1511121Z ##[error]Process completed with exit code 1.
```

Host identity and cached image identity observed; this is not independent licensing entitlement or redistribution qualification. NAT container had addresses and default route but the TCP positive control did not connect; the actual reason is unknown. No calibrated positive, no execution of the network-none negative, and no scoped admission PASS. The control design used a host listener at the NAT gateway; this is an unresolved reachability assumption, not evidence that offline isolation failed or succeeded. Do not alter firewall, disable security, or replay unchanged. Owned container removed, listener stopped and zero remaining owned containers observed in the job; no image pull or artifact upload. No compile, LLVM-MinGW acquisition, model acquisition, renderer parity or inference performed by this attempt.

## Reconciliation and next material prerequisite
Exact control commit remains at the observed activation; its guard requires the original parent/message and run attempt 1. The attempt is consumed and must not be replayed. Broader explicit M01 Packages 02–03 authority remains active, bounded by original criteria and R0. Material prerequisite: independently calibrated positive/negative network route for a disposable Windows build environment, with applicable rights and custody. A distinct inert peer-container positive calibration could be considered only after source-supported feasibility, exact reviewed endpoint/settlement design and new write-ahead binding under existing authority. This is a hypothesis, not verified feasibility; no retry issued. No acquisition or build until host admission; no owner-device access or security changes. Initial preactivation state-field ambiguity corrected without ref movement or runner execution.

Package 01 8/8, Packages 02 and 03 each 0/4; M01 0/8, 1/12 packages passed, 0 exceptions; P4 source 15/17, official 14/20, D0/2. No new credit, integration, phase advance, installer or release. Integrated product SHA `649ae4bc2fe0c8dd121b73ea6639cd4b3c5f08d9` unchanged. All prior acceptance constraints and six formal gaps remain. Standard public runner only, no paid features requested; account-wide billing not inspected.
