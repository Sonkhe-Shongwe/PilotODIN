param([Parameter(Mandatory=$true)][string]$ExpectedHead)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$op = 'P4-O2-AB-20261203'
$branch = 'feature/live-dev-workspace-20261023'
$candidate = '2d97de5a09d8926f18d6df090403a219e39d679c'
$gate = 'tools/o2_ab_local_gate.py'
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
        'docs/P4_O2_AB_EXECUTION_ACTIVATION_2026-12-03.json' = '6670ddec356e0b0904858e4c3820880aa9d4f9a5'
        'tools/o2_ab_active_controller.py' = 'f908e72b9fb548db985e762e05fdd544a3eb4c7d'
        'tools/o2_ab_held_controller.py' = 'da35e260e291d44ea3902d2e20e144ed9c27935b'
        'tools/o2_ab_held_worker.py' = 'fa476cb920ec1a61a431e458fc27b90c87a0c487'
        'tools/o2_ab_held_fallback.py' = '43e5fdcea0d654e5a4f0bcf09bdee47ed23b1bde'
        'docs/P4_O2_AB_MEASUREMENT_BINDING_2026-12-03.json' = 'cca8642ef98eb56358ed40ae39110f265b1c2ce0'
        'docs/P4_O1_BASELINE_MEASUREMENTS_2026-12-03.json' = '57d3694785372fd083204320dfac05d952c9457f'
        'docs/P4_O2_VALIDATION_RESULT_2026-12-03.json' = 'f4f795328816f4db216a581b33804d2b657d8002'
        'docs/PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md' = 'acaf25e6d94ffdfb30257199274b83b42eaddf1e'
        'tools/o2_ab_local_gate.py' = '3f464d6d62c7d4ad015fd8206f32205f45f330da'
    }
    foreach ($rel in $pins.Keys) {
        Need ((GitOne @('rev-parse',"HEAD:$rel")) -eq $pins[$rel]) 'GIT_PIN'
        Need ((GitOne @('hash-object',"--path=$rel",'--',$rel)) -eq $pins[$rel]) 'WORKTREE_PIN'
    }
    $local = Join-Path $env:LOCALAPPDATA 'PilotODIN-DevBridge-v2'
    $stage = Join-Path $local 'o2-ab-invocation-20261203'
    Need (-not (Test-Path -LiteralPath $stage)) 'O2_ALREADY_RESERVED_NO_REPLAY'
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
    $reservation = [Text.Encoding]::ASCII.GetBytes(('{"operation":"P4-O2-AB-20261203","state":"RESERVED_NO_REPLAY","head":"' + $ExpectedHead + '"}'))
    $handle = [IO.File]::Open($marker,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try { $handle.Write($reservation,0,$reservation.Length); $handle.Flush($true) }
    finally { $handle.Dispose() }
    Report 'O2_AB_WINDOWS_INVOCATION_RESERVED'
    Need ((GitOne @('rev-parse','HEAD')) -eq $ExpectedHead) 'HEAD_DRIFT'
    CleanCheckout
    Report 'O2_AB_START'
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
    Report "O2_AB_EXECUTION_EXIT_CODE=$runRC"
    Need ($runRC -eq 0 -and -not $invalid -and $pass.Count -eq 1 -and $pairs.Count -eq 18 -and $variants.Count -eq 3) 'O2_AB_EXECUTION_STOP_NO_REPLAY'
    $result = $pass[0] | ConvertFrom-Json
    Need ($result.measured -eq 180 -and $result.warmups -eq 36 -and $result.fallback_measured -eq 30 -and
          $result.fallback_warmups -eq 6 -and $result.pair_count -eq 18 -and $result.fallback_count -eq 3 -and
          $result.official_credit -eq 0 -and $result.source_credit -eq 0 -and $result.optimisation_credit -eq 0 -and
          $result.receipt_sha256 -match '^[0-9a-f]{64}$') 'AB_RECEIPT_REFUSED'
    Report 'O2_AB_COMPLETE_PENDING_DISPOSITION'
} catch {
    $code = $_.Exception.Message
    if ($code -notmatch '^[A-Z0-9_]{1,100}$') { $code = $_.Exception.GetType().Name }
    Report "O2_AB_STOP=$code"
} finally {
    ($records -join "`n") | Set-Clipboard
    Write-Host 'Bounded O2 A/B output copied. Do not replay.'
}
