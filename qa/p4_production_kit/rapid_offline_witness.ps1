param(
  [string]$OperationId = '',
  [string]$PeerHost = '',
  [int]$PeerPort = 53,
  [string]$KitDir = '',
  [string]$AuditPython = 'C:\Users\Lenovo\AppData\Local\Programs\Python\Python312\python.exe'
)
$ErrorActionPreference = 'Stop'

if ($PSVersionTable.PSVersion.Major -lt 7) {
  throw 'Run this script with PowerShell 7 (.pilotodin-local\p4-064-tools-20261229\pwsh\pwsh.exe).'
}
if (!$IsWindows -or ![Environment]::UserInteractive -or $env:GITHUB_ACTIONS) {
  throw 'OFFLINE_WITNESS_HOST_SCOPE'
}

$repo = Split-Path (Split-Path $PSScriptRoot)
$head = (& git -C $repo rev-parse HEAD)
if ($LASTEXITCODE -ne 0 -or $head -cnotmatch '^[a-f0-9]{40}$') { throw 'OFFLINE_WITNESS_HEAD' }
$dirty = @(& git -C $repo status --porcelain=v1 --untracked-files=no)
if ($LASTEXITCODE -ne 0 -or $dirty.Count) { throw 'OFFLINE_WITNESS_DIRTY_CHECKOUT' }

$stateText = & git -C $repo show "${head}:CONTINUATION_STATE.json"
if ($LASTEXITCODE -ne 0) { throw 'OFFLINE_WITNESS_STATE' }
$state = $stateText | ConvertFrom-Json -AsHashtable
$op = $state.operation
if (!$OperationId) { $OperationId = [string]$op.id }
if ($op.state -cne 'ISSUED' -or $op.id -cne $OperationId -or $OperationId -cnotmatch '^P4-09-OFFLINE-LOCAL-([0-9a-f]{8})$' -or !$op.local_09_offline) {
  throw 'OFFLINE_WITNESS_OPERATION_NOT_ISSUED'
}

$suffix = $Matches[1]
$localLeaf = 'p4-09-offline-' + $suffix
$scratch = Join-Path $repo (Join-Path '.pilotodin-local' $localLeaf)
$launch = Join-Path $scratch 'desktop-launch'
if (!$KitDir) { $KitDir = Join-Path $repo '.pilotodin-local\p4-064-local-20261239\desktop-launch' }
& git -C $repo check-ignore -q -- $scratch
if ($LASTEXITCODE -ne 0) { throw 'OFFLINE_WITNESS_SCRATCH_NOT_IGNORED' }
if (Test-Path -LiteralPath $scratch) { throw 'OFFLINE_WITNESS_SCRATCH_EXISTS' }

$running = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -imatch '^pilotodin-(desktop|engine|inference)\.exe$' })
if ($running.Count) { throw 'OFFLINE_WITNESS_PILOTODIN_RUNNING' }

$auditScript = Join-Path $PSScriptRoot 'rapid_quality_audit.py'
$boundaryScript = Join-Path $PSScriptRoot 'rapid_offline_boundary.py'
$smokeScript = Join-Path $PSScriptRoot 'rapid_desktop_smoke.ps1'
$tauriConf = Join-Path $repo 'frontend\src-tauri\tauri.conf.json'
$pinMap = $op.local_09_offline

$heldNative004 = '8301035de6e8a89ae383f401fdd5de3fa2bb1fc61e601cd4b1440d05b935f998'
function Assert-PinnedFile([string]$Path, [string]$ExpectedSha) {
  if (!$ExpectedSha -or $ExpectedSha -cnotmatch '^[0-9a-f]{64}$' -or $ExpectedSha -ceq $heldNative004) {
    throw 'OFFLINE_WITNESS_PIN_INVALID'
  }
  if (!(Test-Path -LiteralPath $Path -PathType Leaf)) { throw "OFFLINE_WITNESS_MISSING_FILE:$Path" }
  $actual = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($actual -cne $ExpectedSha) { throw "OFFLINE_WITNESS_HASH_MISMATCH:$Path" }
}

# Verify source kit + scripts before copying or backing up profile
Assert-PinnedFile (Join-Path $KitDir 'pilotodin-desktop.exe') $pinMap.desktopSha256
Assert-PinnedFile (Join-Path $KitDir 'pilotodin-engine.exe') $pinMap.engineSha256
Assert-PinnedFile (Join-Path $KitDir 'pilotodin-inference.exe') $pinMap.inferenceSha256
Assert-PinnedFile (Join-Path $KitDir 'models\model-manifest.json') $pinMap.modelManifestSha256
Assert-PinnedFile $AuditPython $pinMap.auditPythonSha256
Assert-PinnedFile $auditScript $pinMap.auditScriptSha256
Assert-PinnedFile $boundaryScript $pinMap.offlineBoundaryScriptSha256

$cspRaw = @(& $AuditPython -I -B $boundaryScript --verify-csp $tauriConf)
if ($LASTEXITCODE -ne 0 -or $cspRaw.Count -ne 1) { throw 'OFFLINE_WITNESS_CSP_FAILED' }
$cspData = $cspRaw[0] | ConvertFrom-Json -AsHashtable
if ($cspData.ok -ne $true) { throw 'OFFLINE_WITNESS_CSP_FAILED' }

$osMem = Get-CimInstance Win32_OperatingSystem
$freeGib = [Math]::Round($osMem.FreePhysicalMemory / 1MB, 2)
Write-Host ("FREE_RAM_GIB={0}" -f $freeGib)
if ($freeGib -lt 1.5) {
  Write-Host ("Note: Free RAM is {0} GiB; closing heavy browser/editor tabs is recommended before proceeding." -f $freeGib)
}

# Auto-detect active Wi-Fi default gateway / DNS private peer when omitted
if (!$PeerHost) {
  $route = Get-NetRoute -AddressFamily IPv4 | Where-Object { $_.DestinationPrefix -eq '0.0.0.0/0' } | Sort-Object RouteMetric | Select-Object -First 1
  if ($route -and $route.NextHop) { $PeerHost = [string]$route.NextHop }
}
if (!$PeerHost) { throw 'OFFLINE_WITNESS_PEER_REQUIRED' }
Write-Host ("CONTROLLED_PEER={0}:{1}" -f $PeerHost, $PeerPort)

# Stage 1: Online pre-positive check
$prePosRaw = @(& $AuditPython -I -B $boundaryScript --probe-peer $PeerHost $PeerPort --expect reachable)
if ($LASTEXITCODE -ne 0 -or $prePosRaw.Count -ne 1) { throw 'OFFLINE_WITNESS_PRE_POSITIVE_FAILED' }
$prePos = $prePosRaw[0] | ConvertFrom-Json -AsHashtable
if ($prePos.ok -ne $true -or $prePos.reachable -ne $true) { throw 'OFFLINE_WITNESS_PRE_POSITIVE_FAILED' }
Write-Host ("PRE_POSITIVE_PASS method={0} elapsed_ms={1}" -f $prePos.method, $prePos.elapsed_ms)

# Prepare scratch and reuse exact verified Wave 1 kit binaries (zero rebuilds)
New-Item -ItemType Directory -Path $launch -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $launch 'models') -Force | Out-Null
foreach ($rel in @('pilotodin-desktop.exe', 'pilotodin-engine.exe', 'pilotodin-inference.exe', 'models\model-manifest.json', 'models\qwen3-1.7b-q4_k_m.gguf')) {
  Copy-Item -LiteralPath (Join-Path $KitDir $rel) -Destination (Join-Path $launch $rel) -Force
}

$localProfile = Join-Path $env:LOCALAPPDATA 'com.pilotodin.studio'
$roamingProfile = Join-Path $env:APPDATA 'com.pilotodin.studio'
$localBackup = Join-Path $repo ('.pilotodin-local\' + $localLeaf + '-owner-profile-backup')
$roamingBackup = Join-Path $repo ('.pilotodin-local\' + $localLeaf + '-owner-roaming-backup')
if ((Test-Path -LiteralPath $localBackup) -or (Test-Path -LiteralPath $roamingBackup)) {
  throw 'OFFLINE_WITNESS_BACKUP_PATH_EXISTS'
}

$backedUpLocal = $false
$backedUpRoaming = $false
$smokeExit = -1
$offlineBefore = $null
$offlineAfter = $null
$smokeLog = Join-Path $scratch 'offline-witness-smoke.log'
$smokeLines = @()
$profileRestored = $false
$backupStillExists = $false
$remainingOwned = -1
$postPos = $null
$journeyPass = $false
$ipcNegPass = $false
$ipcNegChecks = 0
$socketsClean = $false
$settlementClean = $false
$ownerRestoreOk = $false

try {
  if (Test-Path -LiteralPath $localProfile) {
    Move-Item -LiteralPath $localProfile -Destination $localBackup
    $backedUpLocal = $true
  }
  if (Test-Path -LiteralPath $roamingProfile) {
    Move-Item -LiteralPath $roamingProfile -Destination $roamingBackup
    $backedUpRoaming = $true
  }

  Write-Host ''
  Write-Host '=== ATTENDED OFFLINE STEP ==='
  Write-Host 'Turn Airplane Mode ON (or disconnect Wi-Fi) now.'
  for ($try = 1; $try -le 5; $try++) {
    [void](Read-Host 'Press ENTER once the laptop is disconnected to start the offline witness')
    $offBeforeRaw = @(& $AuditPython -I -B $boundaryScript --verify-offline --peer ("{0}:{1}" -f $PeerHost, $PeerPort))
    $offBeforeExit = $LASTEXITCODE
    if ($offBeforeExit -eq 0 -and $offBeforeRaw.Count -eq 1) {
      $cand = $offBeforeRaw[0] | ConvertFrom-Json -AsHashtable
      if ($cand.ok -eq $true -and $cand.disconnected -eq $true) {
        $offlineBefore = $cand
        break
      }
    }
    if ($try -eq 5) {
      Write-Host ("Final offline check failed: {0}" -f ($offBeforeRaw -join ''))
      throw 'OFFLINE_WITNESS_HOST_NOT_DISCONNECTED_BEFORE'
    }
    Write-Host ("Still seeing active connectivity ({0}). Wait a few seconds after turning Airplane Mode ON, then try again ({1}/5)." -f ($offBeforeRaw -join ''), $try)
  }
  Write-Host ("OFFLINE_BEFORE_PASS error_code={0}" -f $offlineBefore.peer_probe.error_code)

  $exe = Join-Path $launch 'pilotodin-desktop.exe'
  & "$PSHOME\pwsh.exe" -NoProfile -NonInteractive -File $smokeScript `
    -Exe $exe -Scratch $scratch -UninstrumentedImport -FullQualityJourney -LocalWindows -OfflineMode `
    -AuditPython $AuditPython -AuditScript $auditScript -OfflineBoundaryScript $boundaryScript 2>&1 |
    Tee-Object -FilePath $smokeLog
  $smokeExit = $LASTEXITCODE
  if (Test-Path -LiteralPath $smokeLog) { $smokeLines = @(Get-Content -LiteralPath $smokeLog) }

  $offAfterRaw = @(& $AuditPython -I -B $boundaryScript --verify-offline --peer ("{0}:{1}" -f $PeerHost, $PeerPort))
  if ($LASTEXITCODE -ne 0 -or $offAfterRaw.Count -ne 1) { throw 'OFFLINE_WITNESS_HOST_NOT_DISCONNECTED_AFTER' }
  $offlineAfter = $offAfterRaw[0] | ConvertFrom-Json -AsHashtable
  if ($offlineAfter.ok -ne $true -or $offlineAfter.disconnected -ne $true) { throw 'OFFLINE_WITNESS_HOST_NOT_DISCONNECTED_AFTER' }
  Write-Host ("OFFLINE_AFTER_PASS error_code={0}" -f $offlineAfter.peer_probe.error_code)
}
finally {
  # Remove scratch synthetic profile created during offline witness and restore owner profile unconditionally
  foreach ($pair in @(@($localProfile, $localBackup, $backedUpLocal), @($roamingProfile, $roamingBackup, $backedUpRoaming))) {
    $prof = $pair[0]; $bak = $pair[1]; $didBak = $pair[2]
    if ($didBak) {
      if (Test-Path -LiteralPath $prof) { Remove-Item -LiteralPath $prof -Recurse -Force }
      Move-Item -LiteralPath $bak -Destination $prof
    }
  }
  $profileRestored = (!$backedUpLocal) -or (Test-Path -LiteralPath $localProfile)
  $backupStillExists = (Test-Path -LiteralPath $localBackup) -or (Test-Path -LiteralPath $roamingBackup)
  $remainingOwned = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -imatch '^pilotodin-(desktop|engine|inference)\.exe$' }).Count
  $ownerTopCount = if (Test-Path -LiteralPath $localProfile) { @(Get-ChildItem -LiteralPath $localProfile -Force).Count } else { 0 }
  Write-Host ("OWNER_PROFILE_RESTORED: exists={0}" -f $profileRestored)
  Write-Host ("BACKUP_STILL_EXISTS: {0}" -f $backupStillExists)
  Write-Host ("OWNER_TOP_LEVEL_COUNT: {0}" -f $ownerTopCount)
  Write-Host ("REMAINING_OWNED_COUNT: {0}" -f $remainingOwned)
}

$ownerRestoreOk = $profileRestored -and (!$backupStillExists)
$journeyPass = ($smokeExit -eq 0) -and
  ($smokeLines -match 'RAPID_SMOKE_PDP_FULL_JOURNEY_AUDIT_PASS version=3 exports=2').Count -ge 1 -and
  ($smokeLines -match 'RAPID_SMOKE_PDP_UNINSTRUMENTED_IMPORT_QUALITY_REOPEN_PASS').Count -ge 1
$ipcMatch = $smokeLines | Where-Object { $_ -match '^RAPID_OFFLINE_IPC_NEGATIVES_PASS port=[0-9]+ checks=([0-9]+)$' } | Select-Object -Last 1
if ($ipcMatch -and $ipcMatch -match 'checks=([0-9]+)') {
  $ipcNegChecks = [int]$Matches[1]
  $ipcNegPass = ($ipcNegChecks -ge 13)
}
$socketMatches = @($smokeLines | Where-Object { $_ -match '^RAPID_OFFLINE_SOCKETS_LOOPBACK_ONLY stage=.* nonLoopback=0$' })
$socketsClean = ($socketMatches.Count -ge 4)
$lifecycleMatches = @($smokeLines | Where-Object { $_ -match '^RAPID_SMOKE_PDP_OBSERVED_LIFECYCLE_PASS session=(admission|first|reopen) ' })
$settlementClean = ($lifecycleMatches.Count -eq 3) -and ($remainingOwned -eq 0)

Write-Host ''
Write-Host '=== RECONNECT STEP ==='
Write-Host 'Offline journey complete and owner profile restored.'
Write-Host 'Turn Airplane Mode OFF (reconnect Wi-Fi), wait a few seconds, then press ENTER.'
for ($try = 1; $try -le 5; $try++) {
  [void](Read-Host 'Press ENTER once reconnected to verify connectivity restored')
  $postPosRaw = @(& $AuditPython -I -B $boundaryScript --probe-peer $PeerHost $PeerPort --expect reachable)
  $postPosExit = $LASTEXITCODE
  if ($postPosExit -eq 0 -and $postPosRaw.Count -eq 1) {
    $candPost = $postPosRaw[0] | ConvertFrom-Json -AsHashtable
    if ($candPost.ok -eq $true -and $candPost.reachable -eq $true) {
      $postPos = $candPost
      break
    }
  }
  if ($try -eq 5) {
    Write-Host ("Final reconnect check failed: {0}" -f ($postPosRaw -join ''))
    throw 'OFFLINE_WITNESS_POST_POSITIVE_FAILED'
  }
  Write-Host ("Gateway not reachable yet ({0}). Wait a few seconds for Wi-Fi to reconnect, then try again ({1}/5)." -f ($postPosRaw -join ''), $try)
}
Write-Host ("POST_POSITIVE_PASS method={0} elapsed_ms={1}" -f $postPos.method, $postPos.elapsed_ms)

$receipt = [ordered]@{
  operation_id = $OperationId
  head = $head
  smoke_exit_code = $smokeExit
  gates = [ordered]@{
    csp_verified = [bool]$cspData.ok
    pre_positive = [bool]($prePos.ok -and $prePos.reachable)
    offline_before = [bool]($null -ne $offlineBefore -and $offlineBefore.ok -and $offlineBefore.disconnected)
    ipc_negatives = [bool]$ipcNegPass
    owned_sockets_clean = [bool]$socketsClean
    journey_pass = [bool]$journeyPass
    offline_after_journey = [bool]($null -ne $offlineAfter -and $offlineAfter.ok -and $offlineAfter.disconnected)
    settlement_clean = [bool]$settlementClean
    owner_profile_restored = [bool]$ownerRestoreOk
    post_positive = [bool]($postPos.ok -and $postPos.reachable)
  }
  pre_positive = $prePos
  offline_before = $offlineBefore
  ipc_negatives = [ordered]@{ ok = [bool]$ipcNegPass; checks = $ipcNegChecks }
  owned_sockets = [ordered]@{ loopback_only = [bool]$socketsClean; stage_count = $socketMatches.Count; non_loopback_endpoints = @() }
  offline_after_journey = $offlineAfter
  settlement = [ordered]@{ survivors = $(if ($settlementClean) { 0 } else { 1 }); remaining_owned_count = $remainingOwned; lifecycle_sessions = $lifecycleMatches.Count }
  owner_profile = [ordered]@{ restored = [bool]$profileRestored; backup_still_exists = [bool]$backupStillExists }
  post_positive = $postPos
}

$receiptPath = Join-Path $scratch 'offline-witness-receipt.json'
$receiptJson = $receipt | ConvertTo-Json -Depth 10
[IO.File]::WriteAllText($receiptPath, $receiptJson, [Text.UTF8Encoding]::new($false))
$evalRaw = @(& $AuditPython -I -B $boundaryScript --evaluate-receipt $receiptPath)
$evalExit = $LASTEXITCODE
$receiptSha = (Get-FileHash -LiteralPath $receiptPath -Algorithm SHA256).Hash.ToLowerInvariant()
[IO.File]::WriteAllText((Join-Path $scratch 'offline-witness-receipt.sha256'), ($receiptSha + "  offline-witness-receipt.json`n"), [Text.UTF8Encoding]::new($false))
Write-Host ("RECEIPT_PATH={0}" -f $receiptPath)
Write-Host ("RECEIPT_SHA256={0}" -f $receiptSha)
Write-Host ("EVAL_RESULT={0}" -f ($evalRaw -join ''))
if ($evalExit -ne 0) { throw 'OFFLINE_WITNESS_RECEIPT_FAILED' }
Write-Host 'RAPID_OFFLINE_WITNESS_PASS'
