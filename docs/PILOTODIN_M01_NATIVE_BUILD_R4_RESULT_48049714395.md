# M01 B2/B3 | R4 actual native build failure and targeted diagnosis

8 December 2026. [R4 binding](./PILOTODIN_M01_NATIVE_BUILD_R4_BINDING_2026-12-08.md) 8e3de13c581779006d968e1acb4d9d7d43815cfc. Development issued checkpoint c47217497cf434a06ffd8d9082d5699b93d40144, state 26267afd8a142a4c4a46f2391a0078a655c264d7, activation 521676dfb2a80e1d7b84a394e2f25b080efc15ae, tree a9533c10381d588e49e81aaf4086e35b449b0ecf, workflow 913b63440a5d58e56de96b1cbb1c228224a1c695, request 9391b1145094b4b930f0bf7421c270428edc71d4. [Run 48049714395](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/48049714395), job 147419957593, terminal FAILURE, step exit 1, zero artifacts. Actual emitted markers (not echoed script):

```text
2026-12-08T11:26:17.1682107Z M01_HOST {"docker":"29.7.2","image":"20261129.381.1","localDaemon":true,"platform":"windows|x86_64","edition":"Microsoft Windows Server 2022 Datacenter","activeWindowsLicenses":1,"build":"20348"}
2026-12-08T11:26:17.2352322Z M01_CACHED_IMAGE {"osVersion":"10.0.20348.5873","os":"windows","arch":"amd64","imageId":"sha256:c098b835fc159430a8f2c0bd2d7d5fe832b009a8695cfd8b23c34a2886c87a00","repoDigestMatch":true}
2026-12-08T11:26:21.6854389Z M01_HARNESS_FIXTURES {"fixtureOnly":true,"psVersion":"5.1.20348.5773","total":9,"passed":9}
2026-12-08T11:26:21.7580462Z M01_HOST_TOOLS {"tar":"tar.exe","curl":"curl.exe","scalar":true,"git":"git.exe"}
2026-12-08T11:26:23.2423208Z M01_ASSET {"bytes":190692164,"sha256":"89853ceeae5863c9e69b13576d0da910b586aff5b250a3a4c2951cd71b497158","name":"llvm"}
2026-12-08T11:26:28.7347575Z M01_ASSET {"bytes":50377806,"sha256":"cf35a516c4f5f4646b301e51c8e24b168cc012c3b1453b8f675303b54eb0ef45","name":"cmake"}
2026-12-08T11:26:30.8590160Z M01_ASSET {"bytes":291570,"sha256":"07fc8261b42b20e71d1720b39068c2e14ffcee6396b76fb7a795fb460b78dc65","name":"ninja"}
2026-12-08T11:26:37.2690512Z M01_SOURCE {"commit":"2924a0e26b10f75e3f970443d5fca204cea4cae1","changed":["ggml/src/ggml-backend-dl.cpp","ggml/src/ggml-backend-reg.cpp"],"overlay":"8905b1a233cbd01cd31bec30b39e67cc09c49a71","postimages":["8237806250c706db532171b97aa1f8882653d25f","b23a4481ffb197bf39e54f56250ba20c57428588"],"tree":"d3499e6b37c06b7ab0ec4dbf38dec1a9f20ac1d7"}
2026-12-08T11:26:37.2720820Z M01_NOTICE {"name":"LICENSE.TXT","sha256":"8d85c1057d742e597985c7d4e6320b015a9139385cff4cbae06ffc0ebe89afee"}
2026-12-08T11:26:37.2734757Z M01_NOTICE {"name":"COPYING","sha256":"99a69660981156c21336fdb5661f89341b013c94e4bf9e1c7467b4745718397f"}
2026-12-08T11:26:37.2748275Z M01_NOTICE {"name":"COPYING.MinGW-w64.txt","sha256":"f38e6194bd3bfa1b654f118e5acefe0aead437bbe669eee43957ccc65a7127f1"}
2026-12-08T11:26:37.2761907Z M01_NOTICE {"name":"COPYING.MinGW-w64-runtime.txt","sha256":"1db8da07b436c68833c0673ffee3d9fcb2526047f3820b81661865dfedc79a1f"}
2026-12-08T11:26:37.2775178Z M01_NOTICE {"name":"LICENSE","sha256":"94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d"}
2026-12-08T11:26:38.2213127Z M01_BUILD_CONTAINER_CONFIG {"network":true,"image":true,"mountCount":1,"mountExact":true,"isolation":true,"publishAll":false,"portCount":0}
2026-12-08T11:26:54.5644321Z M01_HARNESS_FIXTURES {"fixtureOnly":false,"psVersion":"5.1.20348.5773","total":9,"passed":9}
2026-12-08T11:26:58.4788648Z M01_BUILD_ISOLATION {"defaultRouteCount":0,"nonLoopbackAddressCount":0,"when":"before"}
2026-12-08T11:26:58.5949088Z M01_TOOL_ID {"sha256":"0fcadce961f1b35625191d82b3d9bd2199bebe8a3f7cff1fef1cae454a94c1ef","name":"cmake.exe"}
2026-12-08T11:26:58.5988380Z M01_TOOL_ID {"sha256":"e52a7ad9538d9618c67a0bd777964e2eec8a30f68b810a2f6adce1f2daf847b8","name":"ninja.exe"}
2026-12-08T11:26:58.6021202Z M01_TOOL_ID {"sha256":"52d71f40514a420c7f3aca15cd8ab9e3f61a31e7b942e82fcf0378fa1d3dea58","name":"x86_64-w64-mingw32-clang.exe"}
2026-12-08T11:26:58.6047286Z M01_TOOL_ID {"sha256":"52d71f40514a420c7f3aca15cd8ab9e3f61a31e7b942e82fcf0378fa1d3dea58","name":"x86_64-w64-mingw32-clang++.exe"}
2026-12-08T11:26:58.6102262Z M01_TOOL_ID {"sha256":"3a028a3b83c2f9bb52f5e7c5cbd4018e8c2abaf0e6bceef1af2a52c7f8e7f6c3","name":"llvm-readobj.exe"}
2026-12-08T11:26:58.8007964Z M01_NATIVE_EXIT {"exit":0,"stage":"tool_versions"}
2026-12-08T11:26:58.8397746Z M01_NATIVE_EXIT {"exit":0,"stage":"tool_versions"}
2026-12-08T11:26:58.8517778Z M01_NATIVE_EXIT {"exit":0,"stage":"tool_versions"}
2026-12-08T11:26:59.3516443Z M01_NATIVE_EXIT {"exit":0,"stage":"minimal_native_compile"}
2026-12-08T11:26:59.3776153Z M01_NATIVE_SMOKE {"sha256":"9e6f4b06ccc16da81fc44c66ff6cbdbbe558a00d961044f5e3a130370b1b96b9","expectedMatched":true,"exit":0}
2026-12-08T11:27:01.8939308Z M01_NATIVE_EXIT {"exit":0,"stage":"configure"}
2026-12-08T11:27:01.9767977Z M01_COMPILE_DATABASE {"reg":1,"invalidRows":0,"rawType":"System.Object[]","psVersion":"5.1.20348.5773","dl":1,"badDefinitions":0,"rows":199}
2026-12-08T11:27:01.9793414Z M01_BUILD_CONFIG {"requiredFlags":39,"cpu":"x86-64 generic","dynamicBackend":false,"openmp":false,"staticExecutableLink":true,"static":true,"patchedUnits":2}
2026-12-08T11:28:09.8583567Z M01_NATIVE_EXIT {"exit":1,"stage":"build_server"}
2026-12-08T11:28:11.2698741Z M01_BUILD_CONTAINER_EXIT {"status":"exited","network":"none","exit":1,"startExit":1}
2026-12-08T11:28:12.6311669Z M01_SETTLEMENT {"noArtifactUpload":true,"noPull":true,"remaining":0,"ownedScratchRemoved":true}
```

Actual decisive build evidence:
```text
2026-12-08T11:27:16.9360990Z [26/184] Building CXX object ggml/src/CMakeFiles/ggml.dir/ggml-backend-dl.cpp.obj
2026-12-08T11:27:17.9185772Z [27/184] Building CXX object ggml/src/CMakeFiles/ggml.dir/ggml-backend-reg.cpp.obj
2026-12-08T11:28:09.8314481Z FAILED: [code=1] vendor/cpp-httplib/CMakeFiles/cpp-httplib.dir/httplib.cpp.obj 
2026-12-08T11:28:09.8324443Z C:/m01/src/vendor/cpp-httplib/httplib.cpp:1164:3: error: unknown type name 'CREATEFILE2_EXTENDED_PARAMETERS'; did you mean 'COPYFILE2_EXTENDED_PARAMETERS'?
2026-12-08T11:28:09.8329546Z C:/m01/src/vendor/cpp-httplib/httplib.cpp:1166:10: error: no member named 'dwFileFlags' in 'COPYFILE2_EXTENDED_PARAMETERS'
2026-12-08T11:28:09.8331903Z C:/m01/src/vendor/cpp-httplib/httplib.cpp:1167:14: error: no member named 'CreateFile2' in the global namespace
2026-12-08T11:28:09.8334794Z C:/m01/src/vendor/cpp-httplib/httplib.cpp:1743:9: error: no member named 'CreateFile2' in the global namespace
2026-12-08T11:28:09.8507263Z [82/184] Linking CXX static library src\libllama.a
```

R4 harness correction verified: 9/9 host and 9/9 container fixtures on Windows PowerShell 5.1.20348.5773, 199 database rows, exactly one per patched source, zero invalid rows or bad definitions, all 39 required flags and explicit static executable link setting verified. Both patched files actually compiled, native smoke passed, last Ninja reported step 82/184 includes one failed task; libllama.a linked but no server executable, PE, runtime version, post-build offline observation or model. No inference of completion from step number. R3 count failure no longer reproduces with corrected enumeration; exact R3 array shape remains unknown. All three input archive identities and five notice hashes reproduced; pre-build isolation actual zero addresses/routes and network-none container exit observed. Settlement: owned scratch removed, zero owned containers, no pull/upload. Not full runtime/dependency rights closure or acceptance.

## New material cause and smallest corrective witness
The actual failing translation unit is vendor/cpp-httplib/httplib.cpp (4 compiler errors, not 4 independent defects): CreateFile2 and CREATEFILE2_EXTENDED_PARAMETERS unavailable. Exact upstream cpp-httplib v0.69.0 header blob 5be7a238388205cfcfe4e7a13f03028f406e2ab6 requires Windows 10 or later when _WIN32_WINNT is defined before header inclusion; implementation blob 50de2bacca906ece95693b507f8f8a6de884bd1d uses CreateFile2 at lines 1164–1167 and 1743. Exact selected LLVM-MinGW source build-mingw-w64.sh blob 0265567e25676d2fdeb1e803ce3c44a5a5302134 defaults DEFAULT_WIN32_WINNT=0x601 and passes --with-default-win32-winnt; build-all.sh 9294ed078eca14d1cc1b6fbecc2a3d185d30c113 forwards arguments. Exact selected MinGW source 44440eafbd82db5accf0d0adb7ae07caf405a816 fileapi.h blob a0763bfde34149d632d510b9ca43c2fcdc1a7329 gates both missing declarations at _WIN32_WINNT >= 0x0602; _mingw.h.in 22fdf6563a0f5c906946209170faffe17a1dbc45 substitutes the configured default; sdkddkver.h ee1ef33e2a45d756caca5c6790ac06aefc620234 defines Win10 0x0A00 and derives WINVER/NTDDI_VERSION. [Microsoft CreateFile2 documentation](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfile2) confirms the minimum macro 0x0602 and Server 2012/Windows 8 API. [Microsoft targeting guidance](https://learn.microsoft.com/en-us/windows/win32/desktop/WinProg/using-the-windows-headers) explains version macro selection. Actual R4 compile command lacks explicit target macro; recipe + declarations + error strongly support default target mismatch. Actual installed preprocessor macro value not measured before deletion; do not claim proven exact 0x0601 in actual archive.

Proposed R5 (not activated): set explicit _WIN32_WINNT=0x0A00 and WINVER=0x0A00 in both C and C++ flags, consistent with original Windows 11 target and upstream Windows 10 floor; no API replacement, no dependency/toolchain change, no weakened loader or OS security. Inspect preprocessor values after Windows headers with unchanged flags and corrected flags, compile/link/run a small representative CreateFile2 test inside actual network-none environment (e.g. open an owned scratch file, verify contents, close handle); preserve generic x64/static constraints. Configure only after this witness, emit actual target definitions for cpp-httplib and patched units; build failing cpp-httplib target first within same configured job, then remaining server targets, reusing objects. Review nearby Windows API target definitions/NTDDI selection before activation, keep actual PE imports and applicable target OS API availability as independent later evidence. If preflight contradicts hypothesis stop and capture exact values, no speculative full rebuild. This is a distinct new dependency/configuration finding, not repeating prior harness failure; previous corrective attempts retained, further action only with specific new evidence under AGME. No new activation on failure-check turn. Next checkpoint 02.1 exact eligible runtime artifact. Package 02/03 0/4 each (0%), M01 0/8, 1/12 passed, 0 exceptions, source 15/17 (88.2%), official 14/20 (70%), no newly earned/reopened check, maximum immediate official credit 0. M01 grant active unchanged. R0 standard public runner, no paid features or artifacts, billing uninspected. No owner access, product promotion or phase advance.
