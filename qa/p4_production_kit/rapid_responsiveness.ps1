param([Parameter(Mandatory=$true)][string]$Exe,[Parameter(Mandatory=$true)][string]$Scratch)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class RapidNative {
 [StructLayout(LayoutKind.Sequential)] public struct RECT {public int Left;public int Top;public int Right;public int Bottom;}
 [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr hwnd,out RECT r);
 [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr hwnd,ref POINT p);
 [DllImport("user32.dll")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr value);
 [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hwnd);
 [DllImport("user32.dll",SetLastError=true)] public static extern IntPtr SendMessageTimeout(IntPtr h,uint m,UIntPtr wp,IntPtr lp,uint flags,uint timeout,out UIntPtr result);
 public static bool Responsive(IntPtr h){UIntPtr r;return SendMessageTimeout(h,0,UIntPtr.Zero,IntPtr.Zero,3,1500,out r)!=IntPtr.Zero;}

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
 $condition=[System.Windows.Automation.PropertyCondition]::new($AE::NameProperty,'Choose a file')
 foreach($e in $Parent.FindAll($Scope,$condition)){
  $c=$e.Current
  if($c.ControlType -eq [System.Windows.Automation.ControlType]::Text -and $c.IsEnabled -and !$c.IsOffscreen -and $c.BoundingRectangle.Width -gt 1 -and $c.BoundingRectangle.Height -gt 1){return $e}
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



$stderr=Join-Path $Scratch 'native-stderr.log'
$stdout=Join-Path $Scratch 'native-stdout.log'
if((Test-Path $stderr) -or (Test-Path $stdout)){throw 'LOG_SCOPE'}
$allowed=@('starting','startup_close_ready','engine_health_ready','startup_failed','workspace_handoff','workspace_close_ready','home_control_missing','home_control_blocked','home_trusted_click','importer_open','synthetic_file_control','synthetic_analyse_control','synthetic_profile_visible')
$closeAllowed=@('os_request','event_emit_ok','event_emit_error','ticket_polled','resolution_received','approved','denied','worker_stop_begin','worker_stop_ok','worker_stop_error','worker_stop_interrupted_retry','destroy_ok','destroy_error','run_exit')
function Read-Markers([string]$Prefix,[string[]]$Allowed){
 if(!(Test-Path -LiteralPath $stderr)){return @()}
 return @(Get-Content -LiteralPath $stderr -ErrorAction SilentlyContinue | ForEach-Object {
  if($_ -match ('^'+$Prefix+' ([a-z_]+)$') -and $Matches[1] -in $Allowed){$Matches[1]}
 })
}
function Boot-Stages {Read-Markers 'RAPID_BOOT_STAGE' $allowed}
function Close-Stages {Read-Markers 'RAPID_CLOSE_STAGE' $closeAllowed}
function Report-Markers {
 $stages=@(Boot-Stages)
 foreach($name in $allowed){Write-Output ("RAPID_SMOKE_BOOT "+$name+"="+($name -in $stages))}
 $close=@(Close-Stages)
 foreach($name in $closeAllowed){Write-Output ("RAPID_SMOKE_CLOSE_STAGE "+$name+"="+($name -in $close))}
 Write-Output ("RAPID_SMOKE_CLOSE_SEQUENCE "+($close -join ','))
}
function Target-Bounds([string]$Target) {
 if($Target -notin @('home','file','analyse')){throw 'TARGET_SCOPE'}
 if(!(Test-Path -LiteralPath $stderr)){return}
 $pattern='^RAPID_TARGET_BOUNDS '+$Target+' ([0-9]{1,5}) ([0-9]{1,5}) ([0-9]{1,5}) ([0-9]{1,5}) ([0-9]{1,5}) ([0-9]{1,5})$'
 $lines=@(Get-Content -LiteralPath $stderr -ErrorAction SilentlyContinue | Where-Object {$_ -match $pattern})
 if($lines.Count -and $lines[-1] -match $pattern){
  [pscustomobject]@{X=[int]$Matches[1];Y=[int]$Matches[2];W=[int]$Matches[3];H=[int]$Matches[4];NW=[int]$Matches[5];NH=[int]$Matches[6];Count=$lines.Count;Target=$Target}
 }
}
function Fresh-Bounds([IntPtr]$Main,[string]$Target){
 [void][RapidNative]::SetForegroundWindow($Main)
 Start-Sleep -Milliseconds 250
 if([RapidNative]::GetForegroundWindow() -ne $Main){throw 'PROBE_NOT_FOREGROUND'}
 $previous=Target-Bounds $Target
 $count=if($previous){$previous.Count}else{0}
 return Wait-For { $next=Target-Bounds $Target;if($next -and $next.Count -gt $count){$next} } 15 ('FRESH_TARGET_NOT_OBSERVED_'+$Target)
}
function Click-Target([IntPtr]$Main,$Bounds){
 if(!$Bounds -or $Bounds.X -lt 0 -or $Bounds.Y -lt 0 -or $Bounds.X -ge $Bounds.W -or $Bounds.Y -ge $Bounds.H){throw 'HOME_GEOMETRY_INVALID'}
 $old=[RapidNative]::SetThreadDpiAwarenessContext([IntPtr](-4))
 if($old -eq [IntPtr]::Zero){throw 'DPI_CONTEXT_UNAVAILABLE'}
 try {
  $rect=[RapidNative+RECT]::new()
  if(![RapidNative]::GetClientRect($Main,[ref]$rect)){throw 'CLIENT_RECT'}
  $cw=$rect.Right-$rect.Left;$ch=$rect.Bottom-$rect.Top
  Write-Output ("RAPID_SMOKE_TARGET_GEOMETRY target="+$Bounds.Target+" dom="+$Bounds.W+"x"+$Bounds.H+" tauri="+$Bounds.NW+"x"+$Bounds.NH+" client="+$cw+"x"+$ch)
  if([Math]::Abs($cw-$Bounds.W) -gt 2 -or [Math]::Abs($ch-$Bounds.H) -gt 2 -or [Math]::Abs($cw-$Bounds.NW) -gt 2 -or [Math]::Abs($ch-$Bounds.NH) -gt 2){throw 'CLIENT_VIEWPORT_MISMATCH'}
  if($Bounds.X -ge $cw -or $Bounds.Y -ge $ch){throw 'TARGET_OUTSIDE_CLIENT'}
  $pt=[RapidNative+POINT]::new();$pt.X=$Bounds.X;$pt.Y=$Bounds.Y
  if(![RapidNative]::ClientToScreen($Main,[ref]$pt)){throw 'CLIENT_MAPPING'}
  [void][RapidNative]::SetForegroundWindow($Main)
  Start-Sleep -Milliseconds 250
  if([RapidNative]::GetForegroundWindow() -ne $Main){throw 'PROBE_NOT_FOREGROUND'}
  $hit=[RapidNative]::WindowFromPoint($pt)
  if([RapidNative]::GetAncestor($hit,2) -ne $Main){throw 'CLICK_OUTSIDE_PROBE'}
  if(![RapidNative]::SetCursorPos($pt.X,$pt.Y)){throw 'CURSOR_SET'}
  [RapidNative]::mouse_event(2,0,0,0,[UIntPtr]::Zero)
  [RapidNative]::mouse_event(4,0,0,0,[UIntPtr]::Zero)
 } finally {[void][RapidNative]::SetThreadDpiAwarenessContext($old)}
}
function Retry-Close($Process){
 if(!$Process.CloseMainWindow()){throw 'NATIVE_CLOSE_REQUEST_NOT_SENT'}
 if(!$Process.WaitForExit(2500)){
  if(!$Process.CloseMainWindow()){throw 'NATIVE_CLOSE_RETRY_NOT_SENT'}
  $end=[DateTime]::UtcNow.AddSeconds(65);$interruptedRetry=$false
  while(!$Process.WaitForExit(500) -and [DateTime]::UtcNow -lt $end){
   if(!$interruptedRetry -and 'worker_stop_interrupted_retry' -in @(Close-Stages)){
    $interruptedRetry=$true
    if(!$Process.CloseMainWindow()){throw 'NATIVE_INTERRUPTED_RETRY_NOT_SENT'}
    Write-Output 'RAPID_SMOKE_INTERRUPTED_SHUTDOWN_RETRY_SENT'
   }
  }
  if(!$Process.HasExited){throw 'NATIVE_CLOSE_NOT_SETTLED'}
 }
 if($Process.ExitCode -ne 0){throw 'DESKTOP_EXIT_NONZERO'}
}
function Engine-Settled {
 $expected=Join-Path (Split-Path $Exe) 'pilotodin-engine.exe'
 $matches=@(Get-CimInstance Win32_Process -Filter "Name='pilotodin-engine.exe'"|Where-Object {$_.ExecutablePath -ceq $expected})
 return $matches.Count -eq 0
}
$csv=Join-Path $Scratch 'rapid_synthetic_revenue.csv'
if(Test-Path -LiteralPath $csv){throw 'SYNTHETIC_SOURCE_EXISTS'}
[IO.File]::WriteAllLines($csv,@('Region,Revenue','North,20','South,40','North,60'),[Text.UTF8Encoding]::new($false))
$hash=(Get-FileHash -LiteralPath $csv -Algorithm SHA256).Hash
$app=$null;$window=$null;$engine=$null;$stage='launch';$closeAttempted=$false;$passed=$false
try {
 $app=Start-Process -FilePath $Exe -WorkingDirectory (Split-Path $Exe) -RedirectStandardError $stderr -RedirectStandardOutput $stdout -PassThru
 $window=Main-Window $app
 $engine=Check-Engine $app
 $h=[IntPtr]$window.Current.NativeWindowHandle
 if([RapidNative]::Pid($h) -ne $app.Id){throw 'WINDOW_IDENTITY'}
 $stage='message-loop'
 for($i=0;$i -lt 5;$i++){
  if(![RapidNative]::Responsive($h)){throw 'NATIVE_MESSAGE_TIMEOUT'}
  Start-Sleep -Seconds 1
 }
 Write-Output 'RAPID_SMOKE_NATIVE_LOOP_RESPONSIVE'
 $stage='boot-markers'
 try{Wait-For {if('workspace_close_ready' -in @(Boot-Stages) -or 'startup_failed' -in @(Boot-Stages)){$true}} 65 'BOOT_MARKERS_INCOMPLETE'|Out-Null}catch{Write-Output 'RAPID_SMOKE_BOOT_WAIT_INCOMPLETE'}
 $ready='workspace_close_ready' -in @(Boot-Stages)
 if(!$ready){throw 'WORKSPACE_BOOT_UNVERIFIED'}
 $stage='file-control'
 # A fresh empty workspace may already render the actual import form.
 # If not, use the Home action and then wait for the file target.
 $first=Wait-For {
  $file=Target-Bounds 'file'
  if($file){'file'}elseif(Target-Bounds 'home'){'home'}
 } 30 'IMPORT_TARGET_NOT_OBSERVED'
 if($first -eq 'home'){
  $stage='open-importer'
  Click-Target $h (Fresh-Bounds $h 'home')
  Wait-For {if('home_trusted_click' -in @(Boot-Stages)){$true}} 10 'HOME_TRUSTED_CLICK_NOT_OBSERVED'|Out-Null
 }
 $stage='file-control'
 Click-Target $h (Fresh-Bounds $h 'file')
 $stage='file-dialog'
 $dialog=Wait-For {Find-OwnedDialog $window $app} 25 'OWNED_FILE_DIALOG_NOT_FOUND'
 Set-NativeFilename $dialog $app $csv
 Invoke-NativeButton $dialog $app 'Open'
 $stage='analyse-control'
 Click-Target $h (Fresh-Bounds $h 'analyse')
 $stage='import-profile'
 Wait-For {if('synthetic_profile_visible' -in @(Boot-Stages)){$true}} 90 'IMPORTED_PROFILE_NOT_OBSERVED'|Out-Null
 Assert-Source
 Check-NoInference $app
 Write-Output 'RAPID_SMOKE_IMPORT_PROFILE_OBSERVED rows=3 columns=2 completeness=100.0 source_unchanged=true'
 $stage='close'
 $closeAttempted=$true
 Retry-Close $app
 Wait-For {if(Engine-Settled){$true}} 20 'ENGINE_EXIT_NOT_OBSERVED'|Out-Null
 Write-Output 'RAPID_SMOKE_CLOSE_AND_ALL_EXACT_PATH_ENGINES_SETTLED'
 Report-Markers
 $app=$null;$window=$null;$engine=$null;$closeAttempted=$false
 $stderr=Join-Path $Scratch 'native-reopen-stderr.log'
 $stdout=Join-Path $Scratch 'native-reopen-stdout.log'
 if((Test-Path $stderr) -or (Test-Path $stdout)){throw 'REOPEN_LOG_SCOPE'}
 $stage='relaunch'
 $app=Start-Process -FilePath $Exe -WorkingDirectory (Split-Path $Exe) -RedirectStandardError $stderr -RedirectStandardOutput $stdout -PassThru
 $window=Main-Window $app
 $engine=Check-Engine $app
 $stage='reopen-profile'
 Wait-For {if('workspace_close_ready' -in @(Boot-Stages) -and 'synthetic_profile_visible' -in @(Boot-Stages)){$true}} 90 'SAVED_PROFILE_NOT_OBSERVED'|Out-Null
 Assert-Source
 Check-NoInference $app
 Write-Output 'RAPID_SMOKE_REOPEN_PROFILE_OBSERVED rows=3 columns=2 completeness=100.0 source_unchanged=true'
 $stage='final-close'
 $closeAttempted=$true
 Retry-Close $app
 Wait-For {if(Engine-Settled){$true}} 20 'REOPEN_ENGINE_EXIT_NOT_OBSERVED'|Out-Null
 Assert-Source
 Write-Output 'RAPID_SMOKE_JOURNEY_PASS both_sessions_closed=true source_unchanged=true'
 $passed=$true
} catch {
 Write-Output ("RAPID_SMOKE_FAILURE stage="+$stage+" reason="+$_.Exception.Message)
 throw
} finally {
 if(!$passed -and !$closeAttempted -and $app -and !$app.HasExited){
  try {
   if($window -and [RapidNative]::Responsive([IntPtr]$window.Current.NativeWindowHandle)){
    # Search for a modal only if file selection was reached; UIA tree
    # discovery on the ordinary main window is not a shutdown prerequisite.
    if($stage -eq 'file-dialog'){
     $pending=Find-OwnedDialog $window $app
     if($pending){Invoke-NativeButton $pending $app 'Cancel';Wait-For {if(!(Find-OwnedDialog $window $app)){$true}} 5 'DIALOG_CANCEL_NOT_SETTLED'|Out-Null}
    }
    $closeAttempted=$true
    Retry-Close $app
    Wait-For {if(Engine-Settled){$true}} 20 'ENGINE_EXIT_NOT_OBSERVED'|Out-Null
    Write-Output 'RAPID_SMOKE_FAILURE_CLOSE_AND_ENGINES_SETTLED'
   }else{Write-Output 'RAPID_SMOKE_FAILURE_NATIVE_NOT_RESPONDING'}
  }catch{Write-Output ('RAPID_SMOKE_FAILURE_CLOSE_UNVERIFIED '+$_.Exception.GetType().Name+' '+$_.Exception.Message)}
 }
 Report-Markers
}
