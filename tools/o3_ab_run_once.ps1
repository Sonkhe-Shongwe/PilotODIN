param([Parameter(Mandatory=$true)][string]$ExpectedHead)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$op = 'P4-O3-AB-20261203'
$branch = 'feature/live-dev-workspace-20261023'
$candidate = 'cc7cd542cfbcf78a0754349ed97047cd3b76f84d'
$gate = 'tools/o3_ab_local_gate.py'
$records = New-Object 'System.Collections.Generic.List[string]'
function Need([bool]$ok,[string]$code) { if (-not $ok) { throw $code } }
function Report([string]$line) {
    Need ($line.Length -le 8192 -and $records.Count -lt 240) 'OUTPUT_BOUND'
    Write-Host $line
    $records.Add($line)
}
function GitOne([string[]]$argsList) {
    $out = @(& git @argsList 2>$null)
    Need ($LASTEXITCODE -eq 0 -and $out.Count -eq 1) 'GIT_QUERY_REFUSED'
    return [string]$out[0]
}
function CleanCheckout {
    Need ((GitOne @('branch','--show-current')) -eq $branch) 'BRANCH_MISMATCH'
    $remote = (GitOne @('remote','get-url','origin')).ToLowerInvariant()
    Need ($remote -in @('https://github.com/sonkhe-shongwe/pilotodin','https://github.com/sonkhe-shongwe/pilotodin.git',
                        'git@github.com:sonkhe-shongwe/pilotodin.git','ssh://git@github.com/sonkhe-shongwe/pilotodin.git')) 'ORIGIN_REFUSED'
    $dirty = @(& git -c core.fsmonitor=false status --porcelain --untracked-files=all 2>$null)
    Need ($LASTEXITCODE -eq 0 -and $dirty.Count -eq 0) 'DIRTY_CHECKOUT'
}
function PlainDirectory([string]$path) {
    if (-not (Test-Path -LiteralPath $path)) { [void](New-Item -ItemType Directory -Path $path) }
    $item = Get-Item -LiteralPath $path -Force
    Need ($item.PSIsContainer -and -not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) 'JOURNAL_DIRECTORY'
}
try {
    Need ($ExpectedHead -match '^[0-9a-f]{40}$') 'HEAD_PIN'
    $repo = (Get-Location).Path
    Need ((GitOne @('rev-parse','HEAD')) -eq $ExpectedHead) 'HEAD_MISMATCH'
    CleanCheckout
    $pins = @{
        'docs/P4_O3_AB_EXECUTION_ACTIVATION_2026-12-03.json' = '8be5e2a3067c6759ae40dbef32aace451519ea2e'
        'tools/o3_ab_active_controller.py' = '175b2084525bad6709a2cc9ec6524dfd5fb3bded'
        'tools/o3_ab_held_controller.py' = '00d785cf4bec74069fd5cd939587eb1be02a374d'
        'tools/o3_ab_held_worker.py' = 'd56211ce5813ce34e5e6abfdc7dad87c22389c68'
        'tools/o3_ab_held_fallback.py' = '0e728987dbe5ea1158252e7da216f19cfc7f95e0'
        'docs/P4_O3_AB_MEASUREMENT_BINDING_2026-12-03.json' = '5112ecbce3872a2f5ef337796ee340e37ecfca90'
        'docs/P4_O1_BASELINE_MEASUREMENTS_2026-12-03.json' = '57d3694785372fd083204320dfac05d952c9457f'
        'docs/P4_O3_VALIDATION_RESULT_2026-12-03.json' = 'ebd7074f673cb3c0699461127e859556d0357e71'
        'docs/PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md' = '70cad685c76ad59e0aba4a0102fe2425f4ab263a'
        'tools/o3_ab_local_gate.py' = '1f8964e9a5d0a7862723a7d322b50a1bd38b58c5'
        'docs/P4_O2_AB_EXECUTION_RESULT_2026-12-03.json' = 'bf562b988cc0ed71671888c2386f58d457f2fbe1'
    }
    foreach ($rel in $pins.Keys) {
        Need ((GitOne @('rev-parse',"HEAD:$rel")) -eq $pins[$rel]) 'GIT_PIN'
        Need ((GitOne @('hash-object',"--path=$rel",'--',$rel)) -eq $pins[$rel]) 'WORKTREE_PIN'
    }
    $local = Join-Path $env:LOCALAPPDATA 'PilotODIN-DevBridge-v2'
    $stage = Join-Path $local 'o3-ab-invocation-20261203'
    Need (-not (Test-Path -LiteralPath $stage)) 'O3_ALREADY_RESERVED_NO_REPLAY'
    $raw = @(& wsl.exe -d Ubuntu-24.04 --cd "$repo" -- /usr/bin/python3 -I -B $gate preflight $ExpectedHead 2>$null)
    $rc = $LASTEXITCODE
    Need ($raw.Count -eq 1 -and $raw[0].Length -le 8192) 'PREFLIGHT_OUTPUT'
    $doc = $raw[0] | ConvertFrom-Json
    Need ($doc.operation -eq $op) 'PREFLIGHT_OPERATION'
    Report ([string]$raw[0])
    Report "PREFLIGHT_EXIT_CODE=$rc"
    Need ($rc -eq 0 -and $doc.status -eq 'PREFLIGHT_PASS' -and $doc.syntax -eq 'PASS' -and
          $doc.candidate -eq $candidate -and $doc.head -eq $ExpectedHead -and @($doc.missing).Count -eq 0) 'PREFLIGHT_STOP_NO_FETCH_NO_REPLAY'
    PlainDirectory $local
    PlainDirectory $stage
    $marker = Join-Path $stage 'reserved.json'
    $reservation = [Text.Encoding]::ASCII.GetBytes(('{"operation":"P4-O3-AB-20261203","state":"RESERVED_NO_REPLAY","head":"' + $ExpectedHead + '"}'))
    $handle = [IO.File]::Open($marker,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try { $handle.Write($reservation,0,$reservation.Length); $handle.Flush($true) }
    finally { $handle.Dispose() }
    Report 'O3_AB_WINDOWS_INVOCATION_RESERVED'
    Need ((GitOne @('rev-parse','HEAD')) -eq $ExpectedHead) 'HEAD_DRIFT'
    CleanCheckout
    Report 'O3_AB_START'
    $pass = New-Object 'System.Collections.Generic.List[string]'
    $pairs = New-Object 'System.Collections.Generic.HashSet[string]'
    $variants = New-Object 'System.Collections.Generic.HashSet[string]'
    $invalid = $false
    & wsl.exe -d Ubuntu-24.04 --cd "$repo" -- /usr/bin/python3 -I -B $gate run $ExpectedHead 2>$null |
        ForEach-Object {
            $line = [string]$_
            if ($line.Length -gt 8192) { $invalid = $true }
            else {
                try { $event = $line | ConvertFrom-Json -ErrorAction Stop }
                catch { $event = $null }
                if ($null -eq $event -or $event.operation -ne $op) { $invalid = $true }
                else {
                    Report $line
                    if ($event.status -eq 'AB_COMPLETE') { $pass.Add($line) }
                    if ($event.status -eq 'PAIR') {
                        if (-not $pairs.Add(("{0}:{1}:{2}" -f $event.rows,$event.width,$event.objective))) { $invalid = $true }
                    }
                    if ($event.status -eq 'FALLBACK') {
                        if (-not $variants.Add([string]$event.variant)) { $invalid = $true }
                    }
                }
            }
        }
    $runRC = $LASTEXITCODE
    Report "O3_AB_EXECUTION_EXIT_CODE=$runRC"
    Need ($runRC -eq 0 -and -not $invalid -and $pass.Count -eq 1 -and $pairs.Count -eq 18 -and $variants.Count -eq 3) 'O3_AB_EXECUTION_STOP_NO_REPLAY'
    $result = $pass[0] | ConvertFrom-Json
    Need ($result.measured -eq 180 -and $result.warmups -eq 36 -and $result.fallback_measured -eq 30 -and
          $result.fallback_warmups -eq 6 -and $result.pair_count -eq 18 -and $result.fallback_count -eq 3 -and
          $result.official_credit -eq 0 -and $result.source_credit -eq 0 -and $result.optimisation_credit -eq 0 -and
          $result.receipt_sha256 -match '^[0-9a-f]{64}$') 'AB_RECEIPT_REFUSED'
    Report 'O3_AB_COMPLETE_PENDING_DISPOSITION'
} catch {
    $code = $_.Exception.Message
    if ($code -notmatch '^[A-Z0-9_]{1,100}$') { $code = $_.Exception.GetType().Name }
    Report "O3_AB_STOP=$code"
} finally {
    ($records -join "`n") | Set-Clipboard
    Write-Host 'Bounded O3 A/B output copied. Do not replay.'
}
