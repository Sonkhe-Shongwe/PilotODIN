param(
    [Parameter(Mandatory=$true)][string]$ExpectedHead,
    [Parameter(Mandatory=$true)][string]$OperationId
)
throw 'M1_OPERATION_CONSUMED_DISARMED_NO_REPLAY'
$ErrorActionPreference = 'Stop'
$bound = '6d8459288ba4fe343eee34dbfc01fa0f'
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
$child = $null
$childExit = $null
$childStarted = $false
$childExited = $false
$portsClear = $false
$productWitness = $false
$supervisorReceipt = ''
$chromeCount = $null
$edgeCount = $null
$oldDeadline = $env:PILOTODIN_M1_NETWORK_DEADLINE
$restored = $false
$removed = $false
$targets = @()
$deadline = $null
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
function ListenerCount {
    return @([System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() | Where-Object Port -in @(9,8000,5173)).Count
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
    $stage = 'SOURCE_AND_BROWSER_PREPARATION'
    $supervisor = 'tools/live_dev_m1.py'
    $python = Join-Path $env:LOCALAPPDATA 'PilotODIN-C5\venv\Scripts\python.exe'
    Need ((GitText hash-object "--path=$supervisor" -- $supervisor) -ceq 'f4c27da0f3e40e3b032deeab0ca198bddef3f3fb') 'SUPERVISOR_IDENTITY_MISMATCH'
    Need ((Get-FileHash -LiteralPath $python -Algorithm SHA256).Hash.ToLowerInvariant() -ceq 'e28f5b95e929738774687cd6f9f5a8c1b54b16053e9b0d4381a476bc1ec523ff') 'PYTHON_IDENTITY_MISMATCH'
    $null = & $python -I -B -S -c "import ast,pathlib; ast.parse(pathlib.Path('tools/live_dev_m1.py').read_text(encoding='utf-8'))"
    Need ($LASTEXITCODE -eq 0) 'SUPERVISOR_SYNTAX_ERROR'
    $help = @'
PILOTODIN M1 - LOCAL DEMONSTRATION
Keep this terminal open. Do not sign in or import browser data.
When Edge opens, follow the terminal's profile confirmation instructions.
Open http://127.0.0.1:5173 in the new browser.
Import ONLY the synthetic CSV path printed in the terminal.
Objective: Deterministic: Investigate the median of "Sales" across "Region" groups.
Expected: 6 rows, 4 columns, 2 missing cells, 0 duplicates, version 0.
3 verified steps. Overall median 300; Gauteng 150; Mpumalanga 350; Limpopo 10000 (one usable, one excluded).
Save one evidence-linked report revision 1, reopen the report and export HTML and PDF to the printed directory.
Close only the test browser and type JOURNEY_OBSERVED in the terminal, or STOP if anything is wrong.
Internet reconnects after settlement or scheduled recovery. No live chat required.
Do not repeat the command if interrupted. Return receipt.txt after reconnection.
'@
    Set-Content -LiteralPath (Join-Path $receiptDir 'instructions.txt') -Value $help -Encoding UTF8 -ErrorAction Stop
    Write-Host 'Close existing Chrome and Edge windows now. Keep PowerShell open.'
    Write-Host 'Internet remains connected until browser closure is detected.'
    $browserDeadline = (Get-Date).AddMinutes(2)
    do {
        $chromeCount = @(Get-Process -Name chrome -ErrorAction SilentlyContinue).Count
        $edgeCount = @(Get-Process -Name msedge -ErrorAction SilentlyContinue).Count
        if ($chromeCount -eq 0 -and $edgeCount -eq 0) { break }
        Start-Sleep -Seconds 2
    } while ((Get-Date) -lt $browserDeadline)
    Need ($chromeCount -eq 0 -and $edgeCount -eq 0) 'EXISTING_BROWSER_PROCESSES_REMAIN'
    Need ((ListenerCount) -eq 0) 'LOOPBACK_PORT_OCCUPIED'
    Write-Host 'LOCAL_HANDOFF=PREPARED'
    $targets = @(Physical | Where-Object { [string]$_.Status -eq 'Up' -and [string]$_.AdminStatus -eq 'Up' } | ForEach-Object { ([guid]$_.InterfaceGuid).ToString('D') })
    Need ($targets.Count -eq 1) 'REQUIRES_ONE_ACTIVE_PHYSICAL_ADAPTER'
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
    $deadline = (Get-Date).AddMinutes(25)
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
    Write-Host 'Internet will disconnect automatically. Follow local instructions; automatic recovery is armed.'
    $stage = 'DISCONNECT'
    foreach ($id in $targets) {
        Need ((Get-Date) -lt $deadline.AddSeconds(-120)) 'INSUFFICIENT_RECOVERY_WINDOW'
        $a = ExactAdapter $id
        Need ([string]$a.AdminStatus -eq 'Up' -and [string]$a.Status -eq 'Up') 'ADAPTER_STATE_CHANGED'
        $mutationStarted = $true
        $a | Disable-NetAdapter -Confirm:$false -ErrorAction Stop
    }
    $stage = 'OFFLINE_OBSERVATION'
    $g = Gate
    $gateDeadline = (Get-Date).AddSeconds(20)
    while (($g.physical -ne 0 -or $g.defaults -ne 0) -and (Get-Date) -lt $gateDeadline) {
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
    $stage = 'M1_EXECUTION'
    Need ((Get-Date) -lt $deadline.AddSeconds(-240)) 'INSUFFICIENT_EXECUTION_WINDOW'
    $env:PILOTODIN_M1_NETWORK_DEADLINE = ([DateTimeOffset]$deadline).ToUnixTimeSeconds().ToString()
    # Own only this new supervisor; it owns its descendants in its Windows Job.
    # The console is shared with the child. No stdin or stdout pipeline.
    $child = Start-Process -FilePath $python -ArgumentList @('-I','-B','-u',$supervisor,'--one-local-demo',$ExpectedHead,$bound) -WorkingDirectory $root -NoNewWindow -PassThru -ErrorAction Stop
    $childStarted = $true
    while (-not $child.WaitForExit(3000)) {
        Need ((Get-Date) -lt $deadline.AddSeconds(-90)) 'EXECUTION_DEADLINE'
        $g = Gate
        Need ($g.physical -eq 0) 'NETWORK_PHYSICAL_REACTIVATED'
        Need ($g.defaults -eq 0) 'NETWORK_DEFAULT_ROUTE_REAPPEARED'
    }
    $childExited = $true
    $childExit = $child.ExitCode
    $stage = 'PRODUCT_SETTLEMENT'
    $resultFile = Join-Path $receiptDir 'supervisor-result.json'
    if (Test-Path -LiteralPath $resultFile -PathType Leaf) {
        $f = Get-Item -LiteralPath $resultFile
        Need ($f.Length -le 4096 -and -not ($f.Attributes -band [IO.FileAttributes]::ReparsePoint)) 'SUPERVISOR_RECEIPT_BOUND'
        $supervisorReceipt = (Get-Content -LiteralPath $resultFile -Raw).Trim()
        $witness = $supervisorReceipt | ConvertFrom-Json
        Need ($witness.operation -ceq $bound) 'SUPERVISOR_RECEIPT_OPERATION_MISMATCH'
    } else {
        throw 'NO_SUPERVISOR_RECEIPT'
    }
    Need ($childExit -eq 0) 'SUPERVISOR_STOP'
    Need ($witness.status -ceq 'SCOPED_OWNER_VISIBLE_WITNESS' -and $witness.job_idle -eq $true -and $witness.successful_writes -eq 4 -and $witness.download_http_parity -eq $true -and $witness.report_revision -eq 1 -and $witness.acceptance_credit -eq 0) 'SUPERVISOR_WITNESS_NOT_CONFIRMED'
    Need ((Get-Date) -lt $deadline.AddSeconds(-60)) 'EXECUTION_DEADLINE'
    $g = Gate
    Need ($g.physical -eq 0 -and $g.defaults -eq 0) 'FINAL_OFFLINE_GATE'
    $portsClear = (ListenerCount) -eq 0
    Need $portsClear 'PRODUCT_LISTENERS_REMAIN'
    $productWitness = $true
    $result = 'M1_WITNESS_AWAITING_RESTORE'
    $reason = 'NONE'
}
catch {
    $reason = $_.Exception.Message
    if ($reason -cnotmatch '^[A-Z0-9_]{1,100}$') { $reason = 'WINDOWS_COMMAND_FAILED' }
}
finally {
    # Settle only the specific process started above; never kill by name.
    if ($childStarted -and $null -ne $child) {
        try {
            if (-not $child.HasExited) {
                # Ask the actual Python supervisor to exit even if its venv
                # launcher is the Process object. Its job owns descendants.
                Set-Content -LiteralPath (Join-Path $receiptDir 'cancel.flag') -Value $bound -Encoding ASCII -ErrorAction Stop
                $null = $child.WaitForExit(15000)
            }
            if (-not $child.HasExited) {
                $child.Kill()
                $null = $child.WaitForExit(10000)
            }
            $childExited = $child.HasExited
            if ($childExited) { $childExit = $child.ExitCode }
        } catch { Write-Host 'SUPERVISOR_EXIT_NOT_CONFIRMED' }
        try {
            $portsClear = (ListenerCount) -eq 0
        } catch { $portsClear = $false }
    }
    if ($null -eq $oldDeadline) { Remove-Item Env:PILOTODIN_M1_NETWORK_DEADLINE -ErrorAction SilentlyContinue }
    else { $env:PILOTODIN_M1_NETWORK_DEADLINE = $oldDeadline }
    if ($registered) {
        try {
            if ($mutationStarted -and (-not $childStarted -or ($childExited -and $portsClear))) {
                if (-not (AllEnabled)) { $restored = Restore-Original }
                else { $restored = $true }
                if ($restored) {
                    $until = (Get-Date).AddSeconds(30)
                    $g = Gate
                    while ($g.defaults -eq 0 -and (Get-Date) -lt $until) {
                        Start-Sleep -Seconds 1
                        $g = Gate
                    }
                    $restoredRoutes = $g.defaults
                }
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
    if ($result -eq 'M1_WITNESS_AWAITING_RESTORE') {
        if ($restored -and $restoredRoutes -gt 0 -and $removed -and $childExited -and $portsClear) {
            $result = 'M1_SCOPED_WITNESS_AND_NETWORK_RESTORED'
            $stage = 'COMPLETE'
        } else {
            $result = 'STOP_NO_RETRY'
            $reason = 'RESTORE_OR_SETTLEMENT_NOT_CONFIRMED'
        }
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
        "ADAPTERS_RESTORED=$restored"
        "RECOVERY_TASK_REMOVED=$removed"
        "CHROME_COUNT_PRESTART=$chromeCount"
        "EDGE_COUNT_PRESTART=$edgeCount"
        "SUPERVISOR_STARTED=$childStarted"
        "SUPERVISOR_EXITED=$childExited"
        "SUPERVISOR_EXIT_CODE=$childExit"
        "PORTS_CLEAR=$portsClear"
        "PRODUCT_WITNESS=$productWitness"
        "SUPERVISOR_RECEIPT=$supervisorReceipt"
        "ACCEPTANCE_CREDIT=0"
    ) -join [Environment]::NewLine
    if ($attempted) {
        try { Set-Content -LiteralPath (Join-Path $receiptDir 'receipt.txt') -Value $receipt -Encoding UTF8 -ErrorAction Stop } catch { Write-Host 'DISK_RECEIPT_WRITE_FAILED' }
    }
    Write-Host $receipt
    try { Set-Clipboard -Value $receipt -ErrorAction Stop } catch { Write-Host 'CLIPBOARD_UNAVAILABLE' }
    if ($registered -and -not $removed) { Write-Host "Recovery task retained: $taskName. Scheduled recovery remains armed. If still disconnected after the deadline, use elevated PowerShell: Start-ScheduledTask -TaskName '$taskName'." }
}
