# IPD-2 | CfT acquisition terminal result and retained cache hold

5 December 2026. Owner-returned receipt at issued HEAD dc7ddf694b4aef2b9c7bd6fabe281279c4da2dc6, state 1b9dc9cd14361b751ea69e3f62ebe9e0a403f763, exact acquisition tool 72b3bff8f542b87fd829f068ce32d40c7219f835. [Binding](./P4_IPD_2_CFT_ACQUISITION_BINDING_2026-12-05.md) and authority matched. Product 2ffb55d74973ba49357744a3fab4c84053622deb unchanged; no observed hosted push runs at issued HEAD.

```text
OPERATION=P4-IPD-2-CFT-ACQUISITION-20261205
HEAD=dc7ddf694b4aef2b9c7bd6fabe281279c4da2dc6
SOURCE_VALIDATION=PASS
CFT_CONTROLS=PASS crc32c=1 zip_positive=1 zip_negative=7
CFT_STAGE=ATTEMPT_RESERVED
CFT_METADATA={"bytes":217364368,"generation":"1794440813766545","hashes":{"crc32c":"1kUKCQ==","md5":"/D0bAnch4OXv43Ig5iwAQg=="}}
CFT_STAGE=ARCHIVE_CHECKSUMS_PASS
CFT_STAGE=SAFE_EXTRACTION_PASS
{"operation":"P4-IPD-2-CFT-ACQUISITION-20261205","status":"STOP_NO_REPLAY","stage":"BINARY_ADMISSION","reason":"CFT_CACHED_TRUST_REFUSED","browser_launched":false,"acceptance_credit":0}
EXIT_CODE=1
```

## Reconciliation and next decision

Owner-reported partial success: nine preflight controls, exact generation-bound object transfer (217364368 bytes, within 256 MiB), publisher MD5 and CRC32C, independent archive SHA-256 computation and retained-file comparison, safe extraction with per-file hash comparison and archive settlement reached. Actual SHA-256 values, extracted size/count and file manifest were not emitted; no manifest pin or licence review. The cache is reported created, not independently inspected. Code calls PE x64 and exact version check on each core binary before signature; refusal proves at least chrome.exe's version/architecture passed, but cannot determine whether refusal was exe or DLL or the WinVerifyTrust HRESULT. Generic refusal cannot distinguish missing cached chain, bad/absent signature or other trust error. No signer admission, no browser launch and no product test. Do not infer trust from publisher checksums.

Consume/disarm acquisition grant. Preserve TEMP/PilotODIN-IPD-2-CFT-159.0.8154.6, original zip, extracted files, metadata, previous graphical attempts, 87 detached references and unknown owner-local work; no deletion, redownload, extraction replay, certificate store/policy changes or sandbox weakening. Graphical draft stays disarmed, manifest SHA null. Recommend one separately approved read-only retained-cache evidence review: recompute archive publisher checksums and SHA-256, match extracted members against archive with existing caps; obtain exact cache-only WinVerifyTrust HRESULT and per-core-file architecture/version/signer evidence and bounded notice inventory; no network, browser launch, executable invocation, trust-store changes, or new acquisition. If refusal remains, stop; any fresh online trust validation or alternative admission method requires distinct authority. This is not permission to bypass trust or run the browser. No automatic retry. Exact tool and scope require binding before owner-local execution.

Official P4 14/20, source 15/17, IPD-1 3/3, IPD-2 1/3, no new credit, no product source change. Installer frozen, P5 held. R0 additional paid resources requested; data allowance and billing not audited.
