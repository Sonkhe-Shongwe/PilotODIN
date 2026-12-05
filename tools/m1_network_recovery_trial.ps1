param(
    [Parameter(Mandatory=$true)][string]$ExpectedHead,
    [Parameter(Mandatory=$true)][string]$OperationId
)
$ErrorActionPreference = 'Stop'
throw 'RECOVERY_TRIAL_CONSUMED_DISARMED'
$bound = '3184f778cab24e3034fca52b5b664710'
$branch = 'feature/live-dev-workspace-20261023'
$taskName = "PilotODIN-M1-Recovery-$bound"
$stage = 'IDENTITY'
$result = 'STOP_NO_RETRY'
$reason = 'NOT_COMPLETED'
$armed = $false
$registered = $false
$mutationStarted = $false
$attempted = $false
$offline = $false
$scheduledRestore = $false
$restored = $false
$removed = $false
$targets = @()
$deadline = $null
$lastTask = $null
$offlinePhysical = $null
$offlineRoutes = $null
$restoredRoutes = $null
$receiptDir = $null
$root = Split-Path -Parent $PSScriptRoot

function Need([bool]$ok, [string]$code) {
    if (-not $ok) { throw $code }
}
function GitText {
    $o = & git -C $root @args 2>$null
    if ($LASTEXITCODE -ne 0) { throw 'GIT_COMMAND_FAILED' }
    return ($o -join "`n").Trim()
}
function Physical {
    @(Get-NetAdapter -Physical -ErrorAction Stop)
}
function ExactAdapter([string]$id) {
    $matches = @(Physical | Where-Object { ([guid]$_.InterfaceGuid).ToString('D') -eq $id })
    Need ($matches.Count -eq 1) 'ADAPTER_IDENTITY_CHANGED'
    return $matches[0]
}
function AllEnabled {
    foreach ($id in $targets) {
        $a = ExactAdapter $id
        if ([string]$a.AdminStatus -ne 'Up') { return $false }
    }
    return $true
}
function Restore-Original {
    foreach ($id in $targets) {
        try {
            $a = ExactAdapter $id
            if ([string]$a.AdminStatus -eq 'Down' -and [string]$a.Status -eq 'Disabled') {
                $a | Enable-NetAdapter -Confirm:$false -ErrorAction Stop
            }
        } catch { Write-Host 'RESTORE_ADAPTER_ERROR' }
    }
    return (AllEnabled)
}
function Gate {
    $physical = @(Physical | Where-Object Status -eq 'Up')
    $routes = @(Get-NetRoute -ErrorAction Stop | Where-Object DestinationPrefix -in @('0.0.0.0/0','::/0'))
    return @{ physical = $physical.Count; defaults = $routes.Count }
}
try {
    Need ($OperationId -ceq $bound -and $ExpectedHead -cmatch '^[a-f0-9]{40}$') 'EXACT_BINDING'
    Need ($env:SESSIONNAME -eq 'Console' -and -not $env:SSH_CONNECTION -and -not $env:CI -and -not $PSSenderInfo) 'LOCAL_CONSOLE_REQUIRED'
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    Need ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) 'ADMIN_REQUIRED'
    Need ((GitText rev-parse HEAD) -ceq $ExpectedHead) 'HEAD_MISMATCH'
    Need ((GitText branch --show-current) -ceq $branch) 'BRANCH_MISMATCH'
    Need ((GitText remote get-url origin) -match '^(https://github\.com/|git@github\.com:|ssh://git@github\.com/)Sonkhe-Shongwe/PilotODIN(\.git)?$') 'ORIGIN_MISMATCH'
    Need (-not (GitText status --porcelain --untracked-files=all)) 'LOCAL_CHANGES_PRESENT'
    $stage = 'PREPARE'
    $receiptDir = Join-Path $env:LOCALAPPDATA "PilotODIN-M1-Network-$bound"
    Need (-not (Test-Path -LiteralPath $receiptDir)) 'PRIOR_ATTEMPT'
    $null = New-Item -ItemType Directory -Path $receiptDir -ErrorAction Stop
    $attempted = $true
    $targets = @(Physical | Where-Object { [string]$_.Status -eq 'Up' -and [string]$_.AdminStatus -eq 'Up' } | ForEach-Object { ([guid]$_.InterfaceGuid).ToString('D') })
    Need ($targets.Count -eq 1) 'TRIAL_REQUIRES_ONE_ACTIVE_PHYSICAL_ADAPTER'
    Need (@($targets | Select-Object -Unique).Count -eq $targets.Count) 'ADAPTER_SET_DUPLICATE'
    Need (-not (Get-ScheduledTask -TaskName $taskName -TaskPath '\' -ErrorAction SilentlyContinue)) 'RECOVERY_TASK_ALREADY_EXISTS'
    $before = Gate
    Need ($before.physical -eq $targets.Count -and $before.defaults -gt 0) 'CONNECTED_BASELINE_NOT_ESTABLISHED'
    $stage = 'ARM_RECOVERY'
    # SYSTEM task has an embedded, fixed recovery command: no user-writable script,
    # no credentials, no network dependency, no firewall or security changes.
    $idList = ($targets | ForEach-Object { "'$_'" }) -join ','
    $recovery = '$ErrorActionPreference="Stop";$ids=@(' + $idList + ');$ok=$true;foreach($id in $ids){try{$a=@(Get-NetAdapter -Physical | Where-Object {([guid]$_.InterfaceGuid).ToString("D") -eq $id});if($a.Count -ne 1){throw "identity"};if([string]$a[0].AdminStatus -eq "Down" -and [string]$a[0].Status -eq "Disabled"){$a[0] | Enable-NetAdapter -Confirm:$false -ErrorAction Stop};$b=@(Get-NetAdapter -Physical | Where-Object {([guid]$_.InterfaceGuid).ToString("D") -eq $id});if($b.Count -ne 1 -or [string]$b[0].AdminStatus -ne "Up"){$ok=$false}}catch{$ok=$false}};if($ok){exit 0}else{exit 1}'
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($recovery))
    $exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    Need (Test-Path -LiteralPath $exe -PathType Leaf) 'RECOVERY_EXECUTABLE_MISSING'
    $arguments = "-NoProfile -NonInteractive -EncodedCommand $encoded"
    $deadline = (Get-Date).AddSeconds(60)
    $action = New-ScheduledTaskAction -Execute $exe -Argument $arguments
    $triggers = @(New-ScheduledTaskTrigger -Once -At $deadline -RepetitionInterval (New-TimeSpan -Minutes 1) -RepetitionDuration (New-TimeSpan -Minutes 4))
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
    $system = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    $null = Register-ScheduledTask -TaskName $taskName -TaskPath '\' -Action $action -Trigger $triggers -Settings $settings -Principal $system -ErrorAction Stop
    $registered = $true
    $task = Get-ScheduledTask -TaskName $taskName -TaskPath '\'
    Need (@($task.Actions).Count -eq 1 -and $task.Actions[0].Execute -ceq $exe -and $task.Actions[0].Arguments -ceq $arguments) 'RECOVERY_ACTION_MISMATCH'
    Need ($task.Principal.UserId -in @('SYSTEM','NT AUTHORITY\SYSTEM','S-1-5-18') -and $task.Settings.Enabled -and @($task.Triggers).Count -eq 1) 'RECOVERY_TASK_MISMATCH'
    $info = Get-ScheduledTaskInfo -TaskName $taskName -TaskPath '\'
    Need ($task.State -eq 'Ready' -and $info.NextRunTime -gt (Get-Date).AddSeconds(25) -and $info.NextRunTime -le $deadline.AddSeconds(5)) 'RECOVERY_DEADLINE_NOT_ARMED'
    $armed = $true
    # Persist recovery target IDs locally before changing adapters; never emit IDs
    # in the shared receipt. The scheduled task has its own immutable parameters.
    $plan = @{ operation = $bound; adapters = $targets; task = $taskName; deadline = $deadline.ToString('o') }
    $plan | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $receiptDir 'recovery-plan.json') -Encoding UTF8
    Write-Host 'RECOVERY_TASK=ARMED'
    Write-Host 'Internet will be interrupted briefly; do not close this terminal.'
    $stage = 'DISCONNECT'
    foreach ($id in $targets) {
        Need ((Get-Date) -lt $deadline.AddSeconds(-25)) 'INSUFFICIENT_RECOVERY_WINDOW'
        $a = ExactAdapter $id
        Need ([string]$a.AdminStatus -eq 'Up' -and [string]$a.Status -eq 'Up') 'ADAPTER_STATE_CHANGED'
        $mutationStarted = $true
        $a | Disable-NetAdapter -Confirm:$false -ErrorAction Stop
    }
    $stage = 'OFFLINE_OBSERVATION'
    $g = Gate
    while (($g.physical -ne 0 -or $g.defaults -ne 0) -and (Get-Date) -lt $deadline.AddSeconds(-20)) {
        Start-Sleep -Seconds 1
        $g = Gate
    }
    $offlinePhysical = $g.physical
    $offlineRoutes = $g.defaults
    Write-Host "PHYSICAL_UP=$offlinePhysical"
    Write-Host "DEFAULT_ROUTES=$offlineRoutes"
    Need ($g.physical -eq 0 -and $g.defaults -eq 0) 'OFFLINE_GATE_NOT_MET'
    $offline = $true
    Write-Host 'OFFLINE_SNAPSHOT=PASS'
    $stage = 'INDEPENDENT_RECOVERY'
    # Do not restore here; observe whether the scheduled task restores by itself.
    $until = $deadline.AddSeconds(45)
    while ((Get-Date) -lt $until) {
        $info = Get-ScheduledTaskInfo -TaskName $taskName -TaskPath '\'
        $lastTask = $info.LastTaskResult
        if ($info.LastRunTime -ge $deadline.AddSeconds(-5) -and $lastTask -eq 0 -and (AllEnabled)) {
            $scheduledRestore = $true
            break
        }
        Start-Sleep -Seconds 1
    }
    Need $scheduledRestore 'INDEPENDENT_RECOVERY_NOT_CONFIRMED'
    $stage = 'RESTORE_VERIFICATION'
    $restored = AllEnabled
    Need $restored 'ADAPTER_RESTORE_NOT_CONFIRMED'
    # Reassociation/default routes can take time after administrative enablement.
    $until = (Get-Date).AddSeconds(30)
    $g = Gate
    while ($g.defaults -eq 0 -and (Get-Date) -lt $until) {
        Start-Sleep -Seconds 1
        $g = Gate
    }
    $restoredRoutes = $g.defaults
    Need ($restoredRoutes -gt 0) 'DEFAULT_ROUTE_NOT_RESTORED'
    $result = 'RECOVERY_TRIAL_PASS'
    $reason = 'NONE'
}
catch {
    $reason = $_.Exception.Message
    if ($reason -cnotmatch '^[A-Z0-9_]{1,100}$') { $reason = 'WINDOWS_COMMAND_FAILED' }
}
finally {
    if ($registered) {
        try {
            if ($mutationStarted) {
                if (-not (AllEnabled)) { $restored = Restore-Original }
                else { $restored = $true }
            }
            if (-not $mutationStarted -or $restored) {
                $t = Get-ScheduledTask -TaskName $taskName -TaskPath '\' -ErrorAction Stop
                if ($t.State -ne 'Running') {
                    Unregister-ScheduledTask -TaskName $taskName -TaskPath '\' -Confirm:$false -ErrorAction Stop
                    $removed = -not (Get-ScheduledTask -TaskName $taskName -TaskPath '\' -ErrorAction SilentlyContinue)
                }
            }
        } catch { Write-Host 'RECOVERY_CLEANUP_NOT_CONFIRMED' }
    }
    if ($result -eq 'RECOVERY_TRIAL_PASS' -and (-not $restored -or -not $removed)) {
        $result = 'STOP_NO_RETRY'
        $reason = 'RESTORE_OR_CLEANUP_NOT_CONFIRMED'
    }
    $receipt = @(
        "OPERATION=$bound"
        "STATUS=$result"
        "STAGE=$stage"
        "REASON=$reason"
        "TARGET_ADAPTER_COUNT=$($targets.Count)"
        "RECOVERY_REGISTERED=$registered"
        "RECOVERY_ARMED=$armed"
        "NETWORK_MUTATION_STARTED=$mutationStarted"
        "OFFLINE_PHYSICAL_UP=$offlinePhysical"
        "OFFLINE_DEFAULT_ROUTES=$offlineRoutes"
        "RESTORED_DEFAULT_ROUTES=$restoredRoutes"
        "OFFLINE_SNAPSHOT=$offline"
        "SCHEDULED_RESTORE=$scheduledRestore"
        "ADAPTERS_RESTORED=$restored"
        "RECOVERY_TASK_REMOVED=$removed"
        "TASK_LAST_RESULT=$lastTask"
        "APP_LAUNCHED=NO"
        "ACCEPTANCE_CREDIT=0"
    ) -join [Environment]::NewLine
    if ($attempted) {
        try { Set-Content -LiteralPath (Join-Path $receiptDir 'receipt.txt') -Value $receipt -Encoding UTF8 -ErrorAction Stop } catch { Write-Host 'DISK_RECEIPT_WRITE_FAILED' }
    }
    Write-Host $receipt
    try { Set-Clipboard -Value $receipt -ErrorAction Stop } catch { Write-Host 'CLIPBOARD_UNAVAILABLE' }
    if ($registered -and -not $removed) { Write-Host "Recovery task retained: $taskName. If still disconnected, open an elevated PowerShell and run Start-ScheduledTask -TaskName '$taskName'." }
}
