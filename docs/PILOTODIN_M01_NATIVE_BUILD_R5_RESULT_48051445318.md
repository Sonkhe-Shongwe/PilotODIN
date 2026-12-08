# M01 B2/B3 | R5 actual isolated Windows runtime build PASS

8 December 2026. [R5 binding](./PILOTODIN_M01_NATIVE_BUILD_R5_BINDING_2026-12-08.md) 0c03bebd0cab6e9b8c76891845690d8f4e9f084f. Development issued checkpoint c2d1b7fdc428599298533d21d7d77c5113e50e75, state 871efb815ffd01ebf0619f097538114eac0efc35, activation f4c6cf90147941e5c85b5a635b8196aeb38ef79b, tree 7a6e8edc3590dcbcbacada128c14147f3db38376, workflow 144f9b0f495eff6cad211b1cf178fb7c39f6e2e9, request 2892eb9b06efff10c06d12d0754afa00f9799467. [Actual run 48051445318](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/48051445318), job 147425901361, provider SUCCESS, attempt 1, zero artifacts. Actual emitted markers, excluding echoed script:

```text
2026-12-08T11:37:03.0362314Z M01_HOST {"activeWindowsLicenses":1,"image":"20261129.381.1","edition":"Microsoft Windows Server 2022 Datacenter","platform":"windows|x86_64","build":"20348","docker":"29.7.2","localDaemon":true}
2026-12-08T11:37:03.0942638Z M01_CACHED_IMAGE {"imageId":"sha256:c098b835fc159430a8f2c0bd2d7d5fe832b009a8695cfd8b23c34a2886c87a00","osVersion":"10.0.20348.5873","repoDigestMatch":true,"arch":"amd64","os":"windows"}
2026-12-08T11:37:09.4225533Z M01_HARNESS_FIXTURES {"fixtureOnly":true,"psVersion":"5.1.20348.5773","total":9,"passed":9}
2026-12-08T11:37:09.5446500Z M01_HOST_TOOLS {"git":"git.exe","tar":"tar.exe","curl":"curl.exe","scalar":true}
2026-12-08T11:37:12.4337405Z M01_ASSET {"bytes":190692164,"name":"llvm","sha256":"89853ceeae5863c9e69b13576d0da910b586aff5b250a3a4c2951cd71b497158"}
2026-12-08T11:37:17.8744527Z M01_ASSET {"bytes":50377806,"name":"cmake","sha256":"cf35a516c4f5f4646b301e51c8e24b168cc012c3b1453b8f675303b54eb0ef45"}
2026-12-08T11:37:20.1224210Z M01_ASSET {"bytes":291570,"name":"ninja","sha256":"07fc8261b42b20e71d1720b39068c2e14ffcee6396b76fb7a795fb460b78dc65"}
2026-12-08T11:37:39.7389752Z M01_SOURCE {"postimages":["8237806250c706db532171b97aa1f8882653d25f","b23a4481ffb197bf39e54f56250ba20c57428588"],"tree":"d3499e6b37c06b7ab0ec4dbf38dec1a9f20ac1d7","commit":"2924a0e26b10f75e3f970443d5fca204cea4cae1","overlay":"8905b1a233cbd01cd31bec30b39e67cc09c49a71","changed":["ggml/src/ggml-backend-dl.cpp","ggml/src/ggml-backend-reg.cpp"]}
2026-12-08T11:37:39.7404915Z M01_NOTICE {"sha256":"8d85c1057d742e597985c7d4e6320b015a9139385cff4cbae06ffc0ebe89afee","name":"LICENSE.TXT"}
2026-12-08T11:37:39.7416473Z M01_NOTICE {"sha256":"99a69660981156c21336fdb5661f89341b013c94e4bf9e1c7467b4745718397f","name":"COPYING"}
2026-12-08T11:37:39.7426113Z M01_NOTICE {"sha256":"f38e6194bd3bfa1b654f118e5acefe0aead437bbe669eee43957ccc65a7127f1","name":"COPYING.MinGW-w64.txt"}
2026-12-08T11:37:39.7438589Z M01_NOTICE {"sha256":"1db8da07b436c68833c0673ffee3d9fcb2526047f3820b81661865dfedc79a1f","name":"COPYING.MinGW-w64-runtime.txt"}
2026-12-08T11:37:39.7449518Z M01_NOTICE {"sha256":"94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d","name":"LICENSE"}
2026-12-08T11:37:40.6756679Z M01_BUILD_CONTAINER_CONFIG {"image":true,"portCount":0,"mountCount":1,"publishAll":false,"mountExact":true,"network":true,"isolation":true}
2026-12-08T11:37:54.4255070Z M01_HARNESS_FIXTURES {"fixtureOnly":false,"psVersion":"5.1.20348.5773","total":9,"passed":9}
2026-12-08T11:37:58.6529461Z M01_BUILD_ISOLATION {"defaultRouteCount":0,"nonLoopbackAddressCount":0,"when":"before"}
2026-12-08T11:37:58.7369753Z M01_TOOL_ID {"sha256":"0fcadce961f1b35625191d82b3d9bd2199bebe8a3f7cff1fef1cae454a94c1ef","name":"cmake.exe"}
2026-12-08T11:37:58.7398803Z M01_TOOL_ID {"sha256":"e52a7ad9538d9618c67a0bd777964e2eec8a30f68b810a2f6adce1f2daf847b8","name":"ninja.exe"}
2026-12-08T11:37:58.7419549Z M01_TOOL_ID {"sha256":"52d71f40514a420c7f3aca15cd8ab9e3f61a31e7b942e82fcf0378fa1d3dea58","name":"x86_64-w64-mingw32-clang.exe"}
2026-12-08T11:37:58.7438709Z M01_TOOL_ID {"sha256":"52d71f40514a420c7f3aca15cd8ab9e3f61a31e7b942e82fcf0378fa1d3dea58","name":"x86_64-w64-mingw32-clang++.exe"}
2026-12-08T11:37:58.7476945Z M01_TOOL_ID {"sha256":"3a028a3b83c2f9bb52f5e7c5cbd4018e8c2abaf0e6bceef1af2a52c7f8e7f6c3","name":"llvm-readobj.exe"}
2026-12-08T11:37:58.9142322Z M01_NATIVE_EXIT {"exit":0,"stage":"tool_versions"}
2026-12-08T11:37:58.9449652Z M01_NATIVE_EXIT {"exit":0,"stage":"tool_versions"}
2026-12-08T11:37:58.9526893Z M01_NATIVE_EXIT {"exit":0,"stage":"tool_versions"}
2026-12-08T11:37:59.3230311Z M01_NATIVE_EXIT {"exit":0,"stage":"minimal_native_compile"}
2026-12-08T11:37:59.3423840Z M01_NATIVE_SMOKE {"sha256":"52fa35e6b4d18587143f8e532b8157eca89581725c9fddc79efa2476066e1549","expectedMatched":true,"exit":0}
2026-12-08T11:37:59.6284551Z M01_WINDOWS_API_MACROS {"ntddi":"NTDDI_VERSION_FROM_WIN32_WINNT(_WIN32_WINNT)","win32":"0x601","winver":"_WIN32_WINNT","mode":"default","exit":0}
2026-12-08T11:37:59.9112766Z M01_WINDOWS_API_MACROS {"ntddi":"WDK_NTDDI_VERSION","win32":"0x0A00","winver":"0x0A00","mode":"explicit","exit":0}
2026-12-08T11:38:00.3946621Z M01_NATIVE_EXIT {"exit":0,"stage":"windows_api_compile"}
2026-12-08T11:38:00.4118373Z M01_WINDOWS_API_WITNESS {"sha256":"1e9b83d9697084d022105f0af6f6a9b0313d39ee65002c1798adbca3efe2df5f","expectedMatched":true,"exit":0}
2026-12-08T11:38:02.3311734Z M01_NATIVE_EXIT {"exit":0,"stage":"configure"}
2026-12-08T11:38:02.3725125Z M01_COMPILE_DATABASE {"reg":1,"invalidRows":0,"rawType":"System.Object[]","psVersion":"5.1.20348.5773","dl":1,"badDefinitions":0,"rows":199}
2026-12-08T11:38:02.3742687Z M01_BUILD_CONFIG {"requiredFlags":39,"cpu":"x86-64 generic","dynamicBackend":false,"openmp":false,"staticExecutableLink":true,"static":true,"patchedUnits":2}
2026-12-08T11:38:02.3875350Z M01_WINDOWS_API_UNIT {"targetFlags":true,"unit":"ggml/src/ggml-backend-dl.cpp"}
2026-12-08T11:38:02.3887574Z M01_WINDOWS_API_UNIT {"targetFlags":true,"unit":"ggml/src/ggml-backend-reg.cpp"}
2026-12-08T11:38:02.4457587Z M01_WINDOWS_API_UNIT {"targetFlags":true,"unit":"vendor/cpp-httplib/httplib.cpp"}
2026-12-08T11:38:02.4615807Z M01_WINDOWS_API_CONFIG {"hits":{"ggml/src/ggml-backend-reg.cpp":1,"ggml/src/ggml-backend-dl.cpp":1,"vendor/cpp-httplib/httplib.cpp":1},"badTarget":0}
2026-12-08T11:38:11.4924285Z M01_NATIVE_EXIT {"exit":0,"stage":"build_cpp_httplib_first"}
2026-12-08T11:38:11.4982865Z M01_CPPHTTPLIB_FIRST_PASS {"elapsedSeconds":9.03,"compiled":true}
2026-12-08T11:41:11.4365823Z M01_NATIVE_EXIT {"exit":0,"stage":"build_server"}
2026-12-08T11:41:11.4925209Z M01_RUNTIME_PE {"imports":["advapi32.dll","api-ms-win-crt-convert-l1-1-0.dll","api-ms-win-crt-environment-l1-1-0.dll","api-ms-win-crt-filesystem-l1-1-0.dll","api-ms-win-crt-heap-l1-1-0.dll","api-ms-win-crt-locale-l1-1-0.dll","api-ms-win-crt-math-l1-1-0.dll","api-ms-win-crt-multibyte-l1-1-0.dll","api-ms-win-crt-private-l1-1-0.dll","api-ms-win-crt-runtime-l1-1-0.dll","api-ms-win-crt-stdio-l1-1-0.dll","api-ms-win-crt-string-l1-1-0.dll","api-ms-win-crt-time-l1-1-0.dll","api-ms-win-crt-utility-l1-1-0.dll","kernel32.dll","ws2_32.dll"],"compileSeconds":188.97,"sha256":"1d6033d4fdb5087640bc3e0fbff91f9396e3359866960e0c3010ca8758a11cea","bytes":18662400,"machine":"AMD64"}
2026-12-08T11:41:11.4930547Z M01_PE_IMPORT_DISPOSITION {"importCount":16,"unexpected":[]}
2026-12-08T11:41:11.5831871Z M01_NATIVE_EXIT {"exit":0,"stage":"version_no_model"}
2026-12-08T11:41:11.6573416Z M01_BUILD_ISOLATION {"defaultRouteCount":0,"nonLoopbackAddressCount":0,"when":"after"}
2026-12-08T11:41:11.6582212Z M01_BUILD_SCOPED_PASS {"peInspected":true,"scope":"disposable isolated compile and version only","noModel":true,"serverBuilt":true}
2026-12-08T11:41:13.1692324Z M01_BUILD_CONTAINER_EXIT {"exit":0,"network":"none","startExit":0,"status":"exited"}
2026-12-08T11:41:13.1901542Z M01_HOST_OUTPUT {"bytes":18662400,"retainedOutsideRunner":false,"sha256":"1d6033d4fdb5087640bc3e0fbff91f9396e3359866960e0c3010ca8758a11cea"}
2026-12-08T11:41:14.8110272Z M01_SETTLEMENT {"noPull":true,"remaining":0,"ownedScratchRemoved":true,"noArtifactUpload":true}
2026-12-08T11:41:14.8113071Z M01_NATIVE_BUILD_SCOPED_PASS
2026-12-08T11:41:11.4308665Z [182/182] Linking CXX executable bin\llama-server.exe
2026-12-08T11:41:11.5808992Z version: 1.1.0-dev (build 12864, commit 2924a0e26b10f75e3f970443d5fca204cea4cae1)
2026-12-08T11:41:11.5809380Z built with Clang 23.1.7 for Windows AMD64
```

## Disposition and earned checkpoint
R4 Windows API mismatch confirmed in actual selected toolchain: default 0x601, explicit _WIN32_WINNT and WINVER 0x0A00, static CreateFile2 compile/link/run with independent exact file-read oracle PASS. Corrected three exact translation units, cpp-httplib first PASS in 9.03 seconds, full remaining 182/182 Ninja steps exit 0. Combined compile duration 188.97 seconds. 18/18 host/container harness fixtures, 199 compile database rows, exact two patched units, 39/39 original cache flags, global static executable linking. Exact llama.cpp source and actual applied overlay, three archive hashes and five notice hashes retained; output 18,662,400 bytes PE AMD64 SHA256 1d6033d4fdb5087640bc3e0fbff91f9396e3359866960e0c3010ca8758a11cea, independently matching host-side fingerprint while exact owned file existed. Version 1.1.0-dev build 12864 commit 2924a0e26b10f75e3f970443d5fca204cea4cae1, Clang 23.1.7 Windows AMD64; actual no-model exit 0. Static third-party linking with Windows system/UCRT dynamic imports, not a completely DLL-free executable. All 16 direct import names recorded; no prohibited named dynamic third-party runtime detected; this is NOT full transitive/loaded-module or redistribution closure. Network-none actual container, zero nonloopback addresses/default routes before and after, actual child/host success, verified removal. 

Fixed register 02.1 exact eligible runtime source/build and artifact identity with compatible CPU/profile: **PASS at hosted build/identity scope**. Actual native x64 generic CPU build and actual version execution, matching inner/host artifact hash and witnessed owned temporary custody satisfy this reporting predicate, with original Windows 11 physical target untested. No persistent binary: intentionally deleted, no upload; later actual runtime use requires freshly identified eligible output and exact custody. This does not establish reproducible byte-for-byte output, distribution, physical 8 GB performance or full runtime qualification. If a later build differs, bind and independently qualify its actual identity; reopen 02.1 if this predicate is invalidated, no assumption of identical bytes. No new requirement or changed criterion; 02.2 full applicable redistribution/dependency/CRT/notices, 02.3 constrained loader/operation-time modules/trust/offline, 02.4 actual scoped admission/lifecycle/settlement remain open. 03 all open; no model loaded. 

Next action 02.2: consolidate actual static link dependency/notice closure (including compiler runtime libraries, vendor libraries and system UCRT/API-set resolution; no MSVC debug nonredist), exact same-job output custody and minimal loader planning; carry forward successful build recipe and fingerprints, no standalone duplicate compile solely for a green result. A later authorised fresh build should combine eligible output identity, actual linkage/notice evidence and scoped lifecycle qualification where compatible, with separate 02.2/02.3/02.4 attribution and no model before runtime admission. No artifact upload, owner access, paid features or integration; standard public runner R0 by construction, account-wide billing uninspected. Active M01 grant preserved. Package 02 0/4 -> 1/4 (25%), newly earned 02.1 only; 03 0/4; M01 0/8 -> 1/8 (12.5%); 1/12 packages passed, zero exceptions; official 14/20 (70%) delta 0, source 15/17 (88.2%) delta 0. Max immediate formal credit 0. Product unchanged, 136 detached refs retained. R5 terminal reconciled, no replay.
