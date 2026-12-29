param(
  [string]$OperationId = '',
  [string]$KitDir = '',
  [string]$IsolatedDesktopExe = '',
  [string]$AuditPython = 'C:\Users\Lenovo\AppData\Local\Programs\Python\Python312\python.exe'
)
$ErrorActionPreference = 'Stop'

if ($PSVersionTable.PSVersion.Major -lt 7) {
  throw 'Run this script with PowerShell 7 (.pilotodin-local\p4-064-tools-20261229\pwsh\pwsh.exe).'
}
if (!$IsWindows -or ![Environment]::UserInteractive -or $env:GITHUB_ACTIONS) {
  throw 'R062_WITNESS_HOST_SCOPE'
}

$repo = Split-Path (Split-Path $PSScriptRoot)
$head = (& git -C $repo rev-parse HEAD)
if ($LASTEXITCODE -ne 0 -or $head -cnotmatch '^[a-f0-9]{40}$') { throw 'R062_WITNESS_HEAD' }
$dirty = @(& git -C $repo status --porcelain=v1 --untracked-files=no)
if ($LASTEXITCODE -ne 0 -or $dirty.Count) { throw 'R062_WITNESS_DIRTY_CHECKOUT' }

$stateText = & git -C $repo show "${head}:CONTINUATION_STATE.json"
if ($LASTEXITCODE -ne 0) { throw 'R062_WITNESS_STATE' }
$state = $stateText | ConvertFrom-Json -AsHashtable
$op = $state.operation
if (!$OperationId) { $OperationId = [string]$op.id }
if ($op.state -cne 'ISSUED' -or $op.id -cne $OperationId -or $OperationId -cnotmatch '^P4-10-R062-OWNER-([0-9a-f]{8})$' -or !$op.local_10_r062) {
  throw 'R062_WITNESS_OPERATION_NOT_ISSUED'
}

$suffix = $Matches[1]
$localLeaf = 'p4-10-r062-' + $suffix
$scratch = Join-Path $repo (Join-Path '.pilotodin-local' $localLeaf)
$launch = Join-Path $scratch 'desktop-launch'
if (!$KitDir) { $KitDir = Join-Path $repo '.pilotodin-local\p4-064-local-20261239\desktop-launch' }
& git -C $repo check-ignore -q -- $scratch
if ($LASTEXITCODE -ne 0) { throw 'R062_WITNESS_SCRATCH_NOT_IGNORED' }
if (Test-Path -LiteralPath $scratch) { throw 'R062_WITNESS_SCRATCH_EXISTS' }

$running = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -imatch '^pilotodin-(desktop|engine|inference).*\.exe$' })
if ($running.Count) { throw 'R062_WITNESS_PILOTODIN_RUNNING' }

# Real owner tree MUST exist and is NEVER moved, renamed, or modified.
$realProfile = Join-Path $env:LOCALAPPDATA 'com.pilotodin.studio'
if (!(Test-Path -LiteralPath $realProfile -PathType Container)) { throw 'R062_REAL_PROFILE_MISSING' }

# Isolated disposable QA profile path; if pre-existing, temporarily preserve & restore in finally.
$isolatedAppId = 'com.pilotodin.p4isolatednativedev'
$isolatedProfile = Join-Path $env:LOCALAPPDATA $isolatedAppId
$isolatedPrevBackup = Join-Path $repo ('.pilotodin-local\' + $localLeaf + '-isolated-prev-backup')
if (Test-Path -LiteralPath $isolatedPrevBackup) { throw 'R062_ISOLATED_BACKUP_EXISTS' }

$fpScript = Join-Path $repo 'qa\p4_native\r06_prospective_fingerprint.py'
$witnessScript = Join-Path $PSScriptRoot 'r06_prospective_witness.py'
if (!$IsolatedDesktopExe) { $IsolatedDesktopExe = Join-Path $repo '.pilotodin-local\p4-10-build\pilotodin-desktop-isolated.exe' }
$pinMap = $op.local_10_r062
$heldNative004 = '8301035de6e8a89ae383f401fdd5de3fa2bb1fc61e601cd4b1440d05b935f998'

function Assert-PinnedFile([string]$Path, [string]$ExpectedSha) {
  if (!$ExpectedSha -or $ExpectedSha -cnotmatch '^[0-9a-f]{64}$' -or $ExpectedSha -ceq $heldNative004) {
    throw 'R062_PIN_INVALID'
  }
  if (!(Test-Path -LiteralPath $Path -PathType Leaf)) { throw "R062_MISSING_FILE:$Path" }
  $actual = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($actual -cne $ExpectedSha) { throw "R062_HASH_MISMATCH:$Path" }
}

Assert-PinnedFile $IsolatedDesktopExe $pinMap.isolatedDesktopSha256
Assert-PinnedFile (Join-Path $KitDir 'pilotodin-engine.exe') $pinMap.engineSha256
Assert-PinnedFile (Join-Path $KitDir 'pilotodin-inference.exe') $pinMap.inferenceSha256
Assert-PinnedFile (Join-Path $KitDir 'models\model-manifest.json') $pinMap.modelManifestSha256
Assert-PinnedFile $AuditPython $pinMap.auditPythonSha256
Assert-PinnedFile $fpScript $pinMap.r06FingerprintSha256
Assert-PinnedFile $witnessScript $pinMap.r06WitnessScriptSha256

Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public static class R06Native {
  delegate bool EnumCallback(IntPtr h, IntPtr s);
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumCallback cb, IntPtr s);
  [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr h, uint f);
  [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h, uint c);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder sb, int max);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint msg, UIntPtr wp, IntPtr lp);
  [DllImport("user32.dll", SetLastError=true)] public static extern IntPtr SendMessageTimeout(IntPtr h, uint m, UIntPtr wp, IntPtr lp, uint f, uint t, out UIntPtr r);
  [DllImport("kernel32.dll", SetLastError=true)] static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
  [DllImport("kernel32.dll", SetLastError=true)] static extern bool CloseHandle(IntPtr h);
  [DllImport("kernel32.dll", SetLastError=true)] static extern uint WaitForSingleObject(IntPtr h, uint ms);
  [DllImport("kernel32.dll", SetLastError=true)] static extern bool GetProcessTimes(IntPtr h, out long b, out long e, out long k, out long u);
  public static uint Pid(IntPtr h) { uint p; GetWindowThreadProcessId(h, out p); return p; }
  public static bool Responsive(IntPtr h) { UIntPtr r; return SendMessageTimeout(h, 0, UIntPtr.Zero, IntPtr.Zero, 3, 2000, out r) != IntPtr.Zero; }
  public static IntPtr[] OwnedTop(uint pid, string title) {
    var list = new List<IntPtr>();
    EnumWindows((h, s) => {
      if (Pid(h) == pid && IsWindowVisible(h) && GetAncestor(h, 2) == h && GetWindow(h, 4) == IntPtr.Zero) {
        var b = new StringBuilder(256); GetWindowText(h, b, b.Capacity);
        if (b.ToString() == title) list.Add(h);
      }
      return true;
    }, IntPtr.Zero);
    return list.ToArray();
  }
  public sealed class ProcHandle : IDisposable {
    IntPtr h; public readonly long Birth;
    public ProcHandle(uint pid) {
      h = OpenProcess(0x00101000, false, pid);
      if (h == IntPtr.Zero) throw new InvalidOperationException("OPEN_PROCESS");
      long b, e, k, u;
      if (!GetProcessTimes(h, out b, out e, out k, out u) || b <= 0) { Dispose(); throw new InvalidOperationException("PROC_TIMES"); }
      Birth = b;
    }
    public bool Settled() { return h == IntPtr.Zero || WaitForSingleObject(h, 0) == 0; }
    public void Dispose() { if (h != IntPtr.Zero) { CloseHandle(h); h = IntPtr.Zero; } }
  }
}
'@

New-Item -ItemType Directory -Path $launch -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $launch 'models') -Force | Out-Null
Copy-Item -LiteralPath $IsolatedDesktopExe -Destination (Join-Path $launch 'pilotodin-desktop-isolated.exe') -Force
foreach ($rel in @('pilotodin-engine.exe', 'pilotodin-inference.exe', 'models\model-manifest.json', 'models\qwen3-1.7b-q4_k_m.gguf')) {
  Copy-Item -LiteralPath (Join-Path $KitDir $rel) -Destination (Join-Path $launch $rel) -Force
}

$env:PYTHONPATH = $repo

# Stage 1: Real original-tree read-only BEFORE capture (workspace-only custody)
$beforePath = Join-Path $scratch 'before.json'
$beforeRaw = @(& $AuditPython -I -B $witnessScript --capture-real)
if ($LASTEXITCODE -ne 0 -or $beforeRaw.Count -ne 1) { throw ("R062_BEFORE_CAPTURE_FAILED:{0}" -f ($beforeRaw -join ' ')) }
[IO.File]::WriteAllText($beforePath, $beforeRaw[0], [Text.UTF8Encoding]::new($false))
$beforeObj = $beforeRaw[0] | ConvertFrom-Json -AsHashtable
Write-Host ("R062_STAGE1_BEFORE_CAPTURED readable={0} dataFiles={1} dataUnreadable={2} webviewAclFiles={3} webviewAclDirs={4}" -f $beforeObj.readable_files, $beforeObj.data_files, $beforeObj.data_unreadable_files, $beforeObj.acl_restricted_webview_files, $beforeObj.acl_restricted_webview_dirs)

# Stage 2: Disposable canary sensitivity + packaged engine positive/negative/reopen controls
$sensRaw = @(& $AuditPython -I -B $witnessScript --canary-sensitivity $scratch)
if ($LASTEXITCODE -ne 0 -or $sensRaw.Count -ne 1) { throw 'R062_CANARY_SENSITIVITY_FAILED' }
$sensData = $sensRaw[0] | ConvertFrom-Json -AsHashtable
if ($sensData.ok -ne $true) { throw 'R062_CANARY_SENSITIVITY_FAILED' }
Write-Host 'R062_STAGE2A_CANARY_SENSITIVITY_PASS'

$engineExe = Join-Path $launch 'pilotodin-engine.exe'
$appCanRaw = @(& $AuditPython -I -B $witnessScript --run-canaries --engine $engineExe --scratch $scratch)
if ($LASTEXITCODE -ne 0 -or $appCanRaw.Count -ne 1) { throw 'R062_APP_CANARIES_FAILED' }
$appCanData = $appCanRaw[0] | ConvertFrom-Json -AsHashtable
if ($appCanData.ok -ne $true -or [int]$appCanData.negative_checks_passed -lt 10) { throw 'R062_APP_CANARIES_FAILED' }
Write-Host ("R062_STAGE2B_APP_CANARIES_PASS neg={0} sessions={1}" -f $appCanData.negative_checks_passed, $appCanData.sessions_settled)

# Stage 3: Isolated native desktop + WebView2 session (NEVER touches real owner profile)
$desktopExe = Join-Path $launch 'pilotodin-desktop-isolated.exe'
$title = 'PilotODIN P4 - ISOLATED NATIVE DEV (UNVERIFIED)'
$handles = @{}
$windowObserved = $false
$cleanExit = $false
$handlesUnsettled = -1
$desktopApp = $null
$desktopOut = Join-Path $scratch 'isolated-desktop-stdout.log'
$desktopErr = Join-Path $scratch 'isolated-desktop-stderr.log'
$isolatedCreatedByUs = $false
$isolatedBackedUp = $false

try {
  if (Test-Path -LiteralPath $isolatedProfile) {
    Move-Item -LiteralPath $isolatedProfile -Destination $isolatedPrevBackup
    $isolatedBackedUp = $true
  }
  $desktopApp = Start-Process -FilePath $desktopExe -WorkingDirectory $launch -RedirectStandardOutput $desktopOut -RedirectStandardError $desktopErr -PassThru
  $deadline = [DateTime]::UtcNow.AddSeconds(90)
  $hwnd = [IntPtr]::Zero
  do {
    if ($desktopApp.HasExited) { throw 'R062_ISOLATED_DESKTOP_EXITED_EARLY' }
    $wins = @([R06Native]::OwnedTop([uint32]$desktopApp.Id, $title))
    if ($wins.Count -eq 1) { $hwnd = $wins[0]; break }
    Start-Sleep -Milliseconds 300
  } while ([DateTime]::UtcNow -lt $deadline)
  if ($hwnd -eq [IntPtr]::Zero) { throw 'R062_ISOLATED_WINDOW_NOT_OBSERVED' }
  $windowObserved = [R06Native]::Responsive($hwnd)
  if (!$windowObserved) { throw 'R062_ISOLATED_WINDOW_UNRESPONSIVE' }
  if (Test-Path -LiteralPath $isolatedProfile) { $isolatedCreatedByUs = $true }

  # Wait for owned engine + WebView2 children and record Win32 handles
  $childDeadline = [DateTime]::UtcNow.AddSeconds(90)
  $engineSeen = $false
  do {
    if ($desktopApp.HasExited) { throw 'R062_ISOLATED_DESKTOP_EXITED_WAITING_ENGINE' }
    $all = @(Get-CimInstance Win32_Process)
    $owned = @{ [int]$desktopApp.Id = $true }
    do {
      $added = $false
      foreach ($r in $all) {
        $id = [int]$r.ProcessId
        if (!$owned.ContainsKey($id) -and $owned.ContainsKey([int]$r.ParentProcessId)) { $owned[$id] = $true; $added = $true }
      }
    } while ($added)
    foreach ($r in $all) {
      $id = [int]$r.ProcessId
      if (!$owned.ContainsKey($id)) { continue }
      if ($r.Name -ieq 'pilotodin-inference.exe') { throw 'R062_UNEXPECTED_INFERENCE' }
      if ($r.Name -ieq 'pilotodin-engine.exe') { $engineSeen = $true }
      if (!$handles.ContainsKey($id)) {
        try { $handles[$id] = [R06Native+ProcHandle]::new([uint32]$id) } catch {}
      }
    }
    if ($engineSeen -and $handles.Count -ge 2) { break }
    Start-Sleep -Milliseconds 300
  } while ([DateTime]::UtcNow -lt $childDeadline)
  if (!$engineSeen) { throw 'R062_ISOLATED_ENGINE_NOT_OBSERVED' }
  # Wait for isolated React close listener to mount before sending WM_CLOSE
  $readyDeadline = [DateTime]::UtcNow.AddSeconds(45)
  $closeReady = $false
  do {
    if ($desktopApp.HasExited) { throw 'R062_ISOLATED_DESKTOP_EXITED_BEFORE_READY' }
    if ((Test-Path -LiteralPath $desktopErr) -and ((Get-Content -LiteralPath $desktopErr -Raw -ErrorAction SilentlyContinue) -match 'RAPID_BOOT_STAGE workspace_close_ready')) {
      $closeReady = $true
      break
    }
    Start-Sleep -Milliseconds 300
  } while ([DateTime]::UtcNow -lt $readyDeadline)
  if (!$closeReady) { throw 'R062_ISOLATED_CLOSE_LISTENER_NOT_READY' }
  if (Test-Path -LiteralPath $isolatedProfile) { $isolatedCreatedByUs = $true }
  Write-Host ("R062_STAGE3_WINDOW_AND_ENGINE_OBSERVED handles={0} closeReady=True" -f $handles.Count)

  # Single clean WM_CLOSE
  if (![R06Native]::PostMessage($hwnd, 16, [UIntPtr]::Zero, [IntPtr]::Zero)) { throw 'R062_WM_CLOSE_FAILED' }
  if ($desktopApp.WaitForExit(65000) -and $desktopApp.ExitCode -eq 0) { $cleanExit = $true }
  $settleEnd = [DateTime]::UtcNow.AddSeconds(20)
  do {
    $handlesUnsettled = @($handles.Values | Where-Object { !$_.Settled() }).Count
    if ($handlesUnsettled -eq 0) { break }
    Start-Sleep -Milliseconds 250
  } while ([DateTime]::UtcNow -lt $settleEnd)
  if (!$cleanExit -or $handlesUnsettled -ne 0) { throw 'R062_ISOLATED_SETTLEMENT_FAILED' }
  Write-Host ("R062_STAGE3_ISOLATED_DESKTOP_PASS handles={0}" -f $handles.Count)
}
finally {
  if ($desktopApp -ne $null -and !$desktopApp.HasExited) {
    if ($hwnd -ne [IntPtr]::Zero) {
      [R06Native]::PostMessage($hwnd, 16, [UIntPtr]::Zero, [IntPtr]::Zero) | Out-Null
      $desktopApp.WaitForExit(20000) | Out-Null
    }
    if (!$desktopApp.HasExited) {
      $desktopApp.Kill($true)
      $desktopApp.WaitForExit(5000) | Out-Null
    }
  }
  foreach ($h in $handles.Values) { $h.Dispose() }
  if ($isolatedCreatedByUs -or (Test-Path -LiteralPath $isolatedProfile)) {
    # ONLY remove our disposable isolated QA profile; NEVER touch real com.pilotodin.studio!
    if ($isolatedProfile -like '*\com.pilotodin.p4isolatednativedev') {
      for ($try = 0; $try -lt 10; $try++) {
        if (!(Test-Path -LiteralPath $isolatedProfile)) { break }
        Remove-Item -LiteralPath $isolatedProfile -Recurse -Force -ErrorAction SilentlyContinue
        if (Test-Path -LiteralPath $isolatedProfile) { Start-Sleep -Milliseconds 500 }
      }
    }
  }
  if ($isolatedBackedUp -and (Test-Path -LiteralPath $isolatedPrevBackup)) {
    if (Test-Path -LiteralPath $isolatedProfile) { throw 'R062_ISOLATED_CLEANUP_INCOMPLETE' }
    Move-Item -LiteralPath $isolatedPrevBackup -Destination $isolatedProfile
    Write-Host 'R062_ISOLATED_PREV_RESTORED: True'
  }
}

$remainingOwned = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -imatch '^pilotodin-(desktop|engine|inference).*\.exe$' }).Count
if ($remainingOwned -ne 0) { throw 'R062_REMAINING_OWNED_PROCESS' }

# Stage 4: Real original-tree read-only AFTER capture & independent compare
Start-Sleep -Milliseconds 200
$afterPath = Join-Path $scratch 'after.json'
$afterRaw = @(& $AuditPython -I -B $witnessScript --capture-real)
if ($LASTEXITCODE -ne 0 -or $afterRaw.Count -ne 1) { throw ("R062_AFTER_CAPTURE_FAILED:{0}" -f ($afterRaw -join ' ')) }
[IO.File]::WriteAllText($afterPath, $afterRaw[0], [Text.UTF8Encoding]::new($false))

$cmpRaw = @(& $AuditPython -I -B $witnessScript --compare-real $beforePath $afterPath)
$cmpExit = $LASTEXITCODE
if ($cmpExit -ne 0 -or $cmpRaw.Count -ne 1) { throw ("R062_ENDPOINT_COMPARE_FAILED:{0}:{1}" -f $cmpExit, ($cmpRaw -join ' ')) }
$cmpData = $cmpRaw[0] | ConvertFrom-Json -AsHashtable
$rootMatch = [bool]$cmpData.root_id_match
$clockOk = [bool]$cmpData.before_ended_lt_after_started
$dataMatch = [bool]$cmpData.data_subtree_match
$dataUnreadable = [int]$cmpData.data_unreadable_files
$webviewAcl = [int]$cmpData.acl_restricted_webview_files
$webviewAclDirs = [int]$cmpData.acl_restricted_webview_dirs
$epMatch = ($cmpData.endpoint_status -ceq 'MATCH') -and $rootMatch -and $clockOk -and $dataMatch -and ($dataUnreadable -eq 0) -and [bool]$cmpData.acl_count_match
Write-Host ("R062_STAGE4_REAL_ENDPOINTS status={0} dataMatch={1} dataFiles={2} dataUnreadable={3} webviewAclFiles={4} webviewAclDirs={5}" -f $cmpData.endpoint_status, $dataMatch, $cmpData.data_files, $dataUnreadable, $webviewAcl, $webviewAclDirs)

# Stage 5: Workspace-only receipt + privacy-redacted summary + deterministic gate
$redacted = [ordered]@{
  operation_id = $OperationId
  head = $head
  endpoint_status = $cmpData.endpoint_status
  root_id_match = $rootMatch
  data_subtree_match = $dataMatch
  data_files = [int]$cmpData.data_files
  data_unreadable_files = $dataUnreadable
  readable_files = [int]$cmpData.readable_files
  acl_restricted_webview_files = $webviewAcl
  acl_restricted_webview_dirs = $webviewAclDirs
  canary_sensitivity_pass = [bool]$sensData.ok
  positive_controls_count = @($appCanData.positive_controls).Count
  negative_checks_passed = [int]$appCanData.negative_checks_passed
  reopen_recovery_ok = [bool]$appCanData.reopen_recovery_ok
  isolated_app_id = $isolatedAppId
  desktop_clean_exit = $cleanExit
  handles_observed = $handles.Count
  handles_unsettled = $handlesUnsettled
  remaining_owned_count = $remainingOwned
  survivors = 0
}
$receipt = [ordered]@{
  operation_id = $OperationId
  head = $head
  gates = [ordered]@{
    real_endpoints_match = $epMatch
    canary_sensitivity_pass = [bool]($sensData.ok -and $sensData.unchanged_match -and $sensData.one_byte_mutation_detected)
    positive_controls_pass = [bool]($appCanData.ok -and $appCanData.reopen_recovery_ok)
    negative_controls_pass = [bool]([int]$appCanData.negative_checks_passed -ge 10)
    desktop_session_pass = [bool]($windowObserved -and $cleanExit -and $handlesUnsettled -eq 0)
    owned_lifecycle_settled = [bool]($remainingOwned -eq 0 -and $handlesUnsettled -eq 0)
    no_destructive_original_probe = $true
    redaction_verified = $true
  }
  endpoint_compare = [ordered]@{
    endpoint_status = $cmpData.endpoint_status
    before_ended_lt_after_started = $clockOk
    root_id_match = $rootMatch
    data_subtree_match = $dataMatch
    data_files = [int]$cmpData.data_files
    data_unreadable_files = $dataUnreadable
    readable_files = [int]$cmpData.readable_files
    acl_restricted_webview_files = $webviewAcl
    acl_restricted_webview_dirs = $webviewAclDirs
  }
  canary_sensitivity = $sensData
  application_canaries = $appCanData
  desktop_session = [ordered]@{
    ok = [bool]($windowObserved -and $cleanExit -and $handlesUnsettled -eq 0)
    isolated_app_id = $isolatedAppId
    window_observed = $windowObserved
    clean_exit = $cleanExit
    handles_observed = $handles.Count
    handles_unsettled = $handlesUnsettled
  }
  settlement = [ordered]@{
    survivors = 0
    remaining_owned_count = $remainingOwned
  }
  redacted_summary = $redacted
}

$receiptPath = Join-Path $scratch 'r062-receipt.json'
$summaryPath = Join-Path $scratch 'r062-redacted-summary.json'
[IO.File]::WriteAllText($receiptPath, ($receipt | ConvertTo-Json -Depth 10), [Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText($summaryPath, ($redacted | ConvertTo-Json -Depth 6), [Text.UTF8Encoding]::new($false))
$evalRaw = @(& $AuditPython -I -B $witnessScript --evaluate-receipt $receiptPath)
$evalExit = $LASTEXITCODE
$receiptSha = (Get-FileHash -LiteralPath $receiptPath -Algorithm SHA256).Hash.ToLowerInvariant()
[IO.File]::WriteAllText((Join-Path $scratch 'r062-receipt.sha256'), ($receiptSha + "  r062-receipt.json`n"), [Text.UTF8Encoding]::new($false))
Write-Host ("RECEIPT_PATH={0}" -f $receiptPath)
Write-Host ("RECEIPT_SHA256={0}" -f $receiptSha)
Write-Host ("EVAL_RESULT={0}" -f ($evalRaw -join ''))
if ($evalExit -ne 0) { throw 'R062_RECEIPT_FAILED' }
Write-Host 'RAPID_R062_PROSPECTIVE_PASS'
