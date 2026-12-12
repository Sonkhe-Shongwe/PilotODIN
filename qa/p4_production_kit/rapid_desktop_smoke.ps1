param([Parameter(Mandatory=$true)][string]$Exe,[Parameter(Mandatory=$true)][string]$Scratch)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class RapidNative {
 [StructLayout(LayoutKind.Sequential)] public struct RECT {public int Left;public int Top;public int Right;public int Bottom;}
 [DllImport("user32.dll",SetLastError=true)] public static extern bool GetClientRect(IntPtr hwnd,out RECT r);
 [DllImport("user32.dll")] static extern bool ClientToScreen(IntPtr hwnd,ref POINT p);
 [DllImport("user32.dll")] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr value);
 [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr hwnd);
 [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hwnd);
 [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hwnd);
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hwnd,int cmd);
 public static int[] ClientSize(IntPtr h) {
  IntPtr old=SetThreadDpiAwarenessContext(new IntPtr(-4));
  if(old==IntPtr.Zero)throw new InvalidOperationException("DPI_CONTEXT");
  try {RECT r;if(!GetClientRect(h,out r))throw new InvalidOperationException("GET_CLIENT_RECT");return new int[]{r.Right-r.Left,r.Bottom-r.Top};}
  finally {SetThreadDpiAwarenessContext(old);}
 }
 public static int[] ClickChecked(IntPtr h,uint pid,int x,int y,int w,int height) { return InputChecked(h,pid,x,y,w,height,0); }
 public static int[] WheelChecked(IntPtr h,uint pid,int x,int y,int w,int height,int delta) {
  if(delta!=120 && delta!=-120)throw new InvalidOperationException("WHEEL_SCOPE");
  return InputChecked(h,pid,x,y,w,height,delta);
 }
 private static int[] InputChecked(IntPtr h,uint pid,int x,int y,int w,int height,int wheel) {
  IntPtr old=SetThreadDpiAwarenessContext(new IntPtr(-4));
  if(old==IntPtr.Zero)throw new InvalidOperationException("DPI_CONTEXT");
  try {
   if(!IsWindow(h)||!IsWindowVisible(h)||IsIconic(h)||Pid(h)!=pid||GetAncestor(h,2)!=h||GetForegroundWindow()!=h)throw new InvalidOperationException("WINDOW_IDENTITY_STATE");
   RECT r;if(!GetClientRect(h,out r))throw new InvalidOperationException("GET_CLIENT_RECT");
   int cw=r.Right-r.Left,ch=r.Bottom-r.Top;
   if(cw<=0||ch<=0||Math.Abs(cw-w)>2||Math.Abs(ch-height)>2||x<0||y<0||x>=cw||y>=ch)throw new InvalidOperationException("CLIENT_VIEWPORT_MISMATCH");
   POINT pt=new POINT{X=x,Y=y};
   if(!ClientToScreen(h,ref pt)||GetAncestor(WindowFromPoint(pt),2)!=h)throw new InvalidOperationException("CLICK_OUTSIDE_PROBE");
   if(!SetCursorPos(pt.X,pt.Y))throw new InvalidOperationException("CURSOR_SET");
   if(wheel==0){mouse_event(2,0,0,0,UIntPtr.Zero);mouse_event(4,0,0,0,UIntPtr.Zero);}
   else mouse_event(0x0800,0,0,unchecked((uint)wheel),UIntPtr.Zero);
   return new int[]{cw,ch};
  }finally{SetThreadDpiAwarenessContext(old);}
 }
 [DllImport("user32.dll",SetLastError=true)] public static extern IntPtr SendMessageTimeout(IntPtr h,uint m,UIntPtr wp,IntPtr lp,uint flags,uint timeout,out UIntPtr result);
 public static bool Responsive(IntPtr h){UIntPtr r;return SendMessageTimeout(h,0,UIntPtr.Zero,IntPtr.Zero,3,1500,out r)!=IntPtr.Zero;}

 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hwnd);
 [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y);
 [DllImport("user32.dll")] public static extern void mouse_event(uint f,uint x,uint y,uint data,UIntPtr extra);
 [DllImport("user32.dll")] static extern void keybd_event(byte vk,byte scan,uint flags,UIntPtr extra);
 public static void KeyChecked(IntPtr h,uint pid,byte key){
  if(key!=0x24 && key!=0x23 && key!=0x0D)throw new InvalidOperationException("KEY_SCOPE");
  if(!IsWindow(h)||!IsWindowVisible(h)||IsIconic(h)||Pid(h)!=pid||GetAncestor(h,2)!=h||GetForegroundWindow()!=h)throw new InvalidOperationException("KEY_WINDOW_SCOPE");
  keybd_event(key,0,0,UIntPtr.Zero);keybd_event(key,0,2,UIntPtr.Zero);
 }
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
 // Real Unicode keyboard input, scoped to the owned foreground dialog and its focused edit.
 [StructLayout(LayoutKind.Sequential)] struct GUIINFO {
  public uint cbSize, flags;
  public IntPtr active, focus, capture, menuOwner, moveSize, caret;
  public RECT caretRect;
 }
 [StructLayout(LayoutKind.Sequential)] struct KEYINPUT {
  public ushort vk, scan; public uint flags, time; public UIntPtr extra;
 }
 [StructLayout(LayoutKind.Sequential)] struct MOUSEINPUT {
  public int dx, dy; public uint mouseData, flags, time; public UIntPtr extra;
 }
 [StructLayout(LayoutKind.Sequential)] struct HARDWAREINPUT { public uint msg; public ushort low, high; }
 [StructLayout(LayoutKind.Explicit)] struct INPUTUNION {
  [FieldOffset(0)] public KEYINPUT ki;
  [FieldOffset(0)] public MOUSEINPUT mi;
  [FieldOffset(0)] public HARDWAREINPUT hi;
 }
 [StructLayout(LayoutKind.Sequential)] struct INPUT { public uint type; public INPUTUNION data; }
 [DllImport("user32.dll",SetLastError=true)] static extern bool GetGUIThreadInfo(uint thread,ref GUIINFO info);
 [DllImport("user32.dll",SetLastError=true)] static extern uint SendInput(uint count,INPUT[] inputs,int size);
 static INPUT Keyboard(ushort vk,ushort scan,uint flags) {
  INPUT i=new INPUT(); i.type=1; i.data.ki=new KEYINPUT{vk=vk,scan=scan,flags=flags}; return i;
 }
 static bool OwnsFocus(IntPtr dialog,IntPtr edit,uint pid) {
  if(!IsWindow(dialog)||!IsWindow(edit)||!IsWindowVisible(dialog)||Pid(dialog)!=pid||
     Pid(edit)!=pid||!IsChild(dialog,edit)||GetForegroundWindow()!=dialog)return false;
  uint owner; uint thread=GetWindowThreadProcessId(edit,out owner);
  GUIINFO info=new GUIINFO(); info.cbSize=(uint)Marshal.SizeOf(typeof(GUIINFO));
  return thread!=0&&owner==pid&&GetGUIThreadInfo(thread,ref info)&&info.focus==edit;
 }
 public static bool TypeFilename(IntPtr dialog,IntPtr edit,uint pid,string path) {
  if(String.IsNullOrEmpty(path)||path.Length>1024||!OwnsFocus(dialog,edit,pid))return false;
  foreach(char c in path)if(Char.IsControl(c))return false;
  var keys=new System.Collections.Generic.List<INPUT>();
  keys.Add(Keyboard(0x11,0,0)); keys.Add(Keyboard(0x41,0,0));
  keys.Add(Keyboard(0x41,0,2)); keys.Add(Keyboard(0x11,0,2));
  foreach(char c in path){keys.Add(Keyboard(0,(ushort)c,4));keys.Add(Keyboard(0,(ushort)c,6));}
  INPUT[] data=keys.ToArray();
  int size=Marshal.SizeOf(typeof(INPUT));
  if(size!=(IntPtr.Size==8?40:28)||!OwnsFocus(dialog,edit,pid))return false;
  return SendInput((uint)data.Length,data,size)==(uint)data.Length;
 }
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
function Assert-Window([IntPtr]$Handle,$Process){
 if($Process.HasExited -or $Handle -eq [IntPtr]::Zero -or ![RapidNative]::IsWindow($Handle) -or [RapidNative]::Pid($Handle) -ne $Process.Id -or [RapidNative]::GetAncestor($Handle,2) -ne $Handle -or ![RapidNative]::IsWindowVisible($Handle)){throw 'WITNESS_WINDOW_IDENTITY'}
}
function Main-Window($Process) {
 return Wait-For {
  $Process.Refresh()
  if($Process.HasExited){throw 'DESKTOP_EXITED'}
  if(Test-Path -LiteralPath $stderr){
   $line=Get-Content -LiteralPath $stderr -ErrorAction SilentlyContinue | Where-Object {$_ -match '^RAPID_WITNESS_HWND [0-9]{1,20}$'} | Select-Object -Last 1
   if($line -match '^RAPID_WITNESS_HWND ([0-9]{1,20})$'){
    $h=[IntPtr]([long]$Matches[1])
    if([RapidNative]::IsWindow($h) -and [RapidNative]::Pid($h) -eq $Process.Id -and [RapidNative]::GetAncestor($h,2) -eq $h -and [RapidNative]::IsWindowVisible($h)){$h}
   }
  }
 } 100 'EXPLICIT_MAIN_WINDOW_NOT_OBSERVED'
}
function Restore-Owned([IntPtr]$Handle,$Process){
 Assert-Window $Handle $Process
 $before=[RapidNative]::ClientSize($Handle)
 Write-Output ("RAPID_SMOKE_WINDOW_STATE iconic="+[RapidNative]::IsIconic($Handle)+" client="+$before[0]+"x"+$before[1]+" process_handle_match="+($Process.MainWindowHandle -eq $Handle))
 if([RapidNative]::IsIconic($Handle)){
  [void][RapidNative]::ShowWindow($Handle,9)
  Wait-For {if(![RapidNative]::IsIconic($Handle)){$true}} 5 'RESTORE_NOT_OBSERVED'|Out-Null
 }
 $after=Wait-For {$size=[RapidNative]::ClientSize($Handle);if($size[0] -gt 0 -and $size[1] -gt 0){[pscustomobject]@{W=$size[0];H=$size[1]}}} 5 'CLIENT_EMPTY_AFTER_RESTORE'
 Write-Output ("RAPID_SMOKE_WINDOW_READY client="+$after.W+"x"+$after.H)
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
function Read-Markers([string]$Prefix,[string[]]$Allowed){
 if(!(Test-Path -LiteralPath $stderr)){return @()}
 return @(Get-Content -LiteralPath $stderr -ErrorAction SilentlyContinue | ForEach-Object {
  if($_ -cmatch ('^'+$Prefix+' ([a-z][a-z0-9_]+)$') -and $Matches[1] -cin $Allowed){$Matches[1]}
 })
}
function Boot-Stages {Read-Markers 'RAPID_BOOT_STAGE' $allowed}
function Close-Stages {Read-Markers 'RAPID_CLOSE_STAGE' $closeAllowed}
function Report-Markers {
 $stages=@(Boot-Stages)
 foreach($name in $allowed){Write-Output ("RAPID_SMOKE_BOOT "+$name+"="+($name -in $stages))}
 Write-Output ("RAPID_SMOKE_EXPORT_STAGE_SEQUENCE "+((@($stages|Where-Object {$_ -like 'export_*'})) -join ','))
 Write-Output ("RAPID_SMOKE_QUALITY_STAGE_SEQUENCE "+((@($stages|Where-Object {$_ -like 'quality_*'})) -join ','))
 $close=@(Close-Stages)
 foreach($name in $closeAllowed){Write-Output ("RAPID_SMOKE_CLOSE_STAGE "+$name+"="+($name -in $close))}
 Write-Output ("RAPID_SMOKE_CLOSE_SEQUENCE "+($close -join ','))
}
function Target-Bounds([string]$Target) {
 if($Target -notin @('home','file','analyse','q_nav','q_review','q_cancel','q_approve0','q_approve1','q_approve2','q_history','q_undo','q_restore1','q_scroll','q_overview','q_export_version3','q_export_format_csv','q_export_csv3','q_export_xlsx0')){throw 'TARGET_SCOPE'}
 if(!(Test-Path -LiteralPath $stderr)){return}
 $pattern='^RAPID_TARGET_BOUNDS '+$Target+' ([0-9]{1,5}) ([0-9]{1,5}) ([0-9]{1,5}) ([0-9]{1,5}) ([0-9]{1,5}) ([0-9]{1,5})$'
 $lines=@(Get-Content -LiteralPath $stderr -ErrorAction SilentlyContinue | Where-Object {$_ -match $pattern})
 if($lines.Count -and $lines[-1] -match $pattern){
  [pscustomobject]@{X=[int]$Matches[1];Y=[int]$Matches[2];W=[int]$Matches[3];H=[int]$Matches[4];NW=[int]$Matches[5];NH=[int]$Matches[6];Count=$lines.Count;Target=$Target}
 }
}
function Fresh-Bounds([IntPtr]$Main,[string]$Target,[int]$Seconds=15){
 Restore-Owned $Main $app | Write-Host
 [void][RapidNative]::SetForegroundWindow($Main)
 Start-Sleep -Milliseconds 250
 if([RapidNative]::GetForegroundWindow() -ne $Main){throw 'PROBE_NOT_FOREGROUND'}
 $previous=Target-Bounds $Target
 $count=if($previous){$previous.Count}else{0}
 return Wait-For { $next=Target-Bounds $Target;if($next -and $next.Count -gt $count){$next} } $Seconds ('FRESH_TARGET_NOT_OBSERVED_'+$Target)
}
function Click-Target([IntPtr]$Main,$Bounds){
 if(!$Bounds){throw 'TARGET_GEOMETRY_MISSING'}
 Assert-Window $Main $app
 $native=[RapidNative]::ClientSize($Main)
 Write-Output ("RAPID_SMOKE_TARGET_GEOMETRY target="+$Bounds.Target+" dom="+$Bounds.W+"x"+$Bounds.H+" tauri="+$Bounds.NW+"x"+$Bounds.NH+" client="+$native[0]+"x"+$native[1])
 if([Math]::Abs($native[0]-$Bounds.NW) -gt 2 -or [Math]::Abs($native[1]-$Bounds.NH) -gt 2){throw 'TAURI_CLIENT_MISMATCH'}
 $clicked=[RapidNative]::ClickChecked($Main,[uint32]$app.Id,$Bounds.X,$Bounds.Y,$Bounds.W,$Bounds.H)
 Write-Output ("RAPID_SMOKE_CHECKED_CLICK target="+$Bounds.Target+" client="+$clicked[0]+"x"+$clicked[1])
}
function Send-OwnedClose([IntPtr]$Handle,$Process){
 Assert-Window $Handle $Process
 if(![RapidNative]::PostMessage($Handle,16,[UIntPtr]::Zero,[IntPtr]::Zero)){throw 'NATIVE_CLOSE_REQUEST_NOT_SENT'}
}
function Retry-Close($Process,[IntPtr]$Handle){
 # One request to the pinned owned window. A normal shutdown may destroy
 # the HWND before the process exits; do not send a duplicate in that gap.
 Send-OwnedClose $Handle $Process
 $end=[DateTime]::UtcNow.AddSeconds(65);$interruptedRetry=$false
 while(!$Process.WaitForExit(500) -and [DateTime]::UtcNow -lt $end){
  if(!$interruptedRetry -and 'worker_stop_interrupted_retry' -in @(Close-Stages)){
   if(!$Process.HasExited -and [RapidNative]::IsWindow($Handle) -and [RapidNative]::Pid($Handle) -eq $Process.Id -and [RapidNative]::GetAncestor($Handle,2) -eq $Handle -and [RapidNative]::IsWindowVisible($Handle)){
    $interruptedRetry=$true
    Send-OwnedClose $Handle $Process
    Write-Output 'RAPID_SMOKE_INTERRUPTED_SHUTDOWN_RETRY_SENT'
   }
  }
 }
 if(!$Process.HasExited){throw 'NATIVE_CLOSE_NOT_SETTLED'}
 if($Process.ExitCode -ne 0){throw 'DESKTOP_EXIT_NONZERO'}
}
function Engine-Settled {
 $expected=Join-Path (Split-Path $Exe) 'pilotodin-engine.exe'
 $matches=@(Get-CimInstance Win32_Process -Filter "Name='pilotodin-engine.exe'"|Where-Object {$_.ExecutablePath -ceq $expected})
 return $matches.Count -eq 0
}

$allowed=@('starting','startup_close_ready','engine_health_ready','startup_failed','workspace_handoff','workspace_close_ready','home_control_missing','home_control_blocked','home_trusted_click','importer_open','synthetic_profile_visible','quality_guide_visible','catalog_loading','catalog_failed','catalog_ready','witness_observer_error')
$closeAllowed=@('os_request','event_emit_ok','event_emit_error','ticket_polled','resolution_received','approved','denied','worker_stop_begin','worker_stop_ok','worker_stop_error','worker_stop_interrupted_retry','destroy_ok','destroy_error','run_exit')
if($env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:GITHUB_REPOSITORY -cne 'Sonkhe-Shongwe/PilotODIN' -or $env:GITHUB_REF -cne 'refs/heads/qa/standing-hosted-engineering'){throw 'WITNESS_HOST_SCOPE'}
if((Test-Path (Join-Path $env:LOCALAPPDATA 'com.pilotodin.studio')) -or (Test-Path (Join-Path $env:APPDATA 'com.pilotodin.studio'))){throw 'PROFILE_EXISTS'}
$csv=Join-Path $Scratch 'rapid_synthetic_revenue.csv'
if(Test-Path -LiteralPath $csv){throw 'SYNTHETIC_SOURCE_EXISTS'}
[IO.File]::WriteAllLines($csv,@('Region,Revenue','North,20','South,40','North,60'),[Text.UTF8Encoding]::new($false))
$hash=(Get-FileHash -LiteralPath $csv -Algorithm SHA256).Hash
function Start-Session([string]$Name){
 $script:stderr=Join-Path $Scratch ($Name+'-stderr.log')
 $script:stdout=Join-Path $Scratch ($Name+'-stdout.log')
 if((Test-Path $stderr) -or (Test-Path $stdout)){throw 'LOG_SCOPE'}
 $script:app=Start-Process -FilePath $Exe -WorkingDirectory (Split-Path $Exe) -RedirectStandardError $stderr -RedirectStandardOutput $stdout -PassThru
 $script:h=Main-Window $app
 $script:window=$AE::FromHandle($h)
 Assert-Window $h $app
 Restore-Owned $h $app
 if(![RapidNative]::Responsive($h)){throw 'NATIVE_MESSAGE_TIMEOUT'}
 Wait-For {if('workspace_close_ready' -in @(Boot-Stages) -or 'startup_failed' -in @(Boot-Stages)){$true}} 65 'BOOT_MARKERS_INCOMPLETE'|Out-Null
 if('startup_failed' -in @(Boot-Stages) -or 'engine_health_ready' -notin @(Boot-Stages) -or 'workspace_close_ready' -notin @(Boot-Stages)){throw 'WORKSPACE_BOOT_UNVERIFIED'}
 $script:engine=Check-Engine $app
 Write-Output ("RAPID_SMOKE_STARTUP desktop="+$app.Id+" engine="+$engine)
}
function Finish-Session{
 $script:closeAttempted=$true
 Retry-Close $app $h
 Check-Exited $engine
 Wait-For {if(Engine-Settled){$true}} 20 'EXACT_PATH_ENGINES_NOT_SETTLED'|Out-Null
 Report-Markers
}
$app=$null;$window=$null;$engine=$null;$h=[IntPtr]::Zero;$stage='launch';$closeAttempted=$false;$passed=$false
try{
 Start-Session 'first'
 $stage='navigation'
 $first=Wait-For {if(Target-Bounds 'file'){'file'}elseif(Target-Bounds 'home'){'home'}} 30 'IMPORT_TARGET_NOT_OBSERVED'
 if($first -eq 'home'){
  Click-Target $h (Fresh-Bounds $h 'home')
  Wait-For {if('home_trusted_click' -in @(Boot-Stages)){$true}} 10 'HOME_TRUSTED_CLICK_NOT_OBSERVED'|Out-Null
 }
 $stage='file-control'
 Click-Target $h (Fresh-Bounds $h 'file')
 $stage='file-dialog'
 $dialog=Wait-For {Find-OwnedDialog $window $app} 25 'OWNED_FILE_DIALOG_NOT_FOUND'
 Set-NativeFilename $dialog $app $csv
 Invoke-NativeButton $dialog $app 'Open'
 $stage='analysis'
 Click-Target $h (Fresh-Bounds $h 'analyse')
 Wait-For {if('synthetic_profile_visible' -in @(Boot-Stages)){$true}} 90 'IMPORTED_PROFILE_NOT_OBSERVED'|Out-Null
 Assert-Source
 Check-NoInference $app
 Write-Output 'RAPID_SMOKE_IMPORT_OBSERVED rows=3 columns=2 filename=rapid_synthetic_revenue.csv'
 $stage='quality'
 Click-Target $h (Fresh-Bounds $h 'q_nav')
 Wait-For {if('quality_guide_visible' -in @(Boot-Stages)){$true}} 60 'QUALITY_GUIDE_NOT_OBSERVED'|Out-Null
 Write-Output 'RAPID_SMOKE_QUALITY_READ_OBSERVED'
 $stage='home-return'
 $previous=@(Boot-Stages|Where-Object {$_ -eq 'synthetic_profile_visible'}).Count
 Click-Target $h (Fresh-Bounds $h 'q_overview')
 Wait-For {if(@(Boot-Stages|Where-Object {$_ -eq 'synthetic_profile_visible'}).Count -gt $previous){$true}} 60 'PROFILE_RETURN_NOT_OBSERVED'|Out-Null
 $stage='close'
 Finish-Session
 Write-Output 'RAPID_SMOKE_CLOSE_OBSERVED'
 $app=$null;$window=$null;$engine=$null;$h=[IntPtr]::Zero;$closeAttempted=$false
 $stage='reopen'
 Start-Session 'reopen'
 Wait-For {if('synthetic_profile_visible' -in @(Boot-Stages)){$true}} 90 'SAVED_PROFILE_NOT_OBSERVED'|Out-Null
 Assert-Source
 Check-NoInference $app
 Write-Output 'RAPID_SMOKE_SAVED_PROFILE_OBSERVED rows=3 columns=2 filename=rapid_synthetic_revenue.csv'
 $stage='final-close'
 Finish-Session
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
 if(!$passed -and $app -and !$app.HasExited -and !$closeAttempted -and $h -ne [IntPtr]::Zero){
  try{
   if($window){$pending=Find-OwnedDialog $window $app;if($pending){Invoke-NativeButton $pending $app 'Cancel';Wait-For {if(!(Find-OwnedDialog $window $app)){$true}} 5 'DIALOG_CANCEL_NOT_SETTLED'|Out-Null}}
   $closeAttempted=$true
   Retry-Close $app $h
   Write-Output 'RAPID_SMOKE_FAILURE_CLOSE_OBSERVED'
  }catch{Write-Output ("RAPID_SMOKE_FAILURE_CLOSE_UNVERIFIED "+$_.Exception.Message)}
 }
 if(!$passed -and $engine){try{Check-Exited $engine;Write-Output 'RAPID_SMOKE_FAILURE_ENGINE_EXIT_OBSERVED'}catch{Write-Output 'RAPID_SMOKE_FAILURE_ENGINE_EXIT_UNVERIFIED'}}
 if(!$passed -and $stderr){Report-Markers}
}
