# Owner-invoked RAPID local workspace bootstrap. Windows PowerShell 5.1 compatible.
# No installs, builds, application launch, data reads, moves or publication.
param([Parameter(Mandatory=$true)][string]$ExpectedHead)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location -LiteralPath $repo
try {
    if ($ExpectedHead -cnotmatch '^[0-9a-f]{40}$') { throw 'EXPECTED_HEAD_FORMAT' }
    $head = git rev-parse HEAD
    if ($LASTEXITCODE -ne 0 -or $head -cne $ExpectedHead) { throw 'HEAD_MISMATCH' }
    $branch = git branch --show-current
    if ($LASTEXITCODE -ne 0 -or $branch -cne 'feature/live-dev-workspace-20261023') { throw 'BRANCH_MISMATCH' }
    $remote = git remote get-url origin
    if ($LASTEXITCODE -ne 0 -or $remote -notin @('https://github.com/Sonkhe-Shongwe/PilotODIN.git','https://github.com/Sonkhe-Shongwe/PilotODIN','git@github.com:Sonkhe-Shongwe/PilotODIN.git')) { throw 'ORIGIN_MISMATCH' }
    $status = @(git status --porcelain)
    if ($LASTEXITCODE -ne 0 -or $status.Count -ne 0) { throw 'WORKTREE_NOT_CLEAN' }
    git check-ignore -q -- .pilotodin-local/probe
    if ($LASTEXITCODE -ne 0) { throw 'WORKSPACE_NOT_IGNORED' }

    function Ensure-Directory([string]$Path) {
        if (!(Test-Path -LiteralPath $Path)) {
            New-Item -ItemType Directory -Path $Path | Out-Null
        }
        $item = Get-Item -LiteralPath $Path -Force
        if (!$item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'WORKSPACE_DIRECTORY_UNSAFE'
        }
    }
    $root = Join-Path $repo '.pilotodin-local'
    Ensure-Directory $root
    foreach ($name in @('dependencies','engine','runtime','models','desktop','profiles','logs','diagnostics','evidence')) {
        Ensure-Directory (Join-Path $root $name)
    }

    # Existing development directories are inventoried by presence only;
    # do not inspect existing datasets, credentials or profile contents.
    $resources = [ordered]@{}
    foreach ($name in @('.venv-live','.pilotodin-dev-cache','.pilotodin-dev-data','frontend/node_modules','frontend/dist','frontend/src-tauri/target','frontend/src-tauri/binaries','build')) {
        $resources[$name] = (Test-Path -LiteralPath (Join-Path $repo $name) -PathType Container)
    }
    $tools = [ordered]@{}
    foreach ($name in @('python','py','node','npm','cargo','rustc','rustup','cmake','pwsh','powershell')) {
        $tools[$name] = [bool](Get-Command $name -CommandType Application -ErrorAction SilentlyContinue)
    }
    # Only known executable names at known output locations; presence and size
    # are discovery evidence, not proof of provenance or permission to execute.
    $outputs = @()
    $targets = @(
        'frontend/src-tauri/target/debug',
        'frontend/src-tauri/target/release',
        'frontend/src-tauri/target/x86_64-pc-windows-msvc/debug',
        'frontend/src-tauri/target/x86_64-pc-windows-msvc/release',
        'frontend/src-tauri/binaries'
    )
    foreach ($folder in $targets) {
        foreach ($name in @('pilotodin-desktop.exe','pilotodin_desktop.exe','pilotodin-engine.exe','pilotodin-engine-x86_64-pc-windows-msvc.exe','pilotodin-inference.exe','pilotodin-inference-x86_64-pc-windows-msvc.exe')) {
            $rel = "$folder/$name"
            $file = Join-Path $repo $rel
            if (Test-Path -LiteralPath $file -PathType Leaf) {
                $item = Get-Item -LiteralPath $file -Force
                $outputs += [ordered]@{path=$rel;bytes=$item.Length;reparse=[bool]($item.Attributes -band [IO.FileAttributes]::ReparsePoint)}
            }
        }
    }
    $report = [ordered]@{
        schema=1; sourceHead=$head; branch=$branch; workspace='.pilotodin-local'
        resourcePresence=$resources; toolAvailability=$tools; knownOutputCandidates=$outputs
        scope='BOOTSTRAP_AND_INVENTORY_ONLY'; executionVerified=$false
    }
    $logs = Join-Path $root 'evidence'
    $n = 1
    do { $out = Join-Path $logs ('bootstrap-{0:D3}.json' -f $n); $n++ } while (Test-Path -LiteralPath $out)
    $json = $report | ConvertTo-Json -Depth 6
    $stream = [IO.File]::Open($out,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try {
        $bytes = [Text.UTF8Encoding]::new($false).GetBytes($json + [Environment]::NewLine)
        $stream.Write($bytes,0,$bytes.Length)
    } finally { $stream.Dispose() }
    $json | Write-Output
    Write-Host 'RAPID_LOCAL_WORKSPACE_READY'
} finally {
    Pop-Location
}
