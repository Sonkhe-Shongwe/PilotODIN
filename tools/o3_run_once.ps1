param([Parameter(Mandatory=$true)][string]$ExpectedHead)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$op = 'P4-O3-VALIDATION-20261203'
$branch = 'feature/live-dev-workspace-20261023'
$candidate = 'cc7cd542cfbcf78a0754349ed97047cd3b76f84d'
$product = 'cfdeb69fb1b29cad2e543deb03a7e4a086b808ad'
$gate = 'tools/o3_local_gate.py'
$gatePin = '8b662778df22f3727f7c7888d042af961d0997bd'
$records = New-Object 'System.Collections.Generic.List[string]'
function Need([bool]$ok,[string]$code) { if (-not $ok) { throw $code } }
function Report([string]$line) {
    Need ($line.Length -le 8192 -and $records.Count -lt 180) 'OUTPUT_BOUND'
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
function ReadPreflight {
    $raw = @(& wsl.exe -d Ubuntu-24.04 --cd "$repo" -- /usr/bin/python3 -I -B $gate preflight $ExpectedHead 2>$null)
    $rc = $LASTEXITCODE
    Need ($raw.Count -eq 1 -and $raw[0].Length -le 8192) 'PREFLIGHT_OUTPUT'
    $doc = $raw[0] | ConvertFrom-Json
    Need ($doc.operation -eq $op) 'PREFLIGHT_OPERATION'
    Report ([string]$raw[0])
    Report "PREFLIGHT_EXIT_CODE=$rc"
    # A STOP response intentionally omits successful candidate/head fields.
    if ($doc.status -eq 'STOP') {
        Need ($rc -ne 0 -and $doc.reason -match '^[A-Za-z0-9_]{1,80}$') 'PREFLIGHT_STOP_INVALID'
        throw ([string]$doc.reason)
    }
    Need ($doc.candidate -eq $candidate -and $doc.head -eq $ExpectedHead) 'PREFLIGHT_BINDING'
    $missing = @($doc.missing)
    if ($rc -eq 0 -and $doc.status -eq 'PREFLIGHT_PASS' -and $doc.syntax -eq 'PASS' -and $missing.Count -eq 0) {
        return $doc
    }
    Need ($rc -eq 2 -and $doc.status -eq 'MISSING_SOURCE' -and $missing.Count -eq 1) 'PREFLIGHT_REFUSED'
    Need (@($missing | Select-Object -Unique).Count -eq $missing.Count) 'MISSING_DUPLICATE'
    foreach ($sha in $missing) { Need ($sha -eq $candidate) 'MISSING_SOURCE_SCOPE' }
    if ($candidate -in $missing) { Need ($doc.syntax -eq 'ACTIVE_ONLY') 'SYNTAX_SCOPE' }
    else { Need ($doc.syntax -eq 'PASS') 'SYNTAX_SCOPE' }
    return $doc
}
try {
    Need ($ExpectedHead -match '^[0-9a-f]{40}$') 'HEAD_PIN'
    $repo = (Get-Location).Path
    Need ((GitOne @('rev-parse','HEAD')) -eq $ExpectedHead) 'HEAD_MISMATCH'
    CleanCheckout
    $pins = @{
        'tools/o3_local_gate.py' = $gatePin
        'tools/o3_active_validation_controller.py' = '193077c865f5c15bfcad602ffad86ad15cb7c7e4'
        'docs/P4_O3_VALIDATION_ACTIVATION_2026-12-03.json' = '58e093f9c46b046f7307eaaa93c2ad9aab6f7d27'
        'docs/P4_O3_VALIDATION_BINDING_2026-12-03.json' = 'b8f08ebabfcb370dd5c53e28ba437ff85568cb11'
        'tools/o3_held_validation_controller.py' = '14dd007809f44a73944d0da3098e5a8968a7f5c0'
        'tools/o3_held_validation_worker.py' = 'aa9a8d6ff8bb7d33dd4995bbc542c2206ecc9184'
        'docs/P4_O3_VALIDATION_SELECTORS_2026-12-03.json' = '886397d664b4f90a30e737d357d73ea5bb5386f1'
        'docs/PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md' = 'd2f949c727f5a00a9cdc8b10269dcd54beeb00be'
    }
    foreach ($rel in $pins.Keys) {
        Need ((GitOne @('rev-parse',"HEAD:$rel")) -eq $pins[$rel]) 'GIT_PIN'
        Need ((GitOne @('hash-object',"--path=$rel",'--',$rel)) -eq $pins[$rel]) 'WORKTREE_PIN'
    }
    $local = Join-Path $env:LOCALAPPDATA 'PilotODIN-DevBridge-v2'
    $stage = Join-Path $local 'o3-validation-invocation-20261203'
    $marker = Join-Path $stage 'reserved.json'
    Need (-not (Test-Path -LiteralPath $stage)) 'O3_ALREADY_RESERVED_NO_REPLAY'
    $first = ReadPreflight
    PlainDirectory $local
    # CreateNew marker precedes any approved missing-source fetch or invocation.
    PlainDirectory $stage
    $reservation = [Text.Encoding]::ASCII.GetBytes(('{"operation":"P4-O3-VALIDATION-20261203","state":"RESERVED_NO_REPLAY","head":"' + $ExpectedHead + '"}'))
    $handle = [IO.File]::Open($marker,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try { $handle.Write($reservation,0,$reservation.Length); $handle.Flush($true) }
    finally { $handle.Dispose() }
    Report 'O3_WINDOWS_INVOCATION_RESERVED'
    if ($first.status -eq 'MISSING_SOURCE') {
        $missing = @($first.missing)
        Report 'EXACT_SOURCE_FETCH_START'
        & git -c gc.auto=0 -c maintenance.auto=false -c fetch.recurseSubmodules=false fetch --no-tags --no-recurse-submodules --no-auto-maintenance --no-write-fetch-head --refmap= origin $candidate 2>$null | Out-Null
        $fetchRC = $LASTEXITCODE
        Report "EXACT_SOURCE_FETCH_EXIT_CODE=$fetchRC"
        Need ($fetchRC -eq 0) 'SOURCE_FETCH_STOP_NO_REPLAY'
        Need ((ReadPreflight).status -eq 'PREFLIGHT_PASS') 'POST_FETCH_PREFLIGHT'
    } else { Report 'EXACT_SOURCE_ALREADY_PRESENT_NO_FETCH' }
    Need ((GitOne @('rev-parse','HEAD')) -eq $ExpectedHead) 'HEAD_DRIFT'
    CleanCheckout
    Report 'O3_VALIDATION_START'
    $pass = New-Object 'System.Collections.Generic.List[string]'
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
                    if ($event.status -eq 'VALIDATION_PASS') { $pass.Add($line) }
                }
            }
        }
    $runRC = $LASTEXITCODE
    Report "O3_EXECUTION_EXIT_CODE=$runRC"
    Need ($runRC -eq 0 -and -not $invalid -and $pass.Count -eq 1) 'O3_EXECUTION_STOP_NO_REPLAY'
    $result = $pass[0] | ConvertFrom-Json
    Need ($result.candidate -eq $candidate -and $result.tree -eq '44118445b64508b34f96fba06ea65b7bc10f0bb7' -and
          $result.passed -eq 47 -and $result.subtests -eq 49 -and $result.preserved -eq $true -and
          $result.benchmark_runs -eq 0 -and $result.official_credit -eq 0 -and $result.source_credit -eq 0 -and
          $result.optimisation_credit -eq 0 -and $result.receipt_sha256 -match '^[0-9a-f]{64}$') 'VALIDATION_RECEIPT_REFUSED'
    $expectedGroups = @{ grouped_missingness_parity = 9; verified_analytics = 6; persistent_analytics = 32 }
    $expectedSubtests = @{ grouped_missingness_parity = 16; verified_analytics = 9; persistent_analytics = 24 }
    Need (@($result.groups.PSObject.Properties).Count -eq 3) 'VALIDATION_GROUPS'
    foreach ($group in $expectedGroups.Keys) {
        $g = $result.groups.$group
        $sub = $expectedSubtests[$group]
        Need ($null -ne $g -and $g.passed -eq $expectedGroups[$group] -and $g.subtests -eq $sub -and
              $g.collection_sha256 -match '^[0-9a-f]{64}$' -and $g.receipt_sha256 -match '^[0-9a-f]{64}$') 'GROUP_RECEIPT_REFUSED'
    }
    Report 'O3_VALIDATION_COMPLETE'
} catch {
    $code = $_.Exception.Message
    if ($code -notmatch '^[A-Z0-9_]{1,100}$') { $code = $_.Exception.GetType().Name }
    Report "O3_STOP=$code"
} finally {
    ($records -join "`n") | Set-Clipboard
    Write-Host 'Bounded O3 output copied. Do not replay.'
}
