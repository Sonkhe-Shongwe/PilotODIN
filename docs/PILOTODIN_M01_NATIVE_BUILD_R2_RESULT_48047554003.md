# M01 B2/B3 | R2 terminal result

8 December 2026. [R2 binding](./PILOTODIN_M01_NATIVE_BUILD_R2_BINDING_2026-12-08.md) 0f4ff34ead414abe1e7b7fb1a62f7269bc278b59. Write-ahead 56c1afd2d69d04954ee80c746b935ffcb0cd64c0, activation 727211590735f7be31816bf96ec31e9cc5cabdb5, workflow 980e043ccc46a432dde6ad0a35a6081c94be34f6, request 91b63b4fa210d880fdc24516b0920905c18bb5ec. [Run 48047554003](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/48047554003), job 147412528258, terminal FAILURE, exit 1, artifacts 0. Actual evidence (not echoed script):

```text
2026-12-08T11:13:19.9236983Z M01_HOST {"image":"20261129.381.1","build":"20348","docker":"29.7.2","platform":"windows|x86_64","edition":"Microsoft Windows Server 2022 Datacenter","localDaemon":true,"activeWindowsLicenses":1}
2026-12-08T11:13:19.9908088Z M01_CACHED_IMAGE {"osVersion":"10.0.20348.5873","imageId":"sha256:c098b835fc159430a8f2c0bd2d7d5fe832b009a8695cfd8b23c34a2886c87a00","arch":"amd64","repoDigestMatch":true,"os":"windows"}
2026-12-08T11:13:20.2520907Z M01_SETTLEMENT {"ownedScratchRemoved":true,"remaining":0,"noPull":true,"noArtifactUpload":true}
2026-12-08T11:13:20.354315Z & : The term 'C:\Windows\system32\curl.exe C:\Program Files\Git\ucrt64\bin\curl.exe' is not recognized (actual error text, timestamp rounded/combined)
```

Outer parse and early inner parse reached acquisition (previous generation defect resolved). Exact new cause: Get-Command curl.exe returned multiple Application results, .Source became an array and typed string Capture argument collapsed into one invalid executable name. No asset acquired, no container or build; cleanup observed. Correct scalar selection of known System32 curl.exe/tar.exe and standard Git cmd git.exe, verify leaf and use exact scalar strings, emit tool resolution before acquisition. Preserve all build controls and input identities. New distinct demonstrated failure family, within existing M01 grant, one further correction (second corrective attempt across build operation). No further blind retries. If additional failure, reconcile and evaluate materially new evidence rather than automatically continuing. No acceptance credit, no model or integration; 02/03 0/4, M01 0/8, 1/12 packages, no exceptions, 15/17 source, 14/20 official. R0 standard public runner, billing uninspected.
