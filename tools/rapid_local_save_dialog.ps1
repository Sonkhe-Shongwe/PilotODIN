param([Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-f]{40}$')][string]$ExpectedHead)
# Positive WinForms common Save As diagnostic; no PilotODIN, WebView, engine or model launch.
# LOCAL-SAVE-02: real focused keyboard input instead of WM_SETTEXT; retain exact Save-button helper.
$ErrorActionPreference='Stop'
$repo=Split-Path -Parent $PSScriptRoot
function Git-Text {
 $v=& git -C $repo @args
 if($LASTEXITCODE -ne 0){throw 'GIT_FAILED'}
 return ($v -join [Environment]::NewLine).Trim()
}
function Plain-Directory([string]$Path){
 $item=Get-Item -LiteralPath $Path -Force
 if(!$item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'DIRECTORY_SCOPE'}
}
if($env:OS -ne 'Windows_NT' -or (Git-Text rev-parse HEAD) -cne $ExpectedHead -or (Git-Text branch --show-current) -cne 'feature/live-dev-workspace-20261023' -or (Git-Text status --porcelain)){throw 'CHECKOUT_SCOPE'}
Plain-Directory $repo
$local=Join-Path $repo '.pilotodin-local'
Plain-Directory $local
$desktop=Join-Path $local 'desktop'
Plain-Directory $desktop
$generation=1
do{
 $run='save-dialog-{0:D3}' -f $generation
 $scratch=Join-Path $desktop $run
 $generation++
}while(Test-Path -LiteralPath $scratch)
$ignored=& git -C $repo check-ignore ('.pilotodin-local/desktop/'+$run+'/summary.json')
if($LASTEXITCODE -ne 0 -or !$ignored){throw 'SCRATCH_NOT_IGNORED'}
New-Item -ItemType Directory -Path $scratch -ErrorAction Stop|Out-Null
Plain-Directory $scratch
$utf8=[Text.UTF8Encoding]::new($false)
$summary=[ordered]@{schema=1;scope='LOCAL_SYNTHETIC_POSITIVE_SAVE_DIALOG';sourceHead=$ExpectedHead;status='FAIL';checks=[ordered]@{};nativeDesktopVerified=$false;releaseQualified=$false}
$timer=[Diagnostics.Stopwatch]::StartNew()
$stage='dialog_setup';$child=$null;$window=$null
$dest=Join-Path $scratch 'rapid_positive.csv'
$hostScript=Join-Path $scratch 'fixture.ps1'
$title='Save PilotODIN cleaned dataset (new file only)'
$expected=[Text.Encoding]::ASCII.GetBytes(('Region,Revenue'+[char]10+'North,20'+[char]10))
try {
 # The fixture independently receives the returned filename and publishes only fixed synthetic bytes
 # at the one newly allocated path. FileMode.CreateNew forbids overwrite.
 $childSource=@'
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$dir=$PSScriptRoot
$destination=Join-Path $dir 'rapid_positive.csv'
$utf8=[Text.UTF8Encoding]::new($false)
[Windows.Forms.Application]::EnableVisualStyles()
$form=New-Object Windows.Forms.Form
$form.Text='PilotODIN synthetic Save fixture'
$form.Width=600
$form.Height=360
$form.StartPosition='CenterScreen'
$form.Add_Shown({
 try{
  [IO.File]::WriteAllText((Join-Path $dir 'window.txt'),$form.Handle.ToInt64().ToString(),$utf8)
  $save=New-Object Windows.Forms.SaveFileDialog
  try{
   $save.Title='Save PilotODIN cleaned dataset (new file only)'
   $save.InitialDirectory=$dir
   $save.FileName='rapid_default.csv'
   $save.Filter='CSV dataset (*.csv)|*.csv'
   $save.AutoUpgradeEnabled=$true
   $save.OverwritePrompt=$true
   $result=$save.ShowDialog($form)
   if($result -ne [Windows.Forms.DialogResult]::OK){
    [IO.File]::WriteAllText((Join-Path $dir 'result.txt'),'CANCELLED',$utf8)
    return
   }
   $returned=[IO.Path]::GetFullPath($save.FileName)
   $comparison=[StringComparison]::OrdinalIgnoreCase
   $kind='OTHER_PATH'
   if([string]::Equals($returned,$destination,$comparison)){$kind='EXPECTED_PATH'}
   elseif([string]::Equals($returned,(Join-Path $dir 'rapid_default.csv'),$comparison)){$kind='UNCHANGED_DEFAULT'}
   elseif([string]::Equals([IO.Path]::GetFileName($returned),'rapid_positive.csv',$comparison)){$kind='EXPECTED_NAME_OTHER_DIRECTORY'}
   elseif([string]::Equals([IO.Path]::GetFileName($returned),'rapid_default.csv',$comparison)){$kind='DEFAULT_NAME_OTHER_DIRECTORY'}
   elseif([string]::Equals([IO.Path]::GetDirectoryName($returned),$dir,$comparison)){$kind='OTHER_NAME_SAME_DIRECTORY'}
   [IO.File]::WriteAllText((Join-Path $dir 'returned-class.txt'),$kind,$utf8)
   if($kind -cne 'EXPECTED_PATH'){
    [IO.File]::WriteAllText((Join-Path $dir 'result.txt'),'RETURNED_PATH_MISMATCH',$utf8)
    return
   }
   [IO.File]::WriteAllText((Join-Path $dir 'result.txt'),'ACCEPTED_EXPECTED_PATH',$utf8)
   $payload=[Text.Encoding]::ASCII.GetBytes(('Region,Revenue'+[char]10+'North,20'+[char]10))
   $stream=[IO.File]::Open($destination,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
   try{$stream.Write($payload,0,$payload.Length);$stream.Flush($true)}finally{$stream.Dispose()}
   [IO.File]::WriteAllText((Join-Path $dir 'published.txt'),'PUBLISHED',$utf8)
  }finally{$save.Dispose()}
 }catch{
  [IO.File]::WriteAllText((Join-Path $dir 'host-failure.txt'),'FIXTURE_HOST_FAILURE',$utf8)
 }finally{$form.Close()}
})
try{[Windows.Forms.Application]::Run($form)}finally{$form.Dispose()}
'@
 [IO.File]::WriteAllText($hostScript,$childSource,$utf8)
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
function Find-OwnedDialog($Window,$Process,[string]$Title='Open'){
 if($Title -cnotin @('Open','Save PilotODIN cleaned dataset (new file only)')){throw 'DIALOG_TITLE_SCOPE'}
 if(!$Window -or !$Process -or $Process.HasExited){return}
 $main=[IntPtr]$Window.Current.NativeWindowHandle
 $condition=[System.Windows.Automation.PropertyCondition]::new($AE::ClassNameProperty,'#32770')
 $matches=@()
 foreach($d in $Window.FindAll($Scope,$condition)){
  $c=$d.Current
  if($c.Name -ceq $Title -and $c.ProcessId -eq $Process.Id -and !$c.IsOffscreen -and $c.NativeWindowHandle -ne 0 -and [RapidNative]::GetAncestor([IntPtr]$c.NativeWindowHandle,3) -eq $main){$matches+=,$d}
 }
 if($matches.Count -gt 1){throw 'AMBIGUOUS_OWNED_DIALOG'}
 if($matches.Count -eq 1){return $matches[0]}
 foreach($d in $Root.FindAll([System.Windows.Automation.TreeScope]::Children,$condition)){
  $c=$d.Current;$h=[IntPtr]$c.NativeWindowHandle
  if($c.Name -ceq $Title -and !$c.IsOffscreen -and $h -ne [IntPtr]::Zero -and $c.ProcessId -eq $Process.Id -and [RapidNative]::GetAncestor($h,3) -eq $main){$matches+=,$d}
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
 $dh=[IntPtr]$Dialog.Current.NativeWindowHandle
 [void][RapidNative]::SetForegroundWindow($dh)
 $field.SetFocus()
 Start-Sleep -Milliseconds 150
 if(![RapidNative]::TypeFilename($dh,$h,[uint32]$Process.Id,$Path)){throw 'NATIVE_FILENAME_FOCUS_OR_INPUT'}
 Wait-For {if([RapidNative]::ReadText($h) -ceq $Path){$true}} 5 'NATIVE_FILENAME_VALUE'|Out-Null
 Write-Output ("RAPID_SMOKE_FILENAME_SET class="+$field.Current.ClassName+" id="+$field.Current.AutomationId)
}

 $stage='dialog_launch'
 $ps=Join-Path $PSHOME 'powershell.exe'
 if(!(Test-Path -LiteralPath $ps -PathType Leaf)){throw 'WINDOWS_POWERSHELL_REQUIRED'}
 if(Test-Path -LiteralPath $dest){throw 'DESTINATION_EXISTS'}
 $child=Start-Process -FilePath $ps -ArgumentList ('-NoProfile -STA -File "'+$hostScript+'"') -WorkingDirectory $scratch -PassThru
 $handle=Wait-For {
  $child.Refresh()
  if($child.HasExited){throw 'FIXTURE_EARLY_EXIT'}
  $f=Join-Path $scratch 'window.txt'
  if(Test-Path -LiteralPath $f){
   $raw=[IO.File]::ReadAllText($f)
   if($raw -match '^[0-9]+$'){
    $h=[IntPtr]([long]$raw)
    if([RapidNative]::IsWindow($h) -and [RapidNative]::Pid($h) -eq $child.Id -and [RapidNative]::GetAncestor($h,2) -eq $h -and [RapidNative]::IsWindowVisible($h)){$h}
   }
  }
 } 20 'FIXTURE_WINDOW_NOT_OBSERVED'
 $window=$AE::FromHandle($handle)
 $stage='dialog_ownership'
 $dialog=Wait-For {Find-OwnedDialog $window $child $title} 20 'SAVE_DIALOG_NOT_OBSERVED'
 $summary.checks.dialog_owned=$true
 $stage='dialog_filename'
 Set-NativeFilename $dialog $child $dest
 $summary.checks.filename_readback=$true
 $stage='dialog_save'
 Invoke-NativeButton $dialog $child 'Save'
 $summary.checks.save_button_posted=$true
 # Wait for actual return independent of the application observer.
 $stage='dialog_return'
 $resultFile=Join-Path $scratch 'result.txt'
 Wait-For {if(Test-Path -LiteralPath $resultFile){$true}elseif(Test-Path -LiteralPath (Join-Path $scratch 'host-failure.txt')){throw 'FIXTURE_HOST_FAILURE'}} 20 'SAVE_RETURN_NOT_OBSERVED'|Out-Null
 # Read marker contents only after the child has closed its file handle; retry a transient sharing violation.
 $result=Wait-For {try{$value=[IO.File]::ReadAllText($resultFile);if($value -cin @('CANCELLED','RETURNED_PATH_MISMATCH','ACCEPTED_EXPECTED_PATH')){$value}}catch [IO.IOException]{}} 5 'SAVE_RETURN_NOT_OBSERVED'
 if($result -cne 'CANCELLED'){
  $classFile=Join-Path $scratch 'returned-class.txt'
  $classes=@('EXPECTED_PATH','UNCHANGED_DEFAULT','EXPECTED_NAME_OTHER_DIRECTORY','DEFAULT_NAME_OTHER_DIRECTORY','OTHER_NAME_SAME_DIRECTORY','OTHER_PATH')
  $summary.returnedPathClass=Wait-For {try{$value=[IO.File]::ReadAllText($classFile);if($value -cin $classes){$value}}catch [IO.IOException]{}} 5 'SAVE_RETURN_CLASS_NOT_OBSERVED'
 }
 if($result -ceq 'CANCELLED'){throw 'SAVE_RETURN_CANCELLED'}
 if($result -cne 'ACCEPTED_EXPECTED_PATH' -or $summary.returnedPathClass -cne 'EXPECTED_PATH'){throw 'SAVE_RETURN_PATH_MISMATCH'}
 $summary.checks.returned_expected_path=$true
 $stage='dialog_publication'
 $published=Join-Path $scratch 'published.txt'
 Wait-For {if(Test-Path -LiteralPath $published){$true}elseif(Test-Path -LiteralPath (Join-Path $scratch 'host-failure.txt')){throw 'FIXTURE_HOST_FAILURE'}} 15 'SAVE_PUBLICATION_NOT_OBSERVED'|Out-Null
 Wait-For {try{if([IO.File]::ReadAllText($published) -ceq 'PUBLISHED'){$true}}catch [IO.IOException]{}} 5 'SAVE_PUBLICATION_NOT_OBSERVED'|Out-Null
 if(!(Test-Path -LiteralPath $dest -PathType Leaf)){throw 'SAVE_FILE_MISSING'}
 $item=Get-Item -LiteralPath $dest -Force
 if(($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.Length -ne $expected.Length){throw 'SAVE_FILE_BYTES'}
 if([Convert]::ToBase64String([IO.File]::ReadAllBytes($dest)) -cne [Convert]::ToBase64String($expected)){throw 'SAVE_FILE_BYTES'}
 $summary.checks.independent_new_file_bytes=$true
 $stage='dialog_settlement'
 if(!$child.WaitForExit(15000) -or $child.ExitCode -ne 0){throw 'FIXTURE_CLOSE_UNVERIFIED'}
 $summary.checks.fixture_exited=$true
 $summary.status='PASS'
}catch{
 $summary.failureStage=$stage
 $summary.failure=$_.Exception.Message
}finally{
 if($child -and !$child.HasExited -and $window){
  try{
   $pending=Find-OwnedDialog $window $child $title
   if($pending){Invoke-NativeButton $pending $child 'Cancel'}
   if($child.WaitForExit(10000) -and $child.ExitCode -eq 0){$summary.checks.fixture_exited=$true}
  }catch{}
 }
 if($child -and $child.HasExited -and $child.ExitCode -eq 0){$summary.checks.fixture_exited=$true}
 try{$summary.checks.tracked_source_unchanged=((Git-Text rev-parse HEAD) -ceq $ExpectedHead -and !(Git-Text status --porcelain))}catch{$summary.checks.tracked_source_unchanged=$false}
 if(!$summary.checks.tracked_source_unchanged){$summary.status='FAIL';$summary.failureStage='dialog_settlement';$summary.failure='CHECKOUT_CHANGED'}
 $summary.durationMs=[long]$timer.ElapsedMilliseconds
 # Do not publish raw exception text or paths.
 $allowed=@('WINDOWS_POWERSHELL_REQUIRED','DESTINATION_EXISTS','FIXTURE_EARLY_EXIT','FIXTURE_WINDOW_NOT_OBSERVED','SAVE_DIALOG_NOT_OBSERVED','AMBIGUOUS_OWNED_DIALOG','AMBIGUOUS_TOPLEVEL_DIALOG','NATIVE_CONTROL_OWNERSHIP','NATIVE_FILENAME_NOT_UNIQUE','NATIVE_FILENAME_VALUE','NATIVE_FILENAME_FOCUS_OR_INPUT','SAVE_RETURN_CLASS_NOT_OBSERVED','NATIVE_BUTTON_NOT_UNIQUE','NATIVE_BUTTON_POST','SAVE_RETURN_NOT_OBSERVED','SAVE_RETURN_CANCELLED','SAVE_RETURN_PATH_MISMATCH','FIXTURE_HOST_FAILURE','SAVE_PUBLICATION_NOT_OBSERVED','SAVE_FILE_MISSING','SAVE_FILE_BYTES','FIXTURE_CLOSE_UNVERIFIED','CHECKOUT_CHANGED')
 if($summary.failure -and $summary.failure -cnotin $allowed){$summary.failure='UNCLASSIFIED'}
 $json=$summary|ConvertTo-Json -Depth 5
 [IO.File]::WriteAllText((Join-Path $scratch 'summary.json'),$json,$utf8)
 Write-Output ('RAPID_LOCAL_SAVE_RUN desktop/'+$run)
 Write-Output $json
}
if($summary.status -cne 'PASS'){exit 1}
