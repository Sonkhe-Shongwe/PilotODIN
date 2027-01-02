# P4 | Owner-supplied PowerShell probe package static intake

1 December 2026. Operation P4-CPU-AB-POWERSHELL-STATIC-INTAKE-20261201; live parent 5a3e245402f67a42959279cf276f64933568f313. Owner provided PowerShell-7.6.10-win-x64.zip in direct response to the [readiness review evidence request](./P4_CPU_AB_CONSOLIDATED_READINESS_REVIEW_2026-12-01.md). Scope: read-only static inspection of the new supplied input and evidence checkpoint. No new acquisition, extraction, installation, loading, execution, CI, candidate activation, owner-device access, product integration, rights change, phase advance or original data modification. The previous disarmed candidate 5bddb0047820c8b1aebb1c0aaa6d105011b3f1df remains unchanged. No new execution authority inferred. R0 additional expenditure.

## Actual verified evidence

Official PowerShell 7.6.10 x64 ZIP release asset 732745470, expected and actual bytes 109626781, SHA256 7d871531806eb1646264e4bbabd9f0c30c23355591bc756bb9909448c29ae166. Exact archive bytes matched previously recorded independent publisher pin before member inspection. Publisher [release](https://github.com/PowerShell/PowerShell/releases/tag/v7.6.10). This is an independently hash-pinned archive, not individual publisher member attestations or Authenticode proof.

Actual inspection: 661 entries (658 regular files, three zero-size directory records), 256675473 expanded bytes, 320 root files. Bounded supplied-package static scope: exact archive size, <=256 MiB expansion and <=32 MiB per member; this distinct package has nested directories, not llama.cpp's flat <=256-entry rule. Verified no case-fold duplicate, unsafe path, reserved Windows segment, trailing dot/space, file/ancestor collision, encryption, unexpected flag or external attributes, extra/comment fields, local/central mismatch, local gaps or EOCD trailing bytes; stored/deflate only; all 658 streamed through CRC-checked decompression and exact length/SHA256. No archive member extracted or executed. Only generated text evidence files written in isolated analysis container, original upload unchanged. Full local TSV made available to owner, not binary published.

Canonical file inventory: rows sorted by original case-sensitive relative path ordinal, UTF-8, lowercase SHA256 TAB decimal byte count TAB original relative path LF, no header, directory records omitted.
- All 658 regular files: SHA256 5050ded6902734546fcd7c78a2218f36ea883002c5892e12e52906cb836f5081.
- Root-only 320 files: SHA256 ef630222848c6ab6c20db225a9c2c7b7dd48be51d5e470069b33e4896844e755.
- Directory records: Modules/PackageManagement/coreclr/, Modules/PowerShellGet/DscResources/, Modules/PowerShellGet/Modules/.

Observed identity of relevant core host, managed runtime, configuration and explicit licence/notice names:

| File | Bytes | SHA256 |
|---|---:|---|
| pwsh.exe | 301384 | e94166ed9f376559c1359bafb08bc49e463a494c330f67644ec1d9f1ffeb5ee5 |
| pwsh.dll | 157464 | e54c91d2db5f9a3fba99af20a847036130db7eda16215a9d6028ce682b7d29c8 |
| pwsh.deps.json | 99694 | d483965b02b32e10fddc902451781397e38716074594f0e2095a383090fc858a |
| pwsh.runtimeconfig.json | 790 | a654d34d6234407378785e9856c170a32c7338ffe55d69bbf09c37026408ca04 |
| powershell.config.json | 190 | 98c0e5b6ee17eb8b8f4e4940c2b2528689cec8470db4bde427ad16d90d6a52d4 |
| hostfxr.dll | 379688 | 2c14e9b4a540d98971b60cbaffcdde4f22328bd24bf75b68aa9e6bee13c2ca25 |
| hostpolicy.dll | 378664 | 20405152b719ccb8d4e0361f3259db8875d8d4f3c97d1fbea4e1ca6cc6d21902 |
| coreclr.dll | 4613416 | a6988fc77326c245873986446de4f15218df929664750d333cb2d42486c071da |
| clrjit.dll | 2096464 | 22231ec740134103c575c7869b060b4ba2250b4ab9b5f964b93e94298b53a1e1 |
| System.Private.CoreLib.dll | 16033576 | 983f5c8957437aa38fcd239606e60dc2a4a6f551605311591a72e5b285eae957 |
| System.Management.Automation.dll | 19670880 | a689b32adcea9a781caa0fbae25ca55ed40f084247fc877d2cbbc8278d283c01 |
| System.Runtime.Intrinsics.dll | 17232 | 422f93053057449c08daa91b49f2eb7503fa4ccc1462ef5556cfe0e1fa5b0003 |
| System.Threading.Thread.dll | 15656 | cd8833667e8f837040194ee9cca2e3e047c50a897e1514f59049c9d95e354a42 |
| System.Diagnostics.Process.dll | 329552 | 126bd07fb3a59d1880d1d5ac11ade6e161932535eb5104550c4eba1d0abbfef0 |
| build.manifest | 4973 | 07368749f01394e1ff712194d4732a7691699da25e17c0eb445688784e605f2e |
| build.manifest.sig | 3277 | 2025d032fbc003edfbc8b4c39ee57964e9a4bb9cb100346e5cdb8ce224423e5b |
| LICENSE.txt | 1095 | 296604f12546653ed97726dc5fc2f3945d4cca1f07abd2589f531647177b06fc |
| Modules/Microsoft.PowerShell.PSResourceGet/LICENSE | 1095 | be5723395260d4f07283d596f4b375810eb695653d48d52a5062c0f7070573a3 |
| Modules/Microsoft.PowerShell.PSResourceGet/Notice.txt | 158819 | cb3714c1f7fc609fee9264c5f7e87df89121d09242a4dccefe4815e9d784aa65 |
| Modules/Microsoft.PowerShell.ThreadJob/LICENSE | 1095 | 296604f12546653ed97726dc5fc2f3945d4cca1f07abd2589f531647177b06fc |
| Modules/Microsoft.PowerShell.ThreadJob/ThirdPartyNotices.txt | 1979 | 296ff3e4a93bc8c20ca5c20d0e1a70b8c4622fadf0351a37845a63ed52585279 |
| Modules/PSReadLine/License.txt | 1324 | 25c2fdfcdc653f65629233f5ef217a83287733d3c0299c207b0bca865508c463 |
| ThirdPartyNotices.txt | 210587 | 5a2d792aa9dae45da7579398ca08c0fbb47d78c563cce492e311b9d5eb9a2142 |

Runtimeconfig: net10.0, self-contained included Microsoft.NETCore.App 10.0.15 and Microsoft.WindowsDesktop.App 10.0.15, deps runtime target .NETCoreApp,Version=v10.0/win7-x64, 54 declared libraries. powershell.config.json defaults RemoteSigned; not a runtime trust boundary. build.manifest and build.manifest.sig present and hashed, signature trust/chain/revocation not verified. Root MIT licence and third-party notices present (including third-party conditions); explicit named notice inventory seven. No new redistribution/use-rights conclusion beyond the evidence, preserve prior private-development-only and third-party obligations.

Bounded PE32+ x64 static ordinary and delay import parsing performed for pwsh.exe, hostfxr.dll, hostpolicy.dll, coreclr.dll, clrjit.dll; all five passed. Static ordinary names:
- pwsh.exe: advapi32.dll, api-ms-win-crt-convert-l1-1-0.dll, api-ms-win-crt-heap-l1-1-0.dll, api-ms-win-crt-locale-l1-1-0.dll, api-ms-win-crt-math-l1-1-0.dll, api-ms-win-crt-runtime-l1-1-0.dll, api-ms-win-crt-stdio-l1-1-0.dll, api-ms-win-crt-string-l1-1-0.dll, api-ms-win-crt-time-l1-1-0.dll, kernel32.dll, shell32.dll, user32.dll.
- hostfxr.dll: advapi32.dll, api-ms-win-crt-convert-l1-1-0.dll, api-ms-win-crt-heap-l1-1-0.dll, api-ms-win-crt-locale-l1-1-0.dll, api-ms-win-crt-math-l1-1-0.dll, api-ms-win-crt-runtime-l1-1-0.dll, api-ms-win-crt-stdio-l1-1-0.dll, api-ms-win-crt-string-l1-1-0.dll, api-ms-win-crt-time-l1-1-0.dll, kernel32.dll.
- hostpolicy.dll: same ordinary list as hostfxr plus api-ms-win-crt-filesystem-l1-1-0.dll.
- coreclr.dll: advapi32.dll, api-ms-win-crt-convert-l1-1-0.dll, api-ms-win-crt-environment-l1-1-0.dll, api-ms-win-crt-heap-l1-1-0.dll, api-ms-win-crt-math-l1-1-0.dll, api-ms-win-crt-runtime-l1-1-0.dll, api-ms-win-crt-stdio-l1-1-0.dll, api-ms-win-crt-string-l1-1-0.dll, api-ms-win-crt-time-l1-1-0.dll, api-ms-win-crt-utility-l1-1-0.dll, kernel32.dll, ole32.dll, oleaut32.dll, user32.dll; delay api-ms-win-core-winrt-l1-1-0.dll and version.dll.
- clrjit.dll: api-ms-win-crt-convert-l1-1-0.dll, api-ms-win-crt-heap-l1-1-0.dll, api-ms-win-crt-math-l1-1-0.dll, api-ms-win-crt-runtime-l1-1-0.dll, api-ms-win-crt-stdio-l1-1-0.dll, api-ms-win-crt-string-l1-1-0.dll, kernel32.dll.
Other four delay lists empty. No comprehensive managed assembly/dynamic PInvoke/runtime loader closure established, no installed host or System32 identity inferred. Full package inventory is an independent expectation to compare, not actual host proof.

## Finite disposition

Missing publisher package bytes/member expectation blocker resolved. Actual installed probe package may differ from ZIP (MSI or newer runner); fail closed on any unresolved discrepancy, no trust from path/version alone. The aggregate full-tree inventory provides a way to verify the entire installed package without guessing per-member closure. Next explicitly scoped preparation should implement bounded read-only actual host comparison against the independent full-package manifest, exact installed tool/dependency and rights admission, correct probe hard output/lifetime/positive settlement, and finish the remaining integrated driver/scorer source tests in one batch. Do not set APPROVED_PROBE_SHA256 or activate execution from this receipt. If exact tool admission cannot be achieved in that finite preparation or the later authorised in-job gate refuses, stop this optimisation route and request an owner decision on compact structured planning instead; do not cycle through more CPU variants or package downloads. No standalone hosted diagnostic job required or approved. Actual target host CPU features, OS vector state, affinity and performance remain unknown. No physical proof, full licence/redistribution claim, independent egress/settlement proof or acceptance credit. Preserve existing one-use and source binding controls, R0, 2 GiB admission, 1 GiB scratch cap, original strict benchmark, R02/R03/R06/E2/E/W and all phase/installer holds. P4 14/20 official, source 15/17, C5 8/8 scoped, D 0/2. Preserve all 71 detached candidates and unknown owner-local work.
