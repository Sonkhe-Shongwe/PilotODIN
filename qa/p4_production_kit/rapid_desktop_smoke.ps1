param([Parameter(Mandatory=$true)][string]$Exe,[Parameter(Mandatory=$true)][string]$Scratch)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class RapidNative {
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hwnd);
 [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y);
 [DllImport("user32.dll")] public static extern void mouse_event(uint f,uint x,uint y,uint data,UIntPtr extra);
 [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr h,uint f);
 [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(POINT p);
 [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h,out uint pid);
 [DllImport("user32.dll")] public static extern bool IsChild(IntPtr parent,IntPtr child);
 [DllImport("user32.dll",CharSet=CharSet.Unicode,SetLastError=true)] public static extern IntPtr SendMessageTimeout(IntPtr h,uint msg,UIntPtr wp,string lp,uint flags,uint timeout,out UIntPtr result);
 [DllImport("user32.dll",CharSet=CharSet.Unicode,SetLastError=true)] public static extern IntPtr SendMessageTimeout(IntPtr h,uint msg,UIntPtr wp,System.Text.StringBuilder lp,uint flags,uint timeout,out UIntPtr result);
 [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h,uint msg,UIntPtr wp,IntPtr lp);
 public static uint Pid(IntPtr h){uint p;GetWindowThreadProcessId(h,out p);return p;}
 public static bool SetText(IntPtr h,string text){UIntPtr r;return SendMessageTimeout(h,12,UIntPtr.Zero,text,2,2000,out r)!=IntPtr.Zero && r!=UIntPtr.Zero;}
 public static string ReadText(IntPtr h){var b=new System.Text.StringBuilder(4096);UIntPtr r;if(SendMessageTimeout(h,13,(UIntPtr)4096,b,2,2000,out r)==IntPtr.Zero)throw new InvalidOperationException("READ_TEXT_TIMEOUT");return b.ToString();}
 [StructLayout(LayoutKind.Sequential)] public struct POINT {public int X;public int Y;}
}
'@
$AE=[System.Windows.Automation.AutomationElement]
$Scope=[System.Windows.Automation.TreeScope]::Descendants
$Root=$AE::RootElement
function Wait-For([scriptblock]$Check,[int]$Seconds,[string]$Why){
 $end=[DateTime]::UtcNow.AddSeconds($Seconds)
 do{$v=& $Check;if($v){return $v};Start-Sleep -Milliseconds 300}while([DateTime]::UtcNow -lt $end)
 throw $Why
}
function Find-Name($Parent,[string]$Name){
 $condition=[System.Windows.Automation.PropertyCondition]::new($AE::NameProperty,$Name)
 return $Parent.FindFirst($Scope,$condition)
}
function Dump-Tree($Parent,[string]$Stage){
 $rows=@()
 try {
  $items=$Parent.FindAll($Scope,[System.Windows.Automation.Condition]::TrueCondition)
  foreach($e in $items){
   $c=$e.Current
   if($c.ClassName -notin @('#32770','Edit','Button','ComboBox','ComboBoxEx32') -and $c.Name -notmatch '^(New project: import dataset|Start with your dataset|Choose a file(: No file chosen)?|Analyse dataset|Open|Cancel|File name:|Dataset imported and profiled successfully|Checking available projects|Project catalogue unavailable|Restoring project workspace|No projects imported yet|Switch project|ACTIVE PROJECT|Ready to explore|Dismiss notification|rapid synthetic revenue|3 records · 2 fields · rapid_synthetic_revenue\.csv|rapid_synthetic_revenue(?:\.csv)?)$'){continue}
   $name=if($c.Name -match '^(New project: import dataset|Start with your dataset|Choose a file(: No file chosen)?|Analyse dataset|Open|Cancel|File name:|Dataset imported and profiled successfully|Checking available projects|Project catalogue unavailable|Restoring project workspace|No projects imported yet|Switch project|ACTIVE PROJECT|Ready to explore|Dismiss notification|rapid synthetic revenue|3 records · 2 fields · rapid_synthetic_revenue\.csv|rapid_synthetic_revenue(?:\.csv)?)$'){$c.Name}else{''}
   $rows+=@{name=$name;type=$c.ControlType.ProgrammaticName;class=$c.ClassName;id=$c.AutomationId;enabled=$c.IsEnabled;offscreen=$c.IsOffscreen;pid=$c.ProcessId}
   if($rows.Count -ge 30){break}
  }
  Write-Output ("RAPID_SMOKE_TREE "+$Stage+" "+(ConvertTo-Json -InputObject $rows -Depth 3 -Compress))
 } catch {Write-Output ("RAPID_SMOKE_TREE_ERROR "+$Stage+" "+$_.Exception.GetType().Name)}
}
function Find-OwnedDialog($Window,$Process){
 if(!$Window -or !$Process -or $Process.HasExited){return}
 $main=[IntPtr]$Window.Current.NativeWindowHandle
 $condition=[System.Windows.Automation.PropertyCondition]::new($AE::ClassNameProperty,'#32770')
 $matches=@()
 foreach($d in $Window.FindAll($Scope,$condition)){
  $c=$d.Current
  if($c.Name -eq 'Open' -and $c.ProcessId -eq $Process.Id -and !$c.IsOffscreen -and $c.NativeWindowHandle -ne 0){$matches+=,$d}
 }
 if($matches.Count -gt 1){throw 'AMBIGUOUS_OWNED_DIALOG'}
 if($matches.Count -eq 1){return $matches[0]}
 foreach($d in $Root.FindAll([System.Windows.Automation.TreeScope]::Children,$condition)){
  $c=$d.Current;$h=[IntPtr]$c.NativeWindowHandle
  if($c.Name -eq 'Open' -and !$c.IsOffscreen -and $h -ne [IntPtr]::Zero -and $c.ProcessId -eq $Process.Id -and [RapidNative]::GetAncestor($h,3) -eq $main){$matches+=,$d}
 }
 if($matches.Count -gt 1){throw 'AMBIGUOUS_TOPLEVEL_DIALOG'}
 if($matches.Count -eq 1){return $matches[0]}
}
function Get-OwnedNativeHandle($Control,$Dialog,$Process){
 $h=[IntPtr]$Control.Current.NativeWindowHandle
 $dh=[IntPtr]$Dialog.Current.NativeWindowHandle
 if($h -eq [IntPtr]::Zero -or $dh -eq [IntPtr]::Zero -or [RapidNative]::Pid($h) -ne $Process.Id -or [RapidNative]::Pid($dh) -ne $Process.Id -or ![RapidNative]::IsChild($dh,$h)){throw 'NATIVE_CONTROL_OWNERSHIP'}
 return $h
}
function Find-NativeButton($Dialog,[string]$Name){
 $condition=[System.Windows.Automation.PropertyCondition]::new($AE::ClassNameProperty,'Button')
 $matches=@(foreach($e in $Dialog.FindAll($Scope,$condition)){if($e.Current.Name -eq $Name -and $e.Current.IsEnabled -and !$e.Current.IsOffscreen){$e}})
 if($matches.Count -ne 1){throw 'NATIVE_BUTTON_NOT_UNIQUE'}
 return $matches[0]
}
function Invoke-NativeButton($Dialog,$Process,[string]$Name){
 $button=Find-NativeButton $Dialog $Name
 $h=Get-OwnedNativeHandle $button $Dialog $Process
 if(![RapidNative]::PostMessage($h,245,[UIntPtr]::Zero,[IntPtr]::Zero)){throw 'NATIVE_BUTTON_POST'}
}
function Set-NativeFilename($Dialog,$Process,[string]$Path){
 $condition=[System.Windows.Automation.PropertyCondition]::new($AE::ClassNameProperty,'Edit')
 $matches=@(foreach($e in $Dialog.FindAll($Scope,$condition)){if($e.Current.IsEnabled -and !$e.Current.IsOffscreen -and $e.Current.NativeWindowHandle -ne 0){$e}})
 if($matches.Count -ne 1){throw 'NATIVE_FILENAME_NOT_UNIQUE'}
 $field=$matches[0]
 $h=Get-OwnedNativeHandle $field $Dialog $Process
 if(![RapidNative]::SetText($h,$Path) -or [RapidNative]::ReadText($h) -cne $Path){throw 'NATIVE_FILENAME_VALUE'}
 Write-Output ("RAPID_SMOKE_FILENAME_SET class="+$field.Current.ClassName+" id="+$field.Current.AutomationId)
}
function Click-Owned($Control,[IntPtr]$Main){
 $r=$Control.Current.BoundingRectangle
 if($Control.Current.IsOffscreen -or $r.IsEmpty -or $r.Width -lt 1 -or $r.Height -lt 1){throw 'CONTROL_NOT_VISIBLE'}
 $x=[int]($r.X+$r.Width/2);$y=[int]($r.Y+$r.Height/2)
 [void][RapidNative]::SetForegroundWindow($Main)
 Start-Sleep -Milliseconds 250
 if([RapidNative]::GetForegroundWindow() -ne $Main){throw 'PROBE_NOT_FOREGROUND'}
 $pt=[RapidNative+POINT]::new();$pt.X=$x;$pt.Y=$y
 $hit=[RapidNative]::WindowFromPoint($pt)
 if([RapidNative]::GetAncestor($hit,2) -ne $Main){throw 'CLICK_OUTSIDE_PROBE'}
 if(![RapidNative]::SetCursorPos($x,$y)){throw 'CURSOR_SET'}
 [RapidNative]::mouse_event(2,0,0,0,[UIntPtr]::Zero)
 [RapidNative]::mouse_event(4,0,0,0,[UIntPtr]::Zero)
}
function Invoke-Control($e){
 if(!$e.Current.IsEnabled){throw 'CONTROL_DISABLED'}
 $e.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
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
function Find-VisibleName($Parent,[string]$Name){
 $condition=[System.Windows.Automation.PropertyCondition]::new($AE::NameProperty,$Name)
 foreach($e in $Parent.FindAll($Scope,$condition)){
  if($e.Current.IsEnabled -and !$e.Current.IsOffscreen){return $e}
 }
}
function Find-FileLabel($Parent){
 $condition=[System.Windows.Automation.PropertyCondition]::new($AE::NameProperty,'Choose dataset file')
 foreach($e in $Parent.FindAll($Scope,$condition)){
  $c=$e.Current
  if($c.ControlType -eq [System.Windows.Automation.ControlType]::Button -and $c.IsEnabled -and !$c.IsOffscreen -and $c.BoundingRectangle.Width -gt 1 -and $c.BoundingRectangle.Height -gt 1){return $e}
 }
}
function Find-Profile($Parent){
 # StudioHome renders the profile count and exact original filename together.
 # A catalogue option or toast alone cannot prove that the profile loaded.
 $expected='^3\s+records\s*·\s*2\s+fields\s*·\s*rapid_synthetic_revenue\.csv$'
 $items=$Parent.FindAll($Scope,[System.Windows.Automation.Condition]::TrueCondition)
 foreach($e in $items){
  $c=$e.Current
  if(!$c.IsOffscreen -and $c.Name -match $expected){return $e}
 }
}
function Assert-Source{
 if((Get-FileHash -LiteralPath $csv -Algorithm SHA256).Hash -ne $hash){throw 'SOURCE_MODIFIED'}
}
function Check-NoInference($Process){
 $children=@(Get-CimInstance Win32_Process -Filter ("ParentProcessId="+$Process.Id))
 if(@($children|Where-Object {$_.Name -eq 'pilotodin-inference.exe'}).Count){throw 'UNEXPECTED_INFERENCE'}
}
function Close-Owned($Process,$Window){
 $pending=Find-OwnedDialog $Window $Process
 if($pending){Invoke-NativeButton $pending $Process 'Cancel';Wait-For {if(!(Find-OwnedDialog $Window $Process)){$true}} 5 'DIALOG_CANCEL_NOT_SETTLED'|Out-Null}
 Close-App $Process
}
if((Test-Path (Join-Path $env:LOCALAPPDATA 'com.pilotodin.studio')) -or (Test-Path (Join-Path $env:APPDATA 'com.pilotodin.studio'))){throw 'PROFILE_EXISTS'}
$csv=Join-Path $Scratch 'rapid_synthetic_revenue.csv'
if(Test-Path -LiteralPath $csv){throw 'SYNTHETIC_SOURCE_EXISTS'}
[IO.File]::WriteAllLines($csv,@('Region,Revenue','North,20','South,40','North,60'),[Text.UTF8Encoding]::new($false))
$hash=(Get-FileHash -LiteralPath $csv -Algorithm SHA256).Hash
$app=$null;$window=$null;$engine=$null;$stage='launch';$passed=$false
try{
 $app=Start-Process -FilePath $Exe -WorkingDirectory (Split-Path $Exe) -PassThru
 $window=Main-Window $app
 $engine=Check-Engine $app
 Write-Output "RAPID_SMOKE_STARTUP desktop=$($app.Id) engine=$engine"
 $stage='navigation'
 $nav=Wait-For {Find-VisibleName $window 'New project: import dataset'} 60 'NEW_PROJECT_NOT_ACCESSIBLE'
 Dump-Tree $window 'initial'
 Click-Owned $nav ([IntPtr]$window.Current.NativeWindowHandle)
 $stage='file-control'
 $choose=Wait-For {Find-FileLabel $window} 60 'FILE_INPUT_NOT_ACCESSIBLE'
 Dump-Tree $window 'import'
 Click-Owned $choose ([IntPtr]$window.Current.NativeWindowHandle)
 $stage='file-dialog'
 $dialog=Wait-For {Find-OwnedDialog $window $app} 25 'OWNED_FILE_DIALOG_NOT_FOUND'
 Write-Output ("RAPID_SMOKE_DIALOG_OBSERVED class="+$dialog.Current.ClassName+" pid="+$dialog.Current.ProcessId)
 Dump-Tree $dialog 'dialog'
 $stage='filename'
 Set-NativeFilename $dialog $app $csv
 Invoke-NativeButton $dialog $app 'Open'
 $stage='selection'
 $analyse=Wait-For {
  $selected=Find-VisibleName $window 'Choose dataset file'
  $a=Find-VisibleName $window 'Analyse dataset'
  if($selected -and $a -and $a.Current.ControlType -eq [System.Windows.Automation.ControlType]::Button){$a}
 } 30 'SELECTED_FILE_OR_ANALYSE_NOT_READY'
 Write-Output 'RAPID_SMOKE_SELECTION_OBSERVED'
 $stage='analysis'
 Click-Owned $analyse ([IntPtr]$window.Current.NativeWindowHandle)
 $profile=Wait-For {Find-Profile $window} 90 'IMPORTED_PROFILE_NOT_OBSERVED'
 Write-Output 'RAPID_SMOKE_IMPORT_OBSERVED rows=3 columns=2 filename=rapid_synthetic_revenue.csv'
 Assert-Source
 Check-NoInference $app
 $stage='quality'
 $q=Wait-For {Find-VisibleName $window 'Quality'} 30 'QUALITY_NAV_NOT_ACCESSIBLE'
 Click-Owned $q ([IntPtr]$window.Current.NativeWindowHandle)
 Wait-For {Find-VisibleName $window 'Choose your next Quality action'} 60 'QUALITY_GUIDE_NOT_OBSERVED'|Out-Null
 Write-Output 'RAPID_SMOKE_QUALITY_READ_OBSERVED'
 $stage='overview'
 $overview=Wait-For {Find-VisibleName $window 'Overview'} 30 'OVERVIEW_NAV_NOT_ACCESSIBLE'
 Click-Owned $overview ([IntPtr]$window.Current.NativeWindowHandle)
 Wait-For {Find-Profile $window} 60 'PROFILE_RETURN_NOT_OBSERVED'|Out-Null
 $stage='close'
 Close-Owned $app $window
 Check-Exited $engine
 Write-Output 'RAPID_SMOKE_CLOSE_OBSERVED'
 $app=$null;$window=$null;$engine=$null
 $stage='relaunch'
 $app=Start-Process -FilePath $Exe -WorkingDirectory (Split-Path $Exe) -PassThru
 $window=Main-Window $app
 $engine=Check-Engine $app
 $stage='reopen'
 $profile=Wait-For {Find-Profile $window} 90 'SAVED_PROFILE_NOT_OBSERVED'
 Write-Output 'RAPID_SMOKE_SAVED_PROFILE_OBSERVED rows=3 columns=2 filename=rapid_synthetic_revenue.csv'
 Assert-Source
 Check-NoInference $app
 $stage='final-close'
 Close-Owned $app $window
 Check-Exited $engine
 Assert-Source
 $ownedPaths=@($Exe,(Join-Path (Split-Path $Exe) 'pilotodin-engine.exe'),(Join-Path (Split-Path $Exe) 'pilotodin-inference.exe'))
 Wait-For {if(!@(Get-CimInstance Win32_Process|Where-Object {$_.ExecutablePath -in $ownedPaths}).Count){$true}} 20 'EXACT_PATH_PROCESSES_NOT_SETTLED'|Out-Null
 Write-Output 'RAPID_SMOKE_EXACT_PATH_SETTLED'
 $passed=$true
 Write-Output 'RAPID_SMOKE_REOPEN_PASS source_unchanged=true direct_inference_child_not_observed=true'
}catch{
 Write-Output ("RAPID_SMOKE_FAILURE stage="+$stage+" reason="+$_.Exception.Message)
 if($window){Dump-Tree $window 'failure'}
 throw
}finally{
 if(!$passed -and $app -and !$app.HasExited){
  try{
   if(!$window){$app.Refresh();if($app.MainWindowHandle -ne 0){$window=$AE::FromHandle($app.MainWindowHandle)}}
   if($window){Close-Owned $app $window}else{Close-App $app}
   Write-Output 'RAPID_SMOKE_FAILURE_CLOSE_OBSERVED'
  }catch{Write-Output ("RAPID_SMOKE_FAILURE_CLOSE_UNVERIFIED "+$_.Exception.Message)}
 }
 if(!$passed -and $engine){
  try{Check-Exited $engine;Write-Output 'RAPID_SMOKE_FAILURE_ENGINE_EXIT_OBSERVED'}catch{Write-Output 'RAPID_SMOKE_FAILURE_ENGINE_EXIT_UNVERIFIED'}
 }
}
