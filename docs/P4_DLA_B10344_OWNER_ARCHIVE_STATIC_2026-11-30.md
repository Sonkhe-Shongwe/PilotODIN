# P4 DLA | Owner-supplied b10344 archive static evidence

30 November 2026. Operation P4-DLA-B10344-OWNER-ARCHIVE-STATIC-20261130. Parent 609d3af1d7e2990639001bb02afbd71502c8f71c, tree b9910669128c4b00e44831fc43df296644feb657, unchanged product ccf1cb777d990fc11af763a0e7732531852ed757. Owner supplied the exact ZIP in response to the request to upload unchanged for static inspection. This is read-only evidence intake, not a retry or reactivation of the consumed download grant. [Prior DNS failure](./P4_DLA_B10344_ARCHIVE_INSPECTION_2026-11-30.md) retained. No network artifact acquisition, model acquisition, CI, install, extraction to disk, execution, owner-device access, evidence-method change or integration. No binary uploaded to GitHub. Original attachment read without modification; attachment retention is controlled by the conversation, not guaranteed custody for future execution.

## Observed identity and bounded static inspection

Publisher release asset 508982136, b10344 commit 7a20b417f4526cae073bd997af5020cea3e7ccbe. Independently computed uploaded archive size 18406491 and SHA256 c0cec8825843957cae6620f927eb6eb9f7f4680da3206910932ea9075f91b405 exactly match prior publisher metadata. Read standard-library ZIP and bounded PE structures in isolated analysis environment only. 51 members, 22 EXEs, 29 DLLs, 47057248 expanded bytes. All flat ASCII names unique case-insensitively, no directories, traversal, encryption, special file attributes or unsupported compression (all deflate). Local header names, CRC/size/method/flags matched central records; contiguous local payload ends at central directory; all member CRCs and SHA256s computed. PE32+ AMD64 and DLL/EXE flags 51/51, mapped section extents and import/delay-import descriptor bounds checked; no delay imports reported. No member extracted. This is not a malware scan, formal PE verifier or actual DLL load test. No existing repository test/validator executed. No signature trust validation; only libomp140.x86_64.dll had a nonzero certificate-table length (10080 bytes); presence is not verified Authenticode. No standalone licence or notice files in the ZIP.

## Member observations (name, exact bytes, SHA256)

```text
ggml-base.dll 773120 58ef8ecf8e2a1935df8016739d7ffa2c27ab5957bade9da2273fa7ec8ed9a0b1
ggml-cpu-alderlake.dll 1180672 3999716a6d1435d32fd671ab447186c7cc2c963979140213df9de9d674aec809
ggml-cpu-cannonlake.dll 1395200 6bd046f5177afc6d6abf0e9ca2976fc0a8018998cc73e8b4dde515fd88b4ef16
ggml-cpu-cascadelake.dll 1381376 fa14cf89b26f52e97a27e8629fa56e4af815c58fa32e430d8431bbcf43a4bb33
ggml-cpu-cooperlake.dll 1382400 a041000a84601dd4ce9048f55157551854e9bc4854380298591043f785481b2f
ggml-cpu-haswell.dll 1184768 fbc3e07048d0aac83c4b6536e9c950f2a65bc10864cb6cb8b6127549a8f34bdf
ggml-cpu-icelake.dll 1388032 dac7fbee0f4667923cb1a70a9632f3a181e72cf00b84e55785bae60ee47469b6
ggml-cpu-ivybridge.dll 1073664 8721068c5370bf3b0d8f34109c46798c0a0854b49c928f02c20d21fa3a6b9ecc
ggml-cpu-piledriver.dll 1077248 a7502a2e31e2433226ca5b157ac73a09d4a0dd81bf1f93eab018bd90e933ae79
ggml-cpu-sandybridge.dll 1053696 3261830a6304b561303972fefb2a763351a0a0a36d454297170566270857c732
ggml-cpu-sapphirerapids.dll 1659904 639fc2b2450d84f6511c88a45d2209e1674455b39a25ad51d79e0ddd56c42636
ggml-cpu-skylakex.dll 1389056 922864c371bc159279efcacc6abf254cff1bd75d0f78649a33d1c7f1f2ce1bf7
ggml-cpu-sse42.dll 876544 1f27b6c79713ef3f1e8e1634b0283f7b32ec31034297d51522a439adbe180f8c
ggml-cpu-x64.dll 869376 3b2b0aa537f17191407257475f96e967db2e3f7fe6cc0729613c314c561ea5a1
ggml-cpu-zen4.dll 1389056 45b20c2d87f10e6aa811373c2b8d323aa25717de6760534d8b88d2dad71d132b
ggml-rpc-server.exe 101376 aa375dceb757cc185e63ae1af5b62900be0ed3f917280f1c9a04260fdd12b4fe
ggml-rpc.dll 137728 31e662132796d5a34e75bb225a7525a5c5d9fbb258361e523b81a040781b1c23
ggml.dll 86016 112c29c592a9b0f86bfc91aed9397d64bbd06552f68c9d503f3bbb1a545503ab
libomp140.x86_64.dll 661856 4a20c1e5c115c29771a12324513eb109badac72180f79481527ad79d996ffb33
llama-batched-bench-impl.dll 61440 14849454085d130e0169640f8dab9199144a6297712ea93c4ee9e76e32890d6e
llama-batched-bench.exe 9216 3b286e5d89e1179c8bde3f5c88c4e42f4447a0a3c34b0c93d4ab2801f1a19a35
llama-bench-impl.dll 395264 9bdf4a323f471ca084755331fbdbf20272b200eb47abb93b82caf07942ae1294
llama-bench.exe 9216 6acfe1e11bd2b8498a2f56bcc0b9027e1b0e1a1ead4d0220631594bffb3ed783
llama-cli-impl.dll 3523584 3e92130602c524b57f3eff6730b60524eb3af440c2dfa2d7efd039a77aaeefc0
llama-cli.exe 9216 ed9fae0978e5661f21ab169bd460c9ff5abb93630638bb76a6edee60394da4c9
llama-common.dll 7984128 7c7a8c2119f3437aa284f4c6529bb1cae9f6a4d290195e5b78f47a464b55b95a
llama-completion-impl.dll 133120 1c3af89db5d7dcbeac53a32c63a3fc38c6d07bee8010adc875d393a268ac35de
llama-completion.exe 9216 f2350ebc43556b7c9b6946cdf6cd9fdd480f6e52a7b6825ca8d1ce3e64f5f413
llama-fit-params-impl.dll 40960 bc0dcf66dfc273a47d9b4d574257e964dfd7e77851e80c698f4c3ec6c28ea1b7
llama-fit-params.exe 9216 5c505b0a4e612d8c244f6bfb3389915f29f83758ab3f5052b2a51c4725c84584
llama-gemma3-cli.exe 27136 e35ba8f3b66f20be404b6efa375fe9437a08d7d19d807e33237d35584508ca81
llama-gguf-split.exe 60416 67e070aba8f340e47f15f990b5aee13e9fb332ac68ad0e422067504b11d19deb
llama-imatrix.exe 252416 c72223da2e41bc6ebebc87fff17923aa9d8cb8615e8355e3861f4cc2be421afc
llama-llava-cli.exe 27136 e35ba8f3b66f20be404b6efa375fe9437a08d7d19d807e33237d35584508ca81
llama-minicpmv-cli.exe 27136 e35ba8f3b66f20be404b6efa375fe9437a08d7d19d807e33237d35584508ca81
llama-mtmd-cli.exe 84480 78ef208334fec62d62068cfd242a0b7358c602211125ceead3dd82b1347f717c
llama-mtmd-debug.exe 55296 3806c40bffe98f580fa0c35b0eaefb67a5abd5bb60a3166e7952b8b3e7b5d9dc
llama-perplexity-impl.dll 194048 41c6513af48c9ff8d06a07d75a31f48ca73bfded31b0ff26549d7b1aa3707afd
llama-perplexity.exe 9216 f16cc6637be0db618a4b7173ceb55f4745c648531532653550ade82de1ca5c40
llama-quantize-impl.dll 136704 b8a8726a2d94f1536d7b4db28b8e49bd6c85aa109eb8e1bc96228c89b0aa45c9
llama-quantize.exe 9216 0b6af264ae4e2bd724b12cebc255be86a4863320af2c52b6052a91ab7af4fd23
llama-qwen2vl-cli.exe 27136 e35ba8f3b66f20be404b6efa375fe9437a08d7d19d807e33237d35584508ca81
llama-results.exe 45568 c1ad9035979d9430159d863cdc004f9ccd489cac80e078cf8848372bbc48b996
llama-server-impl.dll 10054656 27eb413c373bad732533c3d8cde7d0841a0038be59485e2da6a4b0d323a9f8ad
llama-server.exe 9216 b2ace4b8aed7c60e217fcaed8541850f4998539b8478880f1c3264387a0a8d97
llama-template-analysis.exe 270336 d2ea4b2054ab108ec920ea3b67d60c545b8cb98e73d5010619e4f84194f3760e
llama-tokenize.exe 57344 74585e0de6f999c40765dd371a2cb5fde92a7355b774c053db800a53c71f9312
llama-tts.exe 41472 a60d96e68afd31ded7847b8f077182cc6e05a241305a327ebc64feaab2fd7071
llama.dll 2862080 b1e503807cf5811569eaa3cd867830ad73535f51efc4138b042b81284a90146f
llama.exe 83968 4db8a8555acc26ecfca8fae2c9e146c3f07e46b42afbcf02031195567e0b30b9
mtmd.dll 1476608 cd0c5118f34ebabb706a1e4deb3a7a469ca030ef4501e14d91b0fcfeef294e45
```

All 51 observations derive from bytes independently matched against the prior publisher archive digest; not a self-described staging receipt or permission to use. No final staged expectation/admission approved. The exact publisher archive remains the trust root for this observation. Do not admit an arbitrary subsequent archive or use the observed member hashes without independently reviewing the selected staged inventory and checking again before use.

## Static import closure and rights disposition

Direct/transitive ordinary and delay-import closure rooted at llama-server.exe: ggml-base.dll, ggml.dll, libomp140.x86_64.dll, llama-common.dll, llama-server-impl.dll, llama-server.exe, llama.dll, mtmd.dll (8 files). The 9216-byte server stub imports llama-server-impl.dll (10054656 bytes); the latter directly imports ggml-base.dll, ggml.dll, llama-common.dll, llama.dll, mtmd.dll plus Windows/CRT dependencies. All 51 binaries' import and delay-import directories were read; the external closure union is api-ms-win-crt-{convert,environment,filesystem,heap,locale,math,runtime,stdio,string,time,utility}-l1-1-0.dll, crypt32.dll, kernel32.dll, msvcp140.dll, psapi.dll, shell32.dll, vcruntime140.dll, vcruntime140_1.dll, ws2_32.dll; across all members also advapi32.dll. The three MSVC DLLs named above are absent from ZIP. System/API-set resolution and installed prerequisite identity are unverified. No import symbol/forwarder resolution, runtime architecture selection, loaded-module path witness or actual OS compatibility established.

Static closure is not final runtime closure. Pinned upstream [ggml backend loader](https://github.com/ggml-org/llama.cpp/blob/7a20b417f4526cae073bd997af5020cea3e7ccbe/ggml/src/ggml-backend-reg.cpp) blob e5959467071d583131ecebe462a9b4155cc04f2c lines 480, 562–591 loads backends dynamically including CPU/RPC and optional GGML_BACKEND_PATH. Archive contains 14 CPU variant DLLs and RPC DLL/server; do not treat all 51 files as required or blindly copy them. Exact approved CPU variant/selection and closed loader environment, allowlisted directories/paths and externally supplied runtime dependency expectations remain required; RPC/network capability is not proof of egress. No new G2 evidence method. Existing source runtime --offline/--no-agent/--no-webui and authenticated loopback remain required but do not prove isolation.

Pinned llama.cpp source MIT licence previously verified; archive has no separate notices. libomp140.x86_64.dll is a concrete OpenMP dependency of ggml-base.dll and CPU backends; exact binary provenance and applicable use/distribution terms not established by archive integrity or root MIT. Microsoft [OpenMP option documentation](https://learn.microsoft.com/en-us/cpp/build/reference/openmp-enable-openmp-2-0-support) warns of redistributability limits for experimental LLVM OpenMP DLLs; [VS redistribution terms](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution) and [VC runtime deployment](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files) require applicable licensed-use conditions. Do not infer that the exact DLL is covered or that its presence in a public release grants redistribution. Confirm exact upstream build toolchain and applicable licence/notice inventory before staging/use; distinguish internal evaluation and public distribution. One attempted upstream workflow path lookup returned 404; no exact release build-job/toolchain provenance confirmed. No new executable or third-party files acquired. Granite immutable pointer, exact size and model licence/NOTICE still unresolved. No request to install redist or modify owner system.

**Disposition:** archive identity and member inventory verified; actual input transport barrier removed via owner-provided exact copy. Runtime admissibility, dynamic dependency selection, OpenMP/CRT use rights and notices, exact Granite pointer and independent positive listener/owned-process settlement remain held. Existing Stage 1 and evaluator drafts unchanged. No retry, test execution or acceptance credit. Next material owner input: small official Granite LFS pointer/metadata containing exact revision, SHA256 and byte count, and exact model licence/NOTICE; do not request model binary or further archive upload merely for readiness. Separately reconcile known runtime rights and minimal approved member selection before any admitted evaluation proposal. D1/D2, R06 historical strict FAIL/writer UNKNOWN, G2 blocked, P4 14/20, source 15/17, C5 8/8, D0/2, all 103 consumed/disarmed grants and 52 existing unpublished references preserved. Installer frozen. Documentation-only live checkpoint, no workflow/source modifications or paid resources.
