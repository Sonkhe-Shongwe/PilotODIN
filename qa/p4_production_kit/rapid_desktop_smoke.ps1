param([Parameter(Mandatory=$true)][string]$Exe,[Parameter(Mandatory=$true)][string]$Scratch)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$AE=[System.Windows.Automation.AutomationElement]
$Scope=[System.Windows.Automation.TreeScope]::Descendants
$Root=$AE::RootElement
function Wait-For([scriptblock]$Check,[int]$Seconds,[string]$Why) {
  $end=[DateTime]::UtcNow.AddSeconds($Seconds)
  do { $v=& $Check; if($v){return $v}; Start-Sleep -Milliseconds 500 } while([DateTime]::UtcNow -lt $end)
  throw $Why
}
function Find-Name($Parent,[string]$Name) {
  $condition=[System.Windows.Automation.PropertyCondition]::new($AE::NameProperty,$Name)
  return $Parent.FindFirst($Scope,$condition)
}
function Invoke-Control($Control) {
  if(!$Control.Current.IsEnabled){throw 'CONTROL_DISABLED'}
  $pattern=$Control.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
  $pattern.Invoke()
}
function Main-Window($Process) {
  return Wait-For { $Process.Refresh(); if($Process.HasExited){throw 'DESKTOP_EXITED'}; if($Process.MainWindowHandle -ne 0){$AE::FromHandle($Process.MainWindowHandle)} } 90 'MAIN_WINDOW_NOT_OBSERVED'
}
function Close-App($Process) {
  if(!$Process.CloseMainWindow()){throw 'NATIVE_CLOSE_REQUEST_NOT_SENT'}
  if(!$Process.WaitForExit(40000)){throw 'NATIVE_CLOSE_NOT_SETTLED'}
  if($Process.ExitCode -ne 0){throw 'DESKTOP_EXIT_NONZERO'}
}
function Check-Engine($Process) {
  return Wait-For {
    $owned=@(Get-CimInstance Win32_Process -Filter ("ParentProcessId="+$Process.Id))
    if(@($owned|Where-Object {$_.Name -eq 'pilotodin-inference.exe'}).Count){throw 'UNEXPECTED_INFERENCE'}
    $engines=@($owned|Where-Object {$_.Name -eq 'pilotodin-engine.exe'})
    if($engines.Count -eq 1 -and $engines[0].ExecutablePath -eq (Join-Path (Split-Path $Exe) 'pilotodin-engine.exe')){[int]$engines[0].ProcessId}
  } 90 'BUNDLED_ENGINE_NOT_OBSERVED'
}
function Check-Exited([int]$Id) {
  Wait-For {if(!(Get-Process -Id $Id -ErrorAction SilentlyContinue)){$true}} 15 'ENGINE_EXIT_NOT_OBSERVED' | Out-Null
}
if((Test-Path (Join-Path $env:LOCALAPPDATA 'com.pilotodin.studio')) -or (Test-Path (Join-Path $env:APPDATA 'com.pilotodin.studio'))){throw 'PROFILE_EXISTS'}
$csv=Join-Path $Scratch 'rapid_synthetic_revenue.csv'
[IO.File]::WriteAllLines($csv,@('Region,Revenue','North,20','South,40','North,60'),[Text.UTF8Encoding]::new($false))
$hash=(Get-FileHash -LiteralPath $csv -Algorithm SHA256).Hash
$app=Start-Process -FilePath $Exe -WorkingDirectory (Split-Path $Exe) -PassThru
$window=Main-Window $app
$engine=Check-Engine $app
Write-Output "RAPID_SMOKE_STARTUP desktop=$($app.Id) engine=$engine"
$choose=Wait-For {
  foreach($name in @('Choose File','Choose a file','Choose file','Browse...')){
    $found=Find-Name $window $name
    if($found){return $found}
  }
} 60 'FILE_INPUT_NOT_ACCESSIBLE'
Invoke-Control $choose
$dialog=Wait-For {
  $dialogs=$Root.FindAll([System.Windows.Automation.TreeScope]::Children,[System.Windows.Automation.Condition]::TrueCondition)
  foreach($d in $dialogs){
    if($d.Current.ProcessId -eq $app.Id -and $d.Current.ClassName -eq '#32770'){return $d}
  }
} 25 'OWNED_FILE_DIALOG_NOT_FOUND'
$edits=$dialog.FindAll($Scope,[System.Windows.Automation.PropertyCondition]::new($AE::ControlTypeProperty,[System.Windows.Automation.ControlType]::Edit))
$field=$null
foreach($e in $edits){if($e.Current.AutomationId -in @('1148','1001') -or $e.Current.Name -match 'File name'){ $field=$e;break }}
if(!$field){throw 'FILE_NAME_EDIT_NOT_FOUND'}
$field.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).SetValue($csv)
$open=Find-Name $dialog 'Open'
if(!$open){throw 'FILE_DIALOG_OPEN_NOT_FOUND'}
Invoke-Control $open
$analyse=Wait-For { $a=Find-Name $window 'Analyse dataset'; if($a -and $a.Current.IsEnabled){$a} } 30 'ANALYSE_NOT_READY'
Invoke-Control $analyse
$imported=Wait-For {Find-Name $window 'Dataset imported and profiled successfully'} 60 'IMPORT_NOT_OBSERVED'
Write-Output "RAPID_SMOKE_IMPORT_OBSERVED"
if((Get-FileHash -LiteralPath $csv -Algorithm SHA256).Hash -ne $hash){throw 'SOURCE_MODIFIED'}
Close-App $app
Check-Exited $engine
Write-Output "RAPID_SMOKE_CLOSE_OBSERVED"
$app=Start-Process -FilePath $Exe -WorkingDirectory (Split-Path $Exe) -PassThru
$window=Main-Window $app
$engine=Check-Engine $app
$reopened=Wait-For {
  foreach($name in @('rapid_synthetic_revenue','rapid_synthetic_revenue.csv')){
    $found=Find-Name $window $name
    if($found){return $found}
  }
} 60 'SAVED_PROJECT_NOT_OBSERVED'
Close-App $app
Check-Exited $engine
if((Get-FileHash -LiteralPath $csv -Algorithm SHA256).Hash -ne $hash){throw 'SOURCE_MODIFIED'}
Write-Output "RAPID_SMOKE_REOPEN_PASS source_unchanged=true inference_not_observed=true"
