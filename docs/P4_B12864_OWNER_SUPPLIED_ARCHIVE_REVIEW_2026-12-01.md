# P4 | Owner-supplied b12864 static archive review

1 December 2026; operation P4-B12864-OWNER-SUPPLIED-ARCHIVE-STATIC-REVIEW-20261201; parent 1fb09daa95bd5d76fd7df88113bc06cd6428a8f5. Owner supplied requested ZIP as new input; read-only review, not replay of consumed remote acquisition. Preserve [DNS failure](./P4_B12864_STATIC_CPU_EVIDENCE_2026-12-01.md) and [source review](./P4_HARDWARE_CPU_BACKEND_SOURCE_REVIEW_2026-12-01.md). No download, executable extraction/loading, model acquisition, native execution, CI, owner-device access, integration or phase advance.

## Verified archive

Exact pinned size 25421270 bytes and SHA256 758fc7c4e1d1e80e5657367c4327673045972b1d92687c6293889577c01261f0 matched. Asset 812923316, b12864 upstream 2924a0e26b10f75e3f970443d5fca204cea4ae1. 52 flat regular members, 66614557 expanded bytes; safe names, casefold uniqueness, local/central ZIP consistency, bounded timestamp fields, CRC/decompression, member hash and size checks passed within original 256-member/256-MiB caps. 51 PE files statically checked for PE32+ x64 machine/role, section bounds, ordinary/delay imports; no delay imports found. No member written to disk or executed; temporary text inventory only. No binary published.

All 14 CPU DLLs present; identical static import-name lists to generic:

| DLL tag (ggml-cpu-TAG.dll) | Bytes | SHA256 |
|---|---:|---|
| alderlake | 1508864 | d9e8430c1235e4a22297df359f38e6c045839bbaeffb72b16c233be73435b78d |
| cannonlake | 1744384 | 438207bf3cbffa44121a482d09fd528edd4aa44e8234bd0c0e675091051c5ed2 |
| cascadelake | 1713664 | cba6aede61c3dd03de97d637d27da1e159581dae0302c39fc6c632354771709e |
| cooperlake | 1722880 | db4a4886096f7688a7cef073acc1a190a7f485f337dee25e8f360142f182bf0d |
| haswell | 1515008 | 829f75aecf97c554d52c2f29b1301d137a4911d0811027b9da4c0d3f24a73de7 |
| icelake | 1722368 | c000ff4fd2f6f5c267bd111f699b057f1154c60d6d4cff0acb038c499a9ec02d |
| ivybridge | 1381888 | 5dbbd4f16ebc14637a1b2d627e1119a6db3dae3204d138d47e40cc09929f66db |
| piledriver | 1376768 | 4f0d2671cfaf93a6bec4da7a9523dc3da63f848ad5767fc822805b7d559f673e |
| sandybridge | 1353216 | ef270206bfe4db88f4c9a517e65a2baea0c099128659d8ad04a7fa94add91fdf |
| sapphirerapids | 2001920 | 74645fc1e97351cc5b6636695e91b76eafbc24941dada3b8f7ecde6ff8b06d13 |
| skylakex | 1735680 | ef56d83bea5d8922d1eceefe88365f5ff3199c67e5724064153b1d29a71101b0 |
| sse42 | 975360 | 7d000fed704ad21ad7af9e3477dc163625270404f52b9a88e645afac7fcb9f00 |
| x64 | 968192 | 559253c272e34fbdcb3c44bfd6f43e76f53ae2bad2bb0f9219dd5cca558bad41 |
| zen4 | 1731584 | 292f13421465762f5e2496a7343a7d76a849895d34c7b678d77cf1efec81b5bf |

CPU ordinary imports: advapi32.dll, api-ms-win-crt-convert-l1-1-0.dll, api-ms-win-crt-environment-l1-1-0.dll, api-ms-win-crt-heap-l1-1-0.dll, api-ms-win-crt-math-l1-1-0.dll, api-ms-win-crt-runtime-l1-1-0.dll, api-ms-win-crt-stdio-l1-1-0.dll, api-ms-win-crt-string-l1-1-0.dll, ggml-base.dll, kernel32.dll, libomp.dll, msvcp140.dll, vcruntime140.dll. Delay imports empty.

## A/B closure

Both server + one CPU DLL roots produce nine-file in-archive static import closure. Eight shared runtime binaries and generic CPU DLL match prior native receipt 9/9:

| File (generic profile) | SHA256 |
|---|---|
| ggml-base.dll | 8f0f386f70095ed97cf70d3f88335167c0aeb3931520e49050e5efb4db8a0943 |
| ggml-cpu-x64.dll | 559253c272e34fbdcb3c44bfd6f43e76f53ae2bad2bb0f9219dd5cca558bad41 |
| ggml.dll | a6e0298f56cb878e509302905a121c87ed53014089a1f73de7a8eff22673fa9b |
| libomp.dll | 1e4222f195d84e7355109d778e751dfe3c085e42c947f7fe3d7853181329dd40 |
| llama-common.dll | a7bbcaddcc4ff84e723f4ef15ef94421b2ea953355cf369e8b3d497d950f7549 |
| llama-server-impl.dll | 68cc60ab30cc38825940c1ba4b94021f058358beb51c806459a2803e4b20ba8e |
| llama-server.exe | b19e12d274271e9d9aa0a868dcb19167e9a9fffe1e7cdede76051ba82ecdbb13 |
| llama.dll | 8556b8318948352b073382fe96a2ca595d404e97b67179be6e49c6635e58d580 |
| mtmd.dll | 606343b45c38ac1d7df995433262de0bbf68c91bf77f121cf3729ed20bc1cd2a |

Generic closure 28870656 bytes; Haswell closure 29417472 bytes. Only CPU DLL differs; delta 546816 bytes on disk, not RAM. Identical external import-name unions (19): advapi32.dll, api-ms-win-crt-convert-l1-1-0.dll, api-ms-win-crt-environment-l1-1-0.dll, api-ms-win-crt-filesystem-l1-1-0.dll, api-ms-win-crt-heap-l1-1-0.dll, api-ms-win-crt-locale-l1-1-0.dll, api-ms-win-crt-math-l1-1-0.dll, api-ms-win-crt-runtime-l1-1-0.dll, api-ms-win-crt-stdio-l1-1-0.dll, api-ms-win-crt-string-l1-1-0.dll, api-ms-win-crt-time-l1-1-0.dll, api-ms-win-crt-utility-l1-1-0.dll, crypt32.dll, kernel32.dll, msvcp140.dll, psapi.dll, vcruntime140.dll, vcruntime140_1.dll, ws2_32.dll. Actual Windows dependency resolution/dynamic loading not established. Exclude RPC and other CPU variants from experimental profiles.

Only explicit license-named archive member LICENSE-LLVM-OpenMP (19741 bytes) matches expected SHA256 fdad1758a9e1f9d5a81e18879b3406772115edc92c24bfa36b70c654f325e8e4. Same static libomp/CRT imports; no new static dependency names. Existing private-development-use conditions remain; no full rights, redistribution or production admission claim.

## Next decision

Archive blocker resolved; intended host CPU/OS vector state unknown. Prefer one bounded generic vs Haswell same-model exploratory comparison using existing pinned runtime/model, same quantization, cases, CPU2/2, batch2048/512, context2048, parallel1, 128 output, cache and scoring policy. Fail closed on actual CPU features/OS-enabled XMM/YMM state, affinity, exact archive/member/rights and loader admission before optimized execution. Verify loaded modules and owned settlement. Separately authorized finite hosted A/B may include its own prelaunch CPU gate, avoiding standalone speculative diagnostics. Preserve strict benchmark/long-case failure, separate exploratory evidence, hard deadlines, no retry, resource floors and all security/licensing/acceptance requirements. No preparation or execution authority inferred. Physical 8 GB qualification separate. No performance or quality improvement established; P4 14/20 official, 15/17 source, D0/2 and C5 8/8 scoped unchanged; R0. All 68 detached candidates and unknown owner-local work preserved.
