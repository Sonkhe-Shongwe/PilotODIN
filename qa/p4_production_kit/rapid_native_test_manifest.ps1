param(
    [Parameter(Mandatory=$true)][string]$Root,
    [Parameter(Mandatory=$true)][string]$Original
)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$false
if($env:GITHUB_ACTIONS -cne 'true' -or $env:GITHUB_RUN_ATTEMPT -cne '1' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:GITHUB_REPOSITORY -cne 'Sonkhe-Shongwe/PilotODIN' -or $env:GITHUB_REF -cne 'refs/heads/qa/standing-hosted-engineering'){throw 'HOST_SCOPE'}
$root=(Get-Item -LiteralPath $Root -ErrorAction Stop).FullName
if($root -cne (Join-Path $env:RUNNER_TEMP 'P4-D1-STATIC-ASSEMBLY-01-binding')){throw 'TEST_ROOT_SCOPE'}
$original=(Get-Item -LiteralPath $Original -ErrorAction Stop).FullName
if (-not $original.StartsWith((Join-Path $root 'cargo-target') + '\', [StringComparison]::OrdinalIgnoreCase) -or [IO.Path]::GetExtension($original) -ne '.exe' -or [IO.Path]::GetFileName($original) -cnotmatch '^pilotodin_desktop-[a-f0-9]+\.exe$') { throw 'Unexpected fixture executable' }
foreach($file in @('original.manifest','fixture-v6.manifest','verified.manifest','test-temp')){
    if(Test-Path -LiteralPath (Join-Path $root $file)){throw 'TEST_SCRATCH_EXISTS'}
}
$originalHash = (Get-FileHash -LiteralPath $original -Algorithm SHA256).Hash
$copy = Join-Path (Split-Path -Parent $original) 'pilotodin_pdp_native_test_manifest.exe'
if (Test-Path -LiteralPath $copy) { throw 'Existing fixture copy refused' }
Copy-Item -LiteralPath $original -Destination $copy
$sdk = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits/10/bin'
$mtTools = @(Get-ChildItem -LiteralPath $sdk -Directory | Where-Object { $_.Name -match '^10\.\d+\.\d+\.\d+$' -and (Test-Path -LiteralPath (Join-Path $_.FullName 'x64/mt.exe')) } | Sort-Object { [version]$_.Name } -Descending)
if ($mtTools.Count -eq 0) { throw 'Hosted Windows SDK manifest tool unavailable' }
$mt = Join-Path $mtTools[0].FullName 'x64/mt.exe'
$before = Join-Path $root 'original.manifest'
$extract = @(& $mt -nologo "-inputresource:$original;#1" "-out:$before" 2>&1)
$extractCode = $LASTEXITCODE
$ns = 'urn:schemas-microsoft-com:asm.v1'
$dependency = '<dependency xmlns="urn:schemas-microsoft-com:asm.v1"><dependentAssembly><assemblyIdentity type="win32" name="Microsoft.Windows.Common-Controls" version="6.0.0.0" processorArchitecture="amd64" publicKeyToken="6595b64144ccf1df" language="*" /></dependentAssembly></dependency>'
if ($extractCode -eq 0) {
  [xml]$manifest = Get-Content -LiteralPath $before -Raw
  if ($manifest.DocumentElement.LocalName -ne 'assembly' -or $manifest.DocumentElement.NamespaceURI -ne $ns -or $manifest.DocumentType) { throw 'Unexpected original manifest' }
  if (@($manifest.SelectNodes("//*[local-name()='assemblyIdentity' and @name='Microsoft.Windows.Common-Controls']")).Count -ne 0) { throw 'Common Controls dependency already declared; hypothesis requires review' }
  foreach ($level in $manifest.SelectNodes("//*[local-name()='requestedExecutionLevel']")) {
    if ($level.level -ne 'asInvoker' -or $level.uiAccess -eq 'true') { throw 'Unexpected original privilege request' }
  }
  Write-Host 'FIXTURE-ORIGINAL-MANIFEST-PRESENT; no Common Controls dependency'
} else {
  $detail = (($extract | Out-String) -replace '\s+', ' ').Trim()
  if ($extractCode -eq 0 -or $detail -notmatch '(?i)\bgeneral error c101008c:\s*Failed to read the manifest from the resource of file\b' -or $detail -notmatch '(?i)\bThe specified (?:image file did not contain a resource section|resource (?:type|name|language ID) cannot be found in the image file)\.' -or (Test-Path -LiteralPath $before)) { throw "Cannot establish original manifest absence: $detail" }
  [xml]$manifest = '<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0"><assemblyIdentity type="win32" name="PilotODIN.PdpNativeTestFixture" version="1.0.0.0" processorArchitecture="amd64"/><trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges><requestedExecutionLevel level="asInvoker" uiAccess="false"/></requestedPrivileges></security></trustInfo></assembly>'
  Write-Host 'FIXTURE-ORIGINAL-MANIFEST-ABSENT'
}
[xml]$depDoc = $dependency
$null = $manifest.DocumentElement.AppendChild($manifest.ImportNode($depDoc.DocumentElement,$true))
$merged = Join-Path $root 'fixture-v6.manifest'
$manifest.Save($merged)
& $mt -nologo -manifest $merged "-outputresource:$copy;#1"
if ($LASTEXITCODE -ne 0) { throw 'Fixture manifest embedding failed' }
$verified = Join-Path $root 'verified.manifest'
& $mt -nologo "-inputresource:$copy;#1" "-out:$verified"
if ($LASTEXITCODE -ne 0) { throw 'Fixture manifest extraction failed' }
[xml]$actual = Get-Content -LiteralPath $verified -Raw
$controls = @($actual.SelectNodes("//*[local-name()='dependency']/*[local-name()='dependentAssembly']/*[local-name()='assemblyIdentity' and @name='Microsoft.Windows.Common-Controls']"))
if ($controls.Count -ne 1 -or $controls[0].version -ne '6.0.0.0' -or $controls[0].processorArchitecture -ne 'amd64' -or $controls[0].publicKeyToken -ne '6595b64144ccf1df' -or $controls[0].type -ne 'win32' -or $controls[0].language -ne '*') { throw 'Fixture Common Controls identity mismatch' }
foreach ($level in $actual.SelectNodes("//*[local-name()='requestedExecutionLevel']")) {
  if ($level.level -ne 'asInvoker' -or $level.uiAccess -eq 'true') { throw 'Unexpected fixture privilege request' }
}
if ((Get-FileHash -LiteralPath $original -Algorithm SHA256).Hash -ne $originalHash) { throw 'Original generated executable changed' }
Write-Host "C1-FIXTURE-MANIFEST-V6-VERIFIED; original $originalHash; copy $((Get-FileHash -LiteralPath $copy -Algorithm SHA256).Hash)"
$testTemp=Join-Path $root 'test-temp'
New-Item -ItemType Directory -Path $testTemp | Out-Null
$env:TEMP=$testTemp
$env:TMP=$testTemp
$env:PATH="$env:SystemRoot\System32;$env:SystemRoot"
foreach($module in @('dataset_file::tests','report_file::tests','desktop_profile::tests')){
  $output=@(& $copy $module --test-threads=1 2>&1)
  $exit=$LASTEXITCODE
  $output | ForEach-Object { Write-Output $_ }
  if($exit -ne 0){throw "PDP_NATIVE_TEST_FAILED $module $exit"}
  $matches=[regex]::Matches(($output | Out-String),'test result: ok\. (\d+) passed; 0 failed; (\d+) ignored; (\d+) measured; (\d+) filtered out')
  if($matches.Count -ne 1 -or [int]$matches[0].Groups[1].Value -lt 1 -or [int]$matches[0].Groups[3].Value -ne 0){throw 'PDP_TEST_COUNT'}
  $expectedIgnored=if($module -eq 'dataset_file::tests'){1}else{0}
  if([int]$matches[0].Groups[2].Value -ne $expectedIgnored){throw 'PDP_TEST_IGNORED_SCOPE'}
  Write-Output ("PDP_AFFECTED_NATIVE_TEST_PASS "+$module+" passed="+$matches[0].Groups[1].Value+" ignored="+$matches[0].Groups[2].Value)
}
if((Get-FileHash -LiteralPath $original -Algorithm SHA256).Hash -ne $originalHash){throw 'Original generated executable changed'}
if(@(Get-ChildItem -LiteralPath $testTemp -Force).Count -ne 0){throw 'Synthetic temp not empty; retain for provider disposal'}
Write-Output 'PDP_NATIVE_TEST_MANIFEST_TERMINAL_PASS; three ordinary module filters; no ignored test execution or application launch'
