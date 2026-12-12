param([Parameter(Mandatory=$true)][string]$Exe,[Parameter(Mandatory=$true)][string]$Scratch,[Parameter(Mandatory=$true)][string]$Witness)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
# Reuse the exact previously successful native input interop, not a second implementation.
$body=Get-Content -LiteralPath $Witness -Raw
$begin=$body.IndexOf("Add-Type -TypeDefinition @'");$end=$body.IndexOf("'@",$begin+26)
if($begin -lt 0 -or $end -le $begin){throw 'WITNESS_INTEROP'}
$fragment=$body.Substring($begin,$end-$begin+2)
& ([scriptblock]::Create($fragment))
function Wait-For([scriptblock]$Check,[int]$Seconds,[string]$Why){
 $end=[DateTime]::UtcNow.AddSeconds($Seconds)
 do{$v=& $Check;if($v){return $v};Start-Sleep -Milliseconds 300}while([DateTime]::UtcNow -lt $end)
 throw $Why
}
function Marker([string]$Stage){
 if(!(Test-Path -LiteralPath $stderr)){return}
 $line=Get-Content -LiteralPath $stderr -ErrorAction SilentlyContinue | Where-Object {$_ -match "^RAPID_PROFILE_FIXTURE $Stage [0-9]{1,20} [0-9]{1,5} [0-9]{1,5} [0-9]{1,5} [0-9]{1,5}$"} | Select-Object -Last 1
 if($line -match "^RAPID_PROFILE_FIXTURE $Stage ([0-9]+) ([0-9]+) ([0-9]+) ([0-9]+) ([0-9]+)$"){
   [pscustomobject]@{H=[IntPtr]([long]$Matches[1]);X=[int]$Matches[2];Y=[int]$Matches[3];W=[int]$Matches[4];Height=[int]$Matches[5]}
 }
}
if((Test-Path (Join-Path $env:LOCALAPPDATA 'com.pilotodin.studio')) -or (Test-Path (Join-Path $env:APPDATA 'com.pilotodin.studio'))){throw 'PROFILE_EXISTS'}
$stderr=Join-Path $Scratch 'profile-fixture-stderr.log'
$stdout=Join-Path $Scratch 'profile-fixture-stdout.log'
$app=Start-Process -FilePath $Exe -WorkingDirectory (Split-Path $Exe) -RedirectStandardError $stderr -RedirectStandardOutput $stdout -PassThru
$handle=[IntPtr]::Zero;$passed=$false;$closeSent=$false
try{
 $m=Wait-For {
   if($app.HasExited){throw 'PROFILE_FIXTURE_EXITED'}
   if(Test-Path -LiteralPath $stderr){
    $refusal=Get-Content -LiteralPath $stderr -ErrorAction SilentlyContinue | Where-Object {$_ -match '^RAPID_PROFILE_FIXTURE_REFUSED PROFILE_(MISMATCH|TIMEOUT|INTERFACE|UNAVAILABLE|UNSAFE|OTHER) 40 'PROFILE_OR_RENDER_NOT_OBSERVED'
 $handle=$m.H
 if(![RapidNative]::IsWindow($handle) -or ![RapidNative]::IsWindowVisible($handle) -or [RapidNative]::Pid($handle) -ne $app.Id -or [RapidNative]::GetAncestor($handle,2) -ne $handle){throw 'PROFILE_WINDOW_IDENTITY'}
 $app.Refresh()
 $size=[RapidNative]::ClientSize($handle)
 $responsive=[RapidNative]::Responsive($handle)
 $count=0;$target=$false
 try{
  $AE=[System.Windows.Automation.AutomationElement]
  $window=$AE::FromHandle($handle)
  $all=$window.FindAll([System.Windows.Automation.TreeScope]::Descendants,[System.Windows.Automation.Condition]::TrueCondition)
  $count=$all.Count
  $condition=[System.Windows.Automation.PropertyCondition]::new($AE::NameProperty,'Profile fixture action')
  $target=$null -ne $window.FindFirst([System.Windows.Automation.TreeScope]::Descendants,$condition)
 }catch{Write-Output 'RAPID_SMOKE_PROFILE_UIA_QUERY_FAILED'}
 Write-Output ("RAPID_SMOKE_PROFILE_READY responsive="+$responsive+" process_handle_match="+($app.MainWindowHandle -eq $handle)+" native="+$size[0]+"x"+$size[1]+" dom="+$m.W+"x"+$m.Height+" uia_count="+$count+" uia_target="+$target)
 if(!$responsive){throw 'PROFILE_WINDOW_UNRESPONSIVE'}
 [void][RapidNative]::SetForegroundWindow($handle)
 Wait-For {if([RapidNative]::GetForegroundWindow() -eq $handle){$true}} 5 'PROFILE_FOREGROUND'|Out-Null
 [void][RapidNative]::ClickChecked($handle,[uint32]$app.Id,$m.X,$m.Y,$m.W,$m.Height)
 $clicked=Wait-For {Marker 'clicked'} 12 'TRUSTED_CLICK_NOT_OBSERVED'
 if($clicked.H -ne $handle){throw 'CLICK_WINDOW_DRIFT'}
 Write-Output 'RAPID_SMOKE_PROFILE_TRUSTED_CLICK'
 if(![RapidNative]::PostMessage($handle,16,[UIntPtr]::Zero,[IntPtr]::Zero)){throw 'CLOSE_REQUEST_NOT_SENT'}
 $closeSent=$true
 if(!$app.WaitForExit(40000)){throw 'PROFILE_CLOSE_NOT_SETTLED'}
 if($app.ExitCode -ne 0){throw 'PROFILE_EXIT_NONZERO'}
 $passed=$true
 Write-Output 'RAPID_SMOKE_PROFILE_FIXTURE_PASS'
}finally{
 if(!$passed -and !$closeSent -and !$app.HasExited -and $handle -ne [IntPtr]::Zero -and [RapidNative]::IsWindow($handle) -and [RapidNative]::Pid($handle) -eq $app.Id){
   # No forced exit or direct consent bypass. Provider owns disposable teardown.
   [void][RapidNative]::PostMessage($handle,16,[UIntPtr]::Zero,[IntPtr]::Zero)
   [void]$app.WaitForExit(5000)
 }
 if(!$passed){Write-Output ("RAPID_SMOKE_PROFILE_FAILURE_SETTLEMENT exit="+$app.HasExited)}
}
} | Select-Object -Last 1
    if($refusal){throw $refusal}
   }
   Marker 'ready'
 } 40 'PROFILE_OR_RENDER_NOT_OBSERVED'
 $handle=$m.H
 if(![RapidNative]::IsWindow($handle) -or ![RapidNative]::IsWindowVisible($handle) -or [RapidNative]::Pid($handle) -ne $app.Id -or [RapidNative]::GetAncestor($handle,2) -ne $handle){throw 'PROFILE_WINDOW_IDENTITY'}
 $app.Refresh()
 $size=[RapidNative]::ClientSize($handle)
 $responsive=[RapidNative]::Responsive($handle)
 $count=0;$target=$false
 try{
  $AE=[System.Windows.Automation.AutomationElement]
  $window=$AE::FromHandle($handle)
  $all=$window.FindAll([System.Windows.Automation.TreeScope]::Descendants,[System.Windows.Automation.Condition]::TrueCondition)
  $count=$all.Count
  $condition=[System.Windows.Automation.PropertyCondition]::new($AE::NameProperty,'Profile fixture action')
  $target=$null -ne $window.FindFirst([System.Windows.Automation.TreeScope]::Descendants,$condition)
 }catch{Write-Output 'RAPID_SMOKE_PROFILE_UIA_QUERY_FAILED'}
 Write-Output ("RAPID_SMOKE_PROFILE_READY responsive="+$responsive+" process_handle_match="+($app.MainWindowHandle -eq $handle)+" native="+$size[0]+"x"+$size[1]+" dom="+$m.W+"x"+$m.Height+" uia_count="+$count+" uia_target="+$target)
 if(!$responsive){throw 'PROFILE_WINDOW_UNRESPONSIVE'}
 [void][RapidNative]::SetForegroundWindow($handle)
 Wait-For {if([RapidNative]::GetForegroundWindow() -eq $handle){$true}} 5 'PROFILE_FOREGROUND'|Out-Null
 [void][RapidNative]::ClickChecked($handle,[uint32]$app.Id,$m.X,$m.Y,$m.W,$m.Height)
 $clicked=Wait-For {Marker 'clicked'} 12 'TRUSTED_CLICK_NOT_OBSERVED'
 if($clicked.H -ne $handle){throw 'CLICK_WINDOW_DRIFT'}
 Write-Output 'RAPID_SMOKE_PROFILE_TRUSTED_CLICK'
 if(![RapidNative]::PostMessage($handle,16,[UIntPtr]::Zero,[IntPtr]::Zero)){throw 'CLOSE_REQUEST_NOT_SENT'}
 if(!$app.WaitForExit(40000)){throw 'PROFILE_CLOSE_NOT_SETTLED'}
 if($app.ExitCode -ne 0){throw 'PROFILE_EXIT_NONZERO'}
 $passed=$true
 Write-Output 'RAPID_SMOKE_PROFILE_FIXTURE_PASS'
}finally{
 if(!$passed -and !$app.HasExited -and $handle -ne [IntPtr]::Zero -and [RapidNative]::IsWindow($handle) -and [RapidNative]::Pid($handle) -eq $app.Id){
   # No forced exit or direct consent bypass. Provider owns disposable teardown.
   [void][RapidNative]::PostMessage($handle,16,[UIntPtr]::Zero,[IntPtr]::Zero)
   [void]$app.WaitForExit(5000)
 }
 if(!$passed){Write-Output ("RAPID_SMOKE_PROFILE_FAILURE_SETTLEMENT exit="+$app.HasExited)}
}
