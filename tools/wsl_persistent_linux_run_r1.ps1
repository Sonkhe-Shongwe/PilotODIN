param([Parameter(Mandatory=$true)][string]$ExpectedHead)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$branch = 'feature/live-dev-workspace-20261023'
$op = 'P4-WSL-V21-LINUX-VALIDATION-20261203-R1'
$harness = 'da35086aedade7c6d8be7c1872ebe9c84613c773'
$worker = 'tools/wsl_persistent_linux_validation_r1.py'
$publisher = 'tools/wsl_persistent_linux_publish_r1.py'
$preflight = 'tools/wsl_persistent_linux_preflight_r1.py'
$helper = 'tools/wsl_persistent_linux_receipt_r1.py'
$workerPin = '89839ac8b2b39f58973115ab6326d3e909ab9008'
$records = New-Object 'System.Collections.Generic.List[string]'
function Report([string]$line) {
    if ($line.Length -gt 8192) { throw 'OUTPUT_BOUND' }
    Write-Host $line
    $records.Add($line)
}
function Need([bool]$ok,[string]$code) {
    if (-not $ok) { throw $code }
}
function PlainDirectory([string]$path) {
    if (-not (Test-Path -LiteralPath $path)) {
        [void](New-Item -ItemType Directory -Path $path)
    }
    $item = Get-Item -LiteralPath $path -Force
    Need ($item.PSIsContainer -and -not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) 'JOURNAL_DIRECTORY'
}
function GitOutput([string[]]$argsList) {
    $out = @(& git @argsList 2>$null)
    $rc = $LASTEXITCODE
    Need ($rc -eq 0 -and $out.Count -eq 1) 'GIT_QUERY_REFUSED'
    return [string]$out[0]
}
function ReadPreflight {
    $raw = @(& wsl.exe -d Ubuntu-24.04 --cd "$repo" -- /usr/bin/python3 -I -B $preflight 2>$null)
    $rc = $LASTEXITCODE
    Need ($raw.Count -eq 1 -and $raw[0].Length -le 8192) 'PREFLIGHT_OUTPUT'
    $doc = $raw[0] | ConvertFrom-Json
    Need ($doc.operation -eq $op) 'PREFLIGHT_OPERATION'
    Report ([string]$raw[0])
    Report "PREFLIGHT_EXIT_CODE=$rc"
    Need ($doc.syntax -eq 'PASS' -and $doc.sources.candidate.available -eq $true -and
          $doc.sources.candidate.observed_files -eq 1872) 'PREFLIGHT_CANDIDATE'
    if ($rc -eq 2 -and $doc.status -eq 'HARNESS_MISSING' -and
        $doc.sources.harness.available -eq $false) { return 'MISSING' }
    Need ($rc -eq 0 -and $doc.status -eq 'PASS' -and $doc.sources.harness.available -eq $true -and
          $doc.sources.harness.observed_files -eq 1669) 'PREFLIGHT_REFUSED'
    return 'PASS'
}

try {
    $repo = (Get-Location).Path
    Need ($ExpectedHead -match '^[0-9a-f]{40}$') 'HEAD_PIN'
    Need ((GitOutput @('rev-parse','HEAD')) -eq $ExpectedHead) 'HEAD_MISMATCH'
    Need ((GitOutput @('branch','--show-current')) -eq $branch) 'BRANCH_MISMATCH'
    $remote = (GitOutput @('remote','get-url','origin')).ToLowerInvariant()
    Need ($remote -in @('https://github.com/sonkhe-shongwe/pilotodin','https://github.com/sonkhe-shongwe/pilotodin.git',
                       'git@github.com:sonkhe-shongwe/pilotodin.git','ssh://git@github.com/sonkhe-shongwe/pilotodin.git')) 'ORIGIN_REFUSED'
    $dirty = @(& git status --porcelain --untracked-files=all 2>$null)
    Need ($LASTEXITCODE -eq 0 -and $dirty.Count -eq 0) 'DIRTY_CHECKOUT'
    $pins = @{
        'tools/wsl_persistent_linux_validation_r1.py' = $workerPin
        'tools/wsl_persistent_linux_publish_r1.py' = '7cee4b9e3d45688c83d5e47fb1d1ab9c8bd4bd29'
        'tools/wsl_persistent_linux_receipt_r1.py' = '28140697d9a4701d03945b466bcd5c77be023853'
        'tools/wsl_persistent_linux_preflight_r1.py' = '4d2b51260dc7af257531e399cf06726cf2c0245c'
        'docs/WSL_V21_LINUX_VALIDATION_BINDING_R1_2026-12-03.json' = '16e9db62f0be17b87c33cfe1ae1883296d9e86ca'
        'docs/WSL_V21_LINUX_PUBLICATION_BINDING_R1_2026-12-03.json' = '7c5a2a7386ad6038d4aaadba2c75d79c6d027824'
        'docs/PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md' = '11326c244583cc5b5b4f957303de7675b9ef3405'
    }
    foreach ($rel in $pins.Keys) {
        Need ((GitOutput @('rev-parse',"HEAD:$rel")) -eq $pins[$rel]) 'GIT_PIN'
        Need ((GitOutput @('hash-object',"--path=$rel",'--',$rel)) -eq $pins[$rel]) 'WORKTREE_PIN'
    }
    $windowsPython = Join-Path $env:LOCALAPPDATA 'PilotODIN-C5\venv\Scripts\python.exe'
    Need (Test-Path -LiteralPath $windowsPython -PathType Leaf) 'WINDOWS_PYTHON_MISSING'
    Need ($null -ne (Get-Command gh -ErrorAction SilentlyContinue)) 'GH_MISSING'
    $local = Join-Path $env:LOCALAPPDATA 'PilotODIN-DevBridge-v2'
    $stage = Join-Path $local 'persistent-linux-r1-invocation-20261203'
    $marker = Join-Path $stage 'reserved.json'
    if (Test-Path -LiteralPath $marker) { throw 'R1_ALREADY_RESERVED_NO_REPLAY' }

    $winCheck = @'
import ast
from pathlib import Path
for name in ("tools/wsl_persistent_linux_publish_r1.py",
             "tools/wsl_persistent_linux_receipt_r1.py",
             "tools/wsl_receipt_publication.py",
             "tools/dev_bridge.py"):
    ast.parse(Path(name).read_bytes())
print("WINDOWS_SYNTAX_PASS")
'@
    $out = @($winCheck | & $windowsPython -I -B - 2>$null)
    Need ($LASTEXITCODE -eq 0 -and $out.Count -eq 1 -and $out[0] -eq 'WINDOWS_SYNTAX_PASS') 'WINDOWS_SYNTAX'
    Report 'WINDOWS_SYNTAX_PASS'
    $first = ReadPreflight
    PlainDirectory $local
    PlainDirectory $stage
    $reservation = [Text.Encoding]::ASCII.GetBytes('{"operation":"P4-WSL-V21-LINUX-VALIDATION-20261203-R1","state":"RESERVED_NO_REPLAY"}')
    $handle = [IO.File]::Open($marker,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try { $handle.Write($reservation,0,$reservation.Length); $handle.Flush($true) }
    finally { $handle.Dispose() }
    Report 'R1_INVOCATION_RESERVED'
    if ($first -eq 'MISSING') {
        Report 'HARNESS_FETCH_START'
        & git -c gc.auto=0 -c maintenance.auto=false -c fetch.recurseSubmodules=false fetch --no-tags --no-recurse-submodules --no-auto-maintenance --no-write-fetch-head --refmap= origin $harness 2>$null | Out-Null
        $fetchRC = $LASTEXITCODE
        Report "HARNESS_FETCH_EXIT_CODE=$fetchRC"
        Need ($fetchRC -eq 0) 'HARNESS_FETCH_FAILED_NO_REPLAY'
        Need ((ReadPreflight) -eq 'PASS') 'POST_FETCH_PREFLIGHT'
    } else {
        Report 'HARNESS_ALREADY_PRESENT_NO_FETCH'
    }
    Need ((GitOutput @('rev-parse','HEAD')) -eq $ExpectedHead) 'HEAD_DRIFT'
    Report 'VALIDATION_START'
    $pass = New-Object 'System.Collections.Generic.List[string]'
    & wsl.exe -d Ubuntu-24.04 --cd "$repo" -- /usr/bin/python3 -I -B $worker 2>$null |
        ForEach-Object {
            $line = [string]$_
            if ($line.Length -le 8192) {
                try {
                    $event = $line | ConvertFrom-Json -ErrorAction Stop
                    if ($event.operation -eq $op) {
                        Report $line
                        if ($event.status -eq 'PASS' -and $event.backend -eq 53 -and $event.receipt_sha256) {
                            $pass.Add($line)
                        }
                    }
                } catch { }
            }
        }
    $validationRC = $LASTEXITCODE
    Report "VALIDATION_EXIT_CODE=$validationRC"
    Need ($validationRC -eq 0 -and $pass.Count -eq 1) 'VALIDATION_STOP_NO_PUBLICATION'
    $summary = $pass[0] | ConvertFrom-Json
    Need ($summary.operation -eq $op -and $summary.worker -eq $workerPin -and
          $summary.status -eq 'PASS' -and $summary.admission -eq 19 -and
          $summary.backend -eq 53 -and $summary.acceptance_credit -eq 0 -and
          $summary.receipt_sha256 -match '^[0-9a-f]{64}$') 'PASS_RECEIPT_REFUSED'
    Report 'PUBLICATION_START'
    $out = @($pass[0] | & $windowsPython -I -B $publisher 2>$null)
    $pubRC = $LASTEXITCODE
    foreach ($line in $out) {
        if ($line.Length -le 8192) {
            try {
                $event = $line | ConvertFrom-Json -ErrorAction Stop
                if ($event.operation -eq $op) { Report ([string]$line) }
            } catch { }
        }
    }
    Report "PUBLICATION_EXIT_CODE=$pubRC"
    Need ($pubRC -eq 0 -and $out.Count -eq 1) 'PUBLICATION_STOP_LOOKUP_ONLY'
    $published = $out[0] | ConvertFrom-Json
    Need ($published.operation -eq $op -and $published.status -eq 'PUBLISHED' -and
          $published.issue -eq 17 -and $published.comment -gt 0) 'PUBLICATION_RECEIPT_REFUSED'
    Report 'R1_COMPLETE'
} catch {
    $code = $_.Exception.Message
    if ($code -notmatch '^[A-Z0-9_]{1,100}$') { $code = $_.Exception.GetType().Name }
    Report "R1_STOP=$code"
} finally {
    ($records | Select-Object -Last 120) -join "`n" | Set-Clipboard
    Write-Host 'Bounded output copied. Do not replay.'
}
