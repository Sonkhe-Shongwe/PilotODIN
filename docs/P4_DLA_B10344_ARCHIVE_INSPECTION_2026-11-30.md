# P4 DLA | One-use b10344 runtime archive inspection result

30 November 2026. Operation P4-DLA-B10344-ARCHIVE-INSPECTION-20261130. [Owner authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#30-november-2026--owner-authorises-one-pinned-b10344-runtime-archive-inspection), write-ahead bdcc35a265fe040a44b503fcc6cc738eb108b879, tree d4cb760135ce369a8cd9fb44bcc3aa34cbe19668; reviewed parent 62edfda937f3f522025e587d4da982b8145e795a. Product ccf1cb777d990fc11af763a0e7732531852ed757 unchanged.

## Actual single attempt

Publisher [release metadata](https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/b10344) reconfirmed asset 508982136, llama-b10344-bin-win-cpu-x64.zip, 18406491 bytes, SHA256 c0cec8825843957cae6620f927eb6eb9f7f4680da3206910932ea9075f91b405, commit 7a20b417f4526cae073bd997af5020cea3e7ccbe. Published and verified write-ahead before any transfer; no associated CI runs. Exact authorised URL only, anonymous HTTPS, no redirect received or followed, no retry. Used disposable analysis environment, not owner device or GitHub Actions. Standard-library bounded in-memory transfer and ZIP/PE static review path was prepared; no repository verifier was executed, no archive parsing reached. Import-table analysis was not implemented in that one-off path, so even a successful body would still have required independent import/rights disposition. No weaker evidence method adopted.

Actual terminal tool result:
```json
{
  "operation": "P4-DLA-B10344-ARCHIVE-INSPECTION-20261130",
  "attempts": 1,
  "requests": 1,
  "received_bytes": 0,
  "archive_sha256": null,
  "members": [],
  "status": "BLOCKED",
  "runtime_executed": false,
  "extracted": false,
  "disk_artifact_written": false,
  "retry": false,
  "error_type": "URLError",
  "error": "[Errno -3] Temporary failure in name resolution",
  "elapsed_seconds": 0.014,
  "private_archive_retained": false
}
```

One issued GET attempt failed at name resolution; no successful remote HTTP response or body. No acquired or retained archive, no files extracted, no installation, runtime execution, model acquisition, paid resource, CI, OS configuration change or owner-device access. In-memory buffer cleared, no artifact written. Expected publisher checksum is not an observed archive digest. No member names, lengths, hashes, PE identity, imports, embedded notices, rights or compatibility established. This is an analysis-environment connectivity blocker, not an archive defect or proof the publisher is unavailable. No bypass, alternate provider, proxy workaround or retry.

**Disposition: BLOCKED_TRANSPORT_DNS_ZERO_BYTES.** One-use approval consumed/disarmed conservatively upon the attempted acquisition, even though zero bytes received. No reusable or implied technical retry. Original Granite pointer/size/rights, runtime member/rights and independent listener/settlement barriers unchanged. Prior held Stage 1 and evaluator drafts retained; no integration. R03/R06/D/G2/physical and original acceptance holds unchanged. P4 14/20, source 15/17, C5 8/8, D0/2. No acceptance credit. No new diagnostics. Next material input is an independently reviewable exact publisher archive member inventory/rights record or a distinct explicit one-time acquisition/inspection decision in an environment with confirmed suitable delivery capability; no new transfer under this approval. Preserve original data and unpublished candidates.

Live publication is documentation only, no workflow edits; skip CI. Verify expected parent, exact terminal diff, receipt and head-associated run count.