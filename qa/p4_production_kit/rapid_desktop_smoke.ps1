param([Parameter(Mandatory=$true)][string]$Exe,[Parameter(Mandatory=$true)][string]$Scratch,[switch]$UninstrumentedImport,[switch]$InteropOnly,[string]$AuditPython,[string]$AuditScript,[switch]$FullQualityJourney,[switch]$LocalWindows,[switch]$OfflineMode,[string]$OfflineBoundaryScript)
$ErrorActionPreference='Stop'
if($FullQualityJourney -and (!$UninstrumentedImport -or $InteropOnly)){throw 'PDP_FULL_JOURNEY_SCOPE'}
if($OfflineMode -and (!$LocalWindows -or !$FullQualityJourney -or !$OfflineBoundaryScript)){throw 'PDP_OFFLINE_MODE_SCOPE'}
if($LocalWindows){
 if(!$FullQualityJourney -or !$IsWindows -or ![Environment]::UserInteractive -or $env:GITHUB_ACTIONS){throw 'PDP_LOCAL_HOST_SCOPE'}
 $local=[Environment]::GetFolderPath('LocalApplicationData')
 $roaming=[Environment]::GetFolderPath('ApplicationData')
 if(!$local -or !$roaming -or $local -ine $env:LOCALAPPDATA -or $roaming -ine $env:APPDATA -or
    $local -ine (Join-Path $env:USERPROFILE 'AppData\Local') -or
    $roaming -ine (Join-Path $env:USERPROFILE 'AppData\Roaming')){throw 'PDP_LOCAL_KNOWN_FOLDER_SCOPE'}
 foreach($base in @($local,$roaming)){
   if(Test-Path -LiteralPath (Join-Path $base 'com.pilotodin.studio')){throw 'PDP_LOCAL_PROFILE_EXISTS'}
 }
 $repo=Split-Path (Split-Path $PSScriptRoot)
 $head=(& git -C $repo rev-parse HEAD)
 if($LASTEXITCODE -ne 0 -or $head -cnotmatch '^[a-f0-9]{40}$'){throw 'PDP_LOCAL_HEAD'}
 $dirty=@(& git -C $repo status --porcelain=v1 --untracked-files=no)
 if($LASTEXITCODE -ne 0 -or $dirty.Count){throw 'PDP_LOCAL_CHECKOUT_SCOPE'}
 $stateText=& git -C $repo show "${head}:CONTINUATION_STATE.json"
 if($LASTEXITCODE -ne 0){throw 'PDP_LOCAL_STATE'}
 $op=($stateText | ConvertFrom-Json -AsHashtable).operation
 if($OfflineMode){
   if($op.state -cne 'ISSUED' -or $op.id -cnotmatch '^P4-09-OFFLINE-LOCAL-([0-9a-f]{8})$' -or !$op.local_09_offline){throw 'PDP_OFFLINE_OPERATION_NOT_ISSUED'}
   $localLeaf='p4-09-offline-'+$Matches[1]
   $pinMap=$op.local_09_offline
   $startMarkerName='native-09-offline-started'
 }else{
   if($op.state -cne 'ISSUED' -or $op.id -cnotmatch '^P4-06-4-LOCAL-NATIVE-([0-9a-f]{8})$' -or !$op.local_064){throw 'PDP_LOCAL_OPERATION_NOT_ISSUED'}
   $localLeaf='p4-064-local-'+$Matches[1]
   $pinMap=$op.local_064
   $startMarkerName='native-064-started'
 }
 $expectedScratch=Join-Path $repo (Join-Path '.pilotodin-local' $localLeaf)
 $launch=Join-Path $expectedScratch 'desktop-launch'
 if($Scratch -cne $expectedScratch -or $Exe -cne (Join-Path $launch 'pilotodin-desktop.exe') -or
    $AuditScript -cne (Join-Path $PSScriptRoot 'rapid_quality_audit.py')){throw 'PDP_LOCAL_PATH_SCOPE'}
 if($OfflineMode -and $OfflineBoundaryScript -cne (Join-Path $PSScriptRoot 'rapid_offline_boundary.py')){throw 'PDP_OFFLINE_SCRIPT_PATH_SCOPE'}
 & git -C $repo check-ignore -q -- $expectedScratch
 if($LASTEXITCODE -ne 0){throw 'PDP_LOCAL_SCRATCH_NOT_IGNORED'}
 $pins=[ordered]@{
   desktop=$Exe
   engine=(Join-Path $launch 'pilotodin-engine.exe')
   inference=(Join-Path $launch 'pilotodin-inference.exe')
   modelManifest=(Join-Path $launch 'models\model-manifest.json')
   auditPython=$AuditPython
   auditScript=$AuditScript
 }
 if($OfflineMode){$pins['offlineBoundaryScript']=$OfflineBoundaryScript}
 foreach($key in $pins.Keys){
   $file=$pins[$key]
   $pin=$pinMap[$key+'Sha256']
   if(!$file -or $pin -cnotmatch '^[0-9a-f]{64}$' -or
      $pin -ceq '8301035de6e8a89ae383f401fdd5de3fa2bb1fc61e601cd4b1440d05b935f998' -or
      $file -notmatch '^[A-Z]:\\' -or $file -cne [IO.Path]::GetFullPath($file)){throw 'PDP_LOCAL_INPUT_SCOPE'}
   $item=Get-Item -LiteralPath $file -Force
   if($item.PSIsContainer){throw 'PDP_LOCAL_INPUT_SCOPE'}
   for($parent=$item;$parent;$parent=$(if($parent -is [IO.FileInfo]){$parent.Directory}else{$parent.Parent})){
     if($parent.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'PDP_LOCAL_INPUT_REPARSE'}
   }
   if((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant() -cne $pin){throw 'PDP_LOCAL_INPUT_DRIFT'}
 }
 $manifest=Get-Content -LiteralPath $pins.modelManifest -Raw | ConvertFrom-Json -AsHashtable
 if($manifest.schema_version -ne 2 -or $manifest.runtime_profile -cne 'static-b12864' -or
    $manifest.model_file -cne 'qwen3-1.7b-q4_k_m.gguf' -or $manifest.model_alias -cne 'pilotodin-qwen3-1.7b' -or
    $manifest.model_bytes -ne 1282439264 -or $manifest.model_sha256 -cne 'd2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5' -or
    $manifest.server_sha256 -cne $pinMap.inferenceSha256 -or
    $manifest.runtime_dll_sha256 -isnot [System.Collections.IDictionary] -or
    $manifest.runtime_dll_sha256.Count -or (Test-Path -LiteralPath (Join-Path $launch 'llama-runtime'))){throw 'PDP_LOCAL_STATIC_PROFILE'}
 $model=Get-Item -LiteralPath (Join-Path $launch ('models\'+$manifest.model_file)) -Force
 if($model.PSIsContainer -or ($model.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $model.Length -ne $manifest.model_bytes -or
    (Get-FileHash -LiteralPath $model.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $manifest.model_sha256){throw 'PDP_LOCAL_MODEL_DRIFT'}
 if(Test-Path -LiteralPath (Join-Path $Scratch $startMarkerName)){throw 'PDP_LOCAL_ATTEMPT_EXISTS'}
}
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
   if(!ClientToScreen(h,ref pt))throw new InvalidOperationException("CLICK_OUTSIDE_PROBE client_to_screen_failed");
   IntPtr hit=WindowFromPoint(pt);
   if(GetAncestor(hit,2)!=h){
    var cls=new System.Text.StringBuilder(128);
    GetClassName(hit,cls,cls.Capacity);
    throw new InvalidOperationException("CLICK_OUTSIDE_PROBE pt="+pt.X+","+pt.Y+" hitPid="+Pid(hit)+" hitClass="+cls.ToString());
   }
   if(!SetCursorPos(pt.X,pt.Y))throw new InvalidOperationException("CURSOR_SET");
   if(wheel==0){mouse_event(2,0,0,0,UIntPtr.Zero);mouse_event(4,0,0,0,UIntPtr.Zero);}
   else mouse_event(0x0800,0,0,unchecked((uint)wheel),UIntPtr.Zero);
   return new int[]{cw,ch};
  }finally{SetThreadDpiAwarenessContext(old);}
 }
 [DllImport("user32.dll",SetLastError=true)] public static extern IntPtr SendMessageTimeout(IntPtr h,uint m,UIntPtr wp,IntPtr lp,uint flags,uint timeout,out UIntPtr result);
 public static bool Responsive(IntPtr h){UIntPtr r;return SendMessageTimeout(h,0,UIntPtr.Zero,IntPtr.Zero,3,1500,out r)!=IntPtr.Zero;}

 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hwnd);
 [DllImport("user32.dll")] public static extern bool AllowSetForegroundWindow(uint pid);
 [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr hwnd);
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

 [DllImport("user32.dll")] static extern bool ScreenToClient(IntPtr h,ref POINT p);
 [DllImport("user32.dll")] static extern bool EnumWindows(EnumCallback cb,IntPtr state);
 [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h,EnumCallback cb,IntPtr state);
 [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h,uint command);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h,System.Text.StringBuilder text,int count);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h,System.Text.StringBuilder text,int count);
 delegate bool EnumCallback(IntPtr h,IntPtr state);
 public static IntPtr[] OwnedTop(uint pid,string title) {
  var list=new System.Collections.Generic.List<IntPtr>();
  bool ok=EnumWindows((h,s)=>{if(Pid(h)==pid&&IsWindowVisible(h)&&GetAncestor(h,2)==h&&GetWindow(h,4)==IntPtr.Zero){
    var b=new System.Text.StringBuilder(256);GetWindowText(h,b,b.Capacity);
    if(b.ToString()==title)list.Add(h);
  }return true;},IntPtr.Zero);
  if(!ok)throw new InvalidOperationException("ENUM_TOP");
  return list.ToArray();
 }
 public static IntPtr[] RenderChildren(IntPtr main) {
  var list=new System.Collections.Generic.List<IntPtr>();
  EnumChildWindows(main,(h,s)=>{var b=new System.Text.StringBuilder(256);GetClassName(h,b,b.Capacity);
   if(IsWindowVisible(h)&&GetAncestor(h,2)==main&&b.ToString()=="Chrome_RenderWidgetHostHWND")list.Add(h);
   return list.Count<32;},IntPtr.Zero);
  if(list.Count>=32)throw new InvalidOperationException("RENDER_WINDOW_BOUND");
  return list.ToArray();
 }
 public static void ClickScreenChecked(IntPtr h,uint pid,int x,int y){
  IntPtr old=SetThreadDpiAwarenessContext(new IntPtr(-4));
  if(old==IntPtr.Zero)throw new InvalidOperationException("DPI_CONTEXT");
  try{POINT p=new POINT{X=x,Y=y};RECT r;
   if(!ScreenToClient(h,ref p)||!GetClientRect(h,out r))throw new InvalidOperationException("SCREEN_TO_CLIENT");
   ClickChecked(h,pid,p.X,p.Y,r.Right-r.Left,r.Bottom-r.Top);
  }finally{SetThreadDpiAwarenessContext(old);}
 }
 [DllImport("kernel32.dll",SetLastError=true)] static extern IntPtr OpenProcess(uint access,bool inherit,uint pid);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool CloseHandle(IntPtr handle);
 [DllImport("kernel32.dll",SetLastError=true)] static extern uint WaitForSingleObject(IntPtr handle,uint ms);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool GetProcessTimes(IntPtr h,out long birth,out long exit,out long kernel,out long user);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool QueryFullProcessImageName(IntPtr h,uint flags,System.Text.StringBuilder path,ref int size);
 public sealed class ObservedProcess:IDisposable {
  IntPtr handle; public readonly long Birth; public readonly string Image;
  public ObservedProcess(uint pid){
   handle=OpenProcess(0x00101000,false,pid);
   if(handle==IntPtr.Zero)throw new InvalidOperationException("PROCESS_QUERY_HANDLE");
   try{long birth,exit,k,u;if(!GetProcessTimes(handle,out birth,out exit,out k,out u)||birth<=0||exit!=0)throw new InvalidOperationException("PROCESS_BIRTH");
    Birth=birth;int size=32768;var b=new System.Text.StringBuilder(size);
    if(!QueryFullProcessImageName(handle,0,b,ref size))throw new InvalidOperationException("PROCESS_IMAGE");
    Image=b.ToString();
   }catch{Dispose();throw;}
  }
  public bool Settled(){long birth,exit,k,u;return WaitForSingleObject(handle,0)==0&&GetProcessTimes(handle,out birth,out exit,out k,out u)&&birth==Birth&&exit>=birth;}
  public void Dispose(){if(handle!=IntPtr.Zero){CloseHandle(handle);handle=IntPtr.Zero;}}
 }
 [StructLayout(LayoutKind.Sequential)] public struct POINT {public int X;public int Y;}
}
'@
if($InteropOnly){
 if($env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:GITHUB_REPOSITORY -cne 'Sonkhe-Shongwe/PilotODIN' -or $env:GITHUB_REF -cne 'refs/heads/qa/standing-hosted-engineering' -or $env:GITHUB_RUN_ATTEMPT -cne '1' -or $UninstrumentedImport){throw 'PDP_INTEROP_SCOPE'}
 Write-Output 'PDP_NATIVE_INTEROP_COMPILE_PASS'
 return
}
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
function Get-PdpDiagnosticRow($Current,$Owned){
 if(!$Owned.ContainsKey([int]$Current.ProcessId)){return}
 if($Current.Name -cnotmatch '^(New project: import dataset|Start with your dataset|Choose dataset file|Choose a file|Analyse dataset|Analysing dataset…|Open|Cancel|File name:|Dataset imported and profiled successfully|Checking available projects|Project catalogue unavailable|Restoring project workspace|No projects imported yet|Switch project|ACTIVE PROJECT|Ready to explore|Dismiss notification|rapid synthetic revenue|24 records · 4 fields · rapid_synthetic_revenue\.csv|rapid_synthetic_revenue\.csv|Quality|WORKING VERSION [01]|Review 1 safe fixes|Review exact dataset change|trim_whitespace|Cancel approval|Approve these changes)$'){return}
 $type=if($Current.ControlType.ProgrammaticName -cin @('ControlType.Button','ControlType.Text','ControlType.Pane','ControlType.Group','ControlType.Window','ControlType.Edit','ControlType.Custom')){$Current.ControlType.ProgrammaticName}else{'OTHER'}
 return @{name=$Current.Name;type=$type;class=$Current.ClassName;pidIsApp=([int]$Current.ProcessId -eq [int]$app.Id);enabled=[bool]$Current.IsEnabled;offscreen=[bool]$Current.IsOffscreen}
}
function Dump-Tree($Parent,[string]$Stage,$Owned=$null){
 $rows=@()
 try {
  $items=$Parent.FindAll($Scope,[System.Windows.Automation.Condition]::TrueCondition)
  foreach($e in $items){
   $c=$e.Current
   if($null -ne $Owned){
     $safe=Get-PdpDiagnosticRow $c $Owned
     if($safe){$rows+=,$safe}
     if($rows.Count -ge 30){break}
     continue
   }
   if($c.ClassName -notin @('#32770','Edit','Button','ComboBox','ComboBoxEx32') -and $c.Name -notmatch '^(New project: import dataset|Start with your dataset|Choose a file(: No file chosen)?|Analyse dataset|Open|Cancel|File name:|Dataset imported and profiled successfully|Checking available projects|Project catalogue unavailable|Restoring project workspace|No projects imported yet|Switch project|ACTIVE PROJECT|Ready to explore|Dismiss notification|rapid synthetic revenue|3 records · 2 fields · rapid_synthetic_revenue\.csv|rapid_synthetic_revenue(?:\.csv)?)$'){continue}
   $name=if($c.Name -match '^(New project: import dataset|Start with your dataset|Choose a file(: No file chosen)?|Analyse dataset|Open|Cancel|File name:|Dataset imported and profiled successfully|Checking available projects|Project catalogue unavailable|Restoring project workspace|No projects imported yet|Switch project|ACTIVE PROJECT|Ready to explore|Dismiss notification|rapid synthetic revenue|3 records · 2 fields · rapid_synthetic_revenue\.csv|rapid_synthetic_revenue(?:\.csv)?)$'){$c.Name}else{''}
   $rows+=@{name=$name;type=$c.ControlType.ProgrammaticName;class=$c.ClassName;id=$c.AutomationId;enabled=$c.IsEnabled;offscreen=$c.IsOffscreen;pid=$c.ProcessId}
   if($rows.Count -ge 30){break}
  }
  Write-Output ("RAPID_SMOKE_TREE "+$Stage+" "+(ConvertTo-Json -InputObject $rows -Depth 3 -Compress))
 } catch {Write-Output ("RAPID_SMOKE_TREE_ERROR "+$Stage+" "+$_.Exception.GetType().Name)}
}
function Test-OwnedDialogPid([int]$DialogPid,$Process,$Owned){
 if($null -ne $Owned){
  if(!$Owned.ContainsKey($DialogPid)){return $false}
  if($handles -and $handles.ContainsKey($DialogPid)){
   $img=$handles[$DialogPid].Image
   if(!$img -or ($img -inotmatch '\\(pilotodin-desktop|msedgewebview2)\.exe$')){return $false}
  }
  return $true
 }
 return $DialogPid -eq [int]$Process.Id
}
function Find-OwnedDialog($Window,$Process,[string]$Title='Open',$Owned=$null){
 if(!$Window -or !$Process -or $Process.HasExited){return}
 $main=[IntPtr]$Window.Current.NativeWindowHandle
 $condition=[System.Windows.Automation.PropertyCondition]::new($AE::ClassNameProperty,'#32770')
 $matches=@()
 foreach($d in $Window.FindAll($Scope,$condition)){
  $c=$d.Current
  if($c.Name -ceq $Title -and (Test-OwnedDialogPid ([int]$c.ProcessId) $Process $Owned) -and !$c.IsOffscreen -and $c.NativeWindowHandle -ne 0){$matches+=,$d}
 }
 if($matches.Count -gt 1){throw 'AMBIGUOUS_OWNED_DIALOG'}
 if($matches.Count -eq 1){return $matches[0]}
 foreach($d in $Root.FindAll([System.Windows.Automation.TreeScope]::Children,$condition)){
  $c=$d.Current;$dh=[IntPtr]$c.NativeWindowHandle
  if($c.Name -ceq $Title -and !$c.IsOffscreen -and $dh -ne [IntPtr]::Zero -and (Test-OwnedDialogPid ([int]$c.ProcessId) $Process $Owned) -and [RapidNative]::GetAncestor($dh,3) -eq $main){$matches+=,$d}
 }
 if($matches.Count -gt 1){throw 'AMBIGUOUS_TOPLEVEL_DIALOG'}
 if($matches.Count -eq 1){return $matches[0]}
}
function Get-OwnedNativeHandle($Control,$Dialog,$Process,$Owned=$null){
 $ch=[IntPtr]$Control.Current.NativeWindowHandle
 $dh=[IntPtr]$Dialog.Current.NativeWindowHandle
 if($ch -eq [IntPtr]::Zero -or $dh -eq [IntPtr]::Zero -or ![RapidNative]::IsChild($dh,$ch)){throw 'NATIVE_CONTROL_OWNERSHIP'}
 $dpid=[int][RapidNative]::Pid($dh)
 $hpid=[int][RapidNative]::Pid($ch)
 if($null -ne $Owned){
  if(!$Owned.ContainsKey($dpid) -or $hpid -ne $dpid){throw 'NATIVE_CONTROL_OWNERSHIP'}
 }else{
  if($dpid -ne [int]$Process.Id -or $hpid -ne [int]$Process.Id){throw 'NATIVE_CONTROL_OWNERSHIP'}
 }
 return $ch
}
function Find-NativeButton($Dialog,[string]$Name){
 $condition=[System.Windows.Automation.PropertyCondition]::new($AE::ClassNameProperty,'Button')
 $matches=@(foreach($e in $Dialog.FindAll($Scope,$condition)){if($e.Current.Name -eq $Name -and $e.Current.IsEnabled -and !$e.Current.IsOffscreen){$e}})
 if($matches.Count -ne 1){throw 'NATIVE_BUTTON_NOT_UNIQUE'}
 return $matches[0]
}
function Invoke-NativeButton($Dialog,$Process,[string]$Name,$Owned=$null){
 $button=Find-NativeButton $Dialog $Name
 $bh=Get-OwnedNativeHandle $button $Dialog $Process $Owned
 if(![RapidNative]::PostMessage($bh,245,[UIntPtr]::Zero,[IntPtr]::Zero)){throw 'NATIVE_BUTTON_POST'}
}
function Set-NativeFilename($Dialog,$Process,[string]$Path,$Owned=$null){
 $condition=[System.Windows.Automation.PropertyCondition]::new($AE::ClassNameProperty,'Edit')
 $matches=@(foreach($e in $Dialog.FindAll($Scope,$condition)){if($e.Current.IsEnabled -and !$e.Current.IsOffscreen -and $e.Current.NativeWindowHandle -ne 0){$e}})
 if($matches.Count -ne 1){throw 'NATIVE_FILENAME_NOT_UNIQUE'}
 $field=$matches[0]
 $fh=Get-OwnedNativeHandle $field $Dialog $Process $Owned
 if(![RapidNative]::SetText($fh,$Path) -or [RapidNative]::ReadText($fh) -cne $Path){throw 'NATIVE_FILENAME_VALUE'}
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
 if($LocalWindows){
  [void][RapidNative]::ShowWindow($Handle,3)
  Start-Sleep -Milliseconds 250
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


# Ordinary, uninstrumented release witness. The marker-dependent historical
# route below is left intact and is never used by this switch.
if($UninstrumentedImport){
 if(!$LocalWindows){
   if($env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:GITHUB_REPOSITORY -cne 'Sonkhe-Shongwe/PilotODIN' -or $env:GITHUB_REF -cne 'refs/heads/qa/standing-hosted-engineering' -or $env:GITHUB_RUN_ATTEMPT -cne '1'){throw 'PDP_NATIVE_HOST_SCOPE'}
   $expectedScratch=Join-Path $env:RUNNER_TEMP 'P4-D1-STATIC-ASSEMBLY-01-binding'
 }
 if($Scratch -cne $expectedScratch -or $Exe -cne (Join-Path $Scratch 'desktop-launch\pilotodin-desktop.exe') -or !(Test-Path -LiteralPath $Exe -PathType Leaf) -or !(Test-Path -LiteralPath $AuditPython -PathType Leaf) -or !(Test-Path -LiteralPath $AuditScript -PathType Leaf)){throw 'PDP_NATIVE_PATH_SCOPE'}
 if((Test-Path (Join-Path $env:LOCALAPPDATA 'com.pilotodin.studio')) -or (Test-Path (Join-Path $env:APPDATA 'com.pilotodin.studio'))){throw 'PROFILE_EXISTS'}
 if(@(Get-ChildItem Env: | Where-Object {$_.Name -like 'WEBVIEW2_*' -or $_.Name -like 'PILOTODIN_*DIAGNOSTIC*'}).Count){throw 'PDP_NATIVE_OVERRIDE_PRESENT'}
 $csv=Join-Path $Scratch 'rapid_synthetic_revenue.csv'
 if(Test-Path -LiteralPath $csv){throw 'SYNTHETIC_SOURCE_EXISTS'}
 $auditScope=@()
 if($LocalWindows){
   $auditScope=@('--local')
   $marker=Join-Path $Scratch $startMarkerName
   [IO.File]::Open($marker,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None).Dispose()
 }
 $rows=@('OrderID,Segment,Amount,ReviewGroup')
 for($i=0;$i -lt 24;$i++){
   $seg=if($i -eq 2){' North '}elseif($i%2 -eq 0){'North'}else{'South'}
   $group=if($i -eq 4){''}elseif($i%2 -eq 0){'Green'}else{'Blue'}
   $rows+=('C{0:D4},{1},{2},{3}' -f ($i+1),$seg,(($i+1)*7),$group)
 }
 $sourceStream=[IO.File]::Open($csv,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{
   $sourceBytes=[Text.UTF8Encoding]::new($false).GetBytes(($rows -join [char]10)+[char]10)
   $sourceStream.Write($sourceBytes,0,$sourceBytes.Length)
 }finally{$sourceStream.Dispose()}
 $hash=(Get-FileHash -LiteralPath $csv -Algorithm SHA256).Hash
 $script:app=$null;$script:h=[IntPtr]::Zero;$script:window=$null;$script:handles=@{};$script:baseline=@{};$script:closeAttempted=$false
 $stage='source-before-launch';$passed=$false
 function Capture-Endpoint([string]$Mode){
   $raw=@(& $AuditPython -I -B $AuditScript @auditScope $Mode $Scratch)
   if($LASTEXITCODE -ne 0 -or $raw.Count -ne 1){throw 'PDP_ENDPOINT_CAPTURE_FAILED'}
   $data=$raw[0]|ConvertFrom-Json -AsHashtable
   if($data.external.sha256 -ine $hash){throw 'PDP_ENDPOINT_SOURCE_DIGEST'}
   return $data
 }
 function Same-Pair($Data){
   if((ConvertTo-Json -InputObject $Data.external -Compress) -cne $sourceStamp -or
      (ConvertTo-Json -InputObject $Data.managed -Compress) -cne $managedStamp){throw 'PDP_PROTECTED_ENDPOINT_DRIFT'}
 }
 function Observe-Owned {
   if(!$app -or $app.HasExited){throw 'PDP_DESKTOP_NOT_LIVE'}
   $snapshot=@(Get-CimInstance Win32_Process)
   $owned=@{};$owned[[int]$app.Id]=$true
   do{
     $added=$false
     foreach($row in $snapshot){
       $id=[int]$row.ProcessId
       if(!$owned.ContainsKey($id) -and $owned.ContainsKey([int]$row.ParentProcessId)){$owned[$id]=$true;$added=$true}
     }
     if($owned.Count -gt 64){throw 'PDP_OBSERVED_PROCESS_BOUND'}
   }while($added)
   foreach($row in $snapshot){
     $id=[int]$row.ProcessId
     if(!$owned.ContainsKey($id)){continue}
     if($baseline.ContainsKey($id)){throw 'PDP_PROCESS_PREEXISTING'}
     if($row.Name -ieq 'pilotodin-inference.exe'){throw 'PDP_UNEXPECTED_INFERENCE'}
     if($id -ne [int]$app.Id -and $handles.ContainsKey($id) -and $handles[$id].Image -imatch '\\msedgewebview2\.exe$' -and $handles[$id].Settled()){
       if($row.CreationDate -and [Math]::Abs(([DateTime]::FromFileTimeUtc($handles[$id].Birth)-$row.CreationDate.ToUniversalTime()).TotalMilliseconds) -gt 2){throw 'PDP_PROCESS_IDENTITY_DRIFT'}
       Write-Host ('RAPID_PDP_SETTLED_WEBVIEW_CHILD pid='+$id)
       continue
     }
     if(!$row.CreationDate -or !$row.ExecutablePath){
       # Never silently drop an incomplete or transient descendant.
       $role=if($row.Name -ieq 'pilotodin-desktop.exe'){'desktop'}elseif($row.Name -ieq 'pilotodin-engine.exe'){'engine'}elseif($row.Name -ieq 'msedgewebview2.exe'){'webview'}else{'other'}
       Write-Host ('RAPID_PDP_IDENTITY_GAP pid='+$id+' role='+$role+' creationMissing='+(!$row.CreationDate)+' imageMissing='+(!$row.ExecutablePath))
       $originalRow=$row
       $transientExited=$false
       for($attempt=1;$attempt -le 3;$attempt++){
         Start-Sleep -Milliseconds 150
         $matches=@(Get-CimInstance Win32_Process -Filter ('ProcessId='+$id))
         if($matches.Count -ne 1){
           if($matches.Count -eq 0 -and $role -ceq 'webview' -and $originalRow.CreationDate -and !$handles.ContainsKey($id)){
             Write-Host ('RAPID_PDP_TRANSIENT_WEBVIEW_EXITED pid='+$id)
             $transientExited=$true
             break
           }
           throw 'PDP_PROCESS_IDENTITY_REQUERY_ABSENT_OR_AMBIGUOUS'
         }
         $fresh=$matches[0]
         if([int]$fresh.ParentProcessId -ne [int]$originalRow.ParentProcessId -or $fresh.Name -ine $originalRow.Name -or ($originalRow.CreationDate -and $fresh.CreationDate -and $fresh.CreationDate -ne $originalRow.CreationDate) -or ($originalRow.ExecutablePath -and $fresh.ExecutablePath -and $fresh.ExecutablePath -ine $originalRow.ExecutablePath)){throw 'PDP_PROCESS_IDENTITY_REQUERY_DRIFT'}
         if($fresh.CreationDate -and $fresh.ExecutablePath){
           # No initial birth or retained witness means PID reuse cannot be excluded.
           if(!$originalRow.CreationDate -and !$handles.ContainsKey($id)){throw 'PDP_PROCESS_IDENTITY_INITIAL_BIRTH_UNAVAILABLE'}
           $row=$fresh
           Write-Host ('RAPID_PDP_IDENTITY_REQUERY_AVAILABLE pid='+$id+' attempt='+$attempt)
           break
         }
       }
       if($transientExited){continue}
       if(!$row.CreationDate -or !$row.ExecutablePath){throw 'PDP_PROCESS_IDENTITY_UNAVAILABLE'}
     }
     if(!$handles.ContainsKey($id)){
       $witness=[RapidNative+ObservedProcess]::new([uint32]$id)
       $birth=[DateTime]::FromFileTimeUtc($witness.Birth)
       if($witness.Image -ine $row.ExecutablePath -or [Math]::Abs(($birth-$row.CreationDate.ToUniversalTime()).TotalMilliseconds) -gt 2){$witness.Dispose();throw 'PDP_PROCESS_BIRTH_OR_IMAGE_DRIFT'}
       $handles[$id]=$witness
     }else{
       if($handles[$id].Settled() -or $handles[$id].Image -ine $row.ExecutablePath -or [Math]::Abs(([DateTime]::FromFileTimeUtc($handles[$id].Birth)-$row.CreationDate.ToUniversalTime()).TotalMilliseconds) -gt 2){throw 'PDP_PROCESS_IDENTITY_DRIFT'}
     }
   }
   if(!$handles.ContainsKey([int]$app.Id) -or $handles[[int]$app.Id].Image -ine $Exe){throw 'PDP_DESKTOP_IMAGE'}
   return ,$owned
 }
 function Find-OrdinaryControl([string]$Name,[string]$Type='',[bool]$AllowOffscreen=$false,[string]$VersionRow=''){
   Assert-Window $h $app
   $owned=Observe-Owned
   $roots=@($h)+@([RapidNative]::RenderChildren($h))
   $found=@{}
   foreach($rootHandle in $roots){
     if(!$owned.ContainsKey([int][RapidNative]::Pid($rootHandle))){throw 'PDP_RENDER_PROCESS_NOT_OWNED'}
     $rootElement=$AE::FromHandle($rootHandle)
     if(!$rootElement){continue}
     $condition=[System.Windows.Automation.PropertyCondition]::new($AE::NameProperty,$Name)
     foreach($el in $rootElement.FindAll($Scope,$condition)){
       $c=$el.Current
       if($c.Name -cne $Name -or !$c.IsEnabled -or (!$AllowOffscreen -and $c.IsOffscreen) -or ($Type -and $c.ControlType.ProgrammaticName -cne $Type)){continue}
       if(!$owned.ContainsKey([int]$c.ProcessId)){throw 'PDP_UIA_PROCESS_NOT_OWNED'}
       if($VersionRow){
         $row=$el
         $bound=$false
         $buttonName=[System.Windows.Automation.PropertyCondition]::new($AE::NameProperty,$Name)
         $textType=[System.Windows.Automation.PropertyCondition]::new($AE::ControlTypeProperty,[System.Windows.Automation.ControlType]::Text)
         for($depth=0;$depth -lt 5;$depth++){
           $row=[System.Windows.Automation.TreeWalker]::ControlViewWalker.GetParent($row)
           if(!$row -or !$owned.ContainsKey([int]$row.Current.ProcessId)){break}
           $buttons=$row.FindAll($Scope,$buttonName)
           if($buttons.Count -ne 1){
             if($LocalWindows -and $depth -eq 0 -and $buttons.Count -gt 1){
               $prevParts=@()
               $cursor=[System.Windows.Automation.TreeWalker]::ControlViewWalker.GetPreviousSibling($el)
               $steps=0
               while($cursor -and $steps -lt 30){
                 $cc=$cursor.Current
                 if($cc.ControlType -eq [System.Windows.Automation.ControlType]::Button){break}
                 if($cc.ControlType -eq [System.Windows.Automation.ControlType]::Text -and $cc.Name){$prevParts+=$cc.Name}
                 $steps++
                 $cursor=[System.Windows.Automation.TreeWalker]::ControlViewWalker.GetPreviousSibling($cursor)
               }
               [array]::Reverse($prevParts)
               $prevLabels=@(Find-VersionLabelsInParts $prevParts)
               $bound=($prevLabels.Count -ge 1 -and $prevLabels[-1] -ceq $VersionRow)
             }
             break
           }
           $labels=@($row.FindAll($Scope,$textType) | ForEach-Object {$_.Current.Name} | Where-Object {$_ -cmatch '^Version [0-9]+ · '})
           if($labels.Count -eq 0 -and $LocalWindows){
             $rowParts=@($row.FindAll($Scope,$textType) | ForEach-Object {$_.Current.Name})
             $labels=@(Find-VersionLabelsInParts $rowParts)
           }
           if($labels.Count -eq 0){continue}
           $bound=$labels.Count -eq 1 -and $labels[0] -ceq $VersionRow
           break
         }
         if(!$bound){continue}
       }
       $r=$c.BoundingRectangle
       if(!$AllowOffscreen -and ($r.IsEmpty -or $r.Width -lt 1 -or $r.Height -lt 1)){continue}
       $rid=($el.GetRuntimeId() -join ':')
       if(!$rid){throw 'PDP_UIA_RUNTIME_ID'}
       $found[$rid]=$el
     }
   }
   if($found.Count -gt 1){throw 'PDP_UIA_TARGET_AMBIGUOUS'}
   if($found.Count -eq 1){return @($found.Values)[0]}
 }
 function Find-VersionLabelsInParts([string[]]$Parts){
   $seen=@{}
   $labels=@()
   if(!$Parts -or !$Parts.Count){return $labels}
   for($i=0;$i -lt $Parts.Count;$i++){
     $acc=''
     for($j=$i;$j -lt $Parts.Count;$j++){
       $acc+=$Parts[$j]
       if($acc.Length -gt 40){break}
       $norm=(($acc -replace "\u00a0",' ') -replace '\s+',' ').Trim()
       if($norm -cmatch '^Version [0-9]+ · (original|apply|undo|restore)$' -and !$seen.ContainsKey($norm)){
         $seen[$norm]=$true
         $labels+=$norm
         break
       }
     }
   }
   return $labels
 }
 function Find-JoinedTextControl([string]$Name){
   Assert-Window $h $app
   $owned=Observe-Owned
   $roots=@([RapidNative]::RenderChildren($h))
   if(!$roots.Count){return}
   $textType=[System.Windows.Automation.PropertyCondition]::new($AE::ControlTypeProperty,[System.Windows.Automation.ControlType]::Text)
   $found=@{}
   foreach($rootHandle in $roots){
     if(!$owned.ContainsKey([int][RapidNative]::Pid($rootHandle))){throw 'PDP_RENDER_PROCESS_NOT_OWNED'}
     $rootElement=$AE::FromHandle($rootHandle)
     if(!$rootElement){continue}
     $groups=@{}
     $order=@()
     foreach($t in $rootElement.FindAll($Scope,$textType)){
       try{
         $tc=$t.Current
         $tpid=[int]$tc.ProcessId
         if($tpid -eq 0){continue}
         if(!$owned.ContainsKey($tpid)){
           $owned=Observe-Owned
           if(!$owned.ContainsKey($tpid)){throw 'PDP_UIA_PROCESS_NOT_OWNED'}
         }
         $p=[System.Windows.Automation.TreeWalker]::ControlViewWalker.GetParent($t)
         if(!$p){continue}
         $ppid=[int]$p.Current.ProcessId
         if($ppid -eq 0){continue}
         if(!$owned.ContainsKey($ppid)){
           $owned=Observe-Owned
           if(!$owned.ContainsKey($ppid)){continue}
         }
         $prid=($p.GetRuntimeId() -join ':')
         if(!$prid){continue}
         if(!$groups.ContainsKey($prid)){
           $groups[$prid]=@{Parent=$p;Parts=[System.Collections.Generic.List[string]]::new()}
           $order+=$prid
         }
         $groups[$prid].Parts.Add([string]$tc.Name)
       }catch [System.Windows.Automation.ElementNotAvailableException]{continue}
     }
     $maxLen=$Name.Length + 8
     foreach($prid in $order){
       $entry=$groups[$prid]
       $parts=$entry.Parts
       for($i=0;$i -lt $parts.Count;$i++){
         $acc=''
         for($j=$i;$j -lt $parts.Count;$j++){
           $acc+=$parts[$j]
           if($acc.Length -gt $maxLen){break}
           $norm=(($acc -replace "\u00a0",' ') -replace '\s+',' ').Trim()
           if($acc -ceq $Name -or $norm -ceq $Name){
             $found["${prid}:${i}"]=$entry.Parent
             break
           }
         }
       }
     }
   }
   if($found.Count -gt 1){throw 'PDP_UIA_TARGET_AMBIGUOUS'}
   if($found.Count -eq 1){return @($found.Values)[0]}
 }
 function Await-Control([string]$Name,[string]$Type='',[int]$Seconds=35,[string]$Why='PDP_UIA_CONTROL_NOT_OBSERVED'){
   Wait-For {
     $el=Find-OrdinaryControl $Name $Type ([bool]$LocalWindows)
     if($el){return $el}
     if($LocalWindows -and !$Type){return Find-JoinedTextControl $Name}
   } $Seconds $Why
 }
 function Focus-OwnedWindow($Element,[IntPtr]$Handle,[uint32]$TargetPid,[int]$Seconds=12,[string]$Why='PDP_FOREGROUND_NOT_OWNED'){
   Wait-For {
     if([RapidNative]::GetForegroundWindow() -eq $Handle){return $true}
     [void][RapidNative]::AllowSetForegroundWindow($TargetPid)
     if($Element){try{$Element.SetFocus()}catch{}}
     [void][RapidNative]::BringWindowToTop($Handle)
     [void][RapidNative]::SetForegroundWindow($Handle)
     return ([RapidNative]::GetForegroundWindow() -eq $Handle)
   } $Seconds $Why|Out-Null
 }
 function Click-Ordinary([string]$Name,[string]$Type='ControlType.Button'){
   $target=Wait-For {Find-OrdinaryControl $Name $Type $true} 35 'PDP_UIA_CONTROL_NOT_OBSERVED'
   $rid=$target.GetRuntimeId() -join ':'
   if($target.Current.IsOffscreen){
     $pattern=$null
     if(!$target.TryGetCurrentPattern([System.Windows.Automation.ScrollItemPattern]::Pattern,[ref]$pattern)){throw 'PDP_UIA_SCROLL_UNAVAILABLE'}
     $pattern.ScrollIntoView()
   }
   $fresh=Wait-For {Find-OrdinaryControl $Name $Type $false} 10 'PDP_UIA_CONTROL_NOT_VISIBLE'
   if(($fresh.GetRuntimeId() -join ':') -cne $rid){throw 'PDP_UIA_TARGET_DRIFT'}
   Focus-OwnedWindow $window $h ([uint32]$app.Id) 12 'PDP_FOREGROUND_NOT_OWNED'
   $rect=$fresh.Current.BoundingRectangle
   [RapidNative]::ClickScreenChecked($h,[uint32]$app.Id,[int]($rect.X+$rect.Width/2),[int]($rect.Y+$rect.Height/2))
 }
 function Get-JourneyControl([string]$Name,[string]$Type,[string]$VersionRow=''){
   $target=Wait-For {Find-OrdinaryControl $Name $Type $true $VersionRow} 35 'PDP_JOURNEY_TARGET_NOT_OBSERVED'
   $rid=$target.GetRuntimeId() -join ':'
   if($target.Current.IsOffscreen){
     $pattern=$null
     if(!$target.TryGetCurrentPattern([System.Windows.Automation.ScrollItemPattern]::Pattern,[ref]$pattern)){throw 'PDP_JOURNEY_SCROLL_UNAVAILABLE'}
     $pattern.ScrollIntoView()
   }
   $fresh=Wait-For {Find-OrdinaryControl $Name $Type $false $VersionRow} 10 'PDP_JOURNEY_TARGET_NOT_VISIBLE'
   if(($fresh.GetRuntimeId() -join ':') -cne $rid){throw 'PDP_UIA_TARGET_DRIFT'}
   return $fresh
 }
 function Click-JourneyControl([string]$Name,[string]$Type='ControlType.Button',[string]$VersionRow=''){
   Focus-OwnedWindow $window $h ([uint32]$app.Id) 12 'PDP_FOREGROUND_NOT_OWNED'
   $fresh=Get-JourneyControl $Name $Type $VersionRow
   $rect=$fresh.Current.BoundingRectangle
   [RapidNative]::ClickScreenChecked($h,[uint32]$app.Id,[int]($rect.X+$rect.Width/2),[int]($rect.Y+$rect.Height/2))
 }
 function Assert-ExportSelection([string]$Name,[string]$Expected){
   $control=Get-JourneyControl $Name 'ControlType.ComboBox'
   $value=$null
   if($control.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern,[ref]$value)){
     if($value.Current.Value -ceq $Expected){return}
   }
   $selection=$null
   if($control.TryGetCurrentPattern([System.Windows.Automation.SelectionPattern]::Pattern,[ref]$selection)){
     $selected=@($selection.Current.GetSelection())
     if($selected.Count -eq 1 -and $selected[0].Current.Name -ceq $Expected){return}
   }
   throw 'PDP_EXPORT_SELECTION_UNVERIFIED'
 }
 function Select-JourneyExport([string]$Name,[byte]$Key,[string]$Expected){
   Click-JourneyControl $Name 'ControlType.ComboBox'
   [RapidNative]::KeyChecked($h,[uint32]$app.Id,$Key)
   [RapidNative]::KeyChecked($h,[uint32]$app.Id,0x0D)
   Assert-ExportSelection $Name $Expected
 }
 function Click-SaveControl($Control,$Dialog,$Owned=$null){
   $native=Get-OwnedNativeHandle $Control $Dialog $app $Owned
   $dh=[IntPtr]$Dialog.Current.NativeWindowHandle
   if([RapidNative]::GetAncestor($dh,2) -ne $dh -or ![RapidNative]::IsWindowVisible($dh)){throw 'SAVE_DIALOG_SCOPE'}
   $r=$Control.Current.BoundingRectangle
   if($Control.Current.IsOffscreen -or !$Control.Current.IsEnabled -or $r.IsEmpty -or $r.Width -lt 1 -or $r.Height -lt 1){throw 'SAVE_CONTROL_INVISIBLE'}
   Focus-OwnedWindow $Dialog $dh ([uint32][RapidNative]::Pid($dh)) 12 'SAVE_DIALOG_FOREGROUND'
   $pt=[RapidNative+POINT]::new()
   $pt.X=[int]($r.X+$r.Width/2);$pt.Y=[int]($r.Y+$r.Height/2)
   $hit=[RapidNative]::WindowFromPoint($pt)
   if($hit -ne $native -and ![RapidNative]::IsChild($native,$hit)){throw 'SAVE_CONTROL_HIT'}
   if(![RapidNative]::SetCursorPos($pt.X,$pt.Y)){throw 'SAVE_CURSOR'}
   [RapidNative]::mouse_event(2,0,0,0,[UIntPtr]::Zero)
   [RapidNative]::mouse_event(4,0,0,0,[UIntPtr]::Zero)
 }
 function Save-JourneyExport([string]$Filename,[bool]$Cancel=$false){
   if($Filename -cnotin @('rapid_cancelled.csv','rapid_current_v3.csv','rapid_historical_v0.xlsx')){throw 'EXPORT_NAME_SCOPE'}
   $path=Join-Path $exportDir $Filename
   if(Test-Path -LiteralPath $path){throw 'EXPORT_DESTINATION_EXISTS'}
   $title='Save PilotODIN cleaned dataset (new file only)'
   Click-JourneyControl 'Export dataset'
   $saveOwned=Observe-Owned
   $dialog=Wait-For {Find-OwnedDialog $window $app $title $saveOwned} 30 'PDP_SAVE_DIALOG_NOT_OBSERVED'
   if($Cancel){
     Set-NativeFilename $dialog $app $path $saveOwned
     Invoke-NativeButton $dialog $app 'Cancel' $saveOwned
   }else{
     $condition=[System.Windows.Automation.PropertyCondition]::new($AE::ClassNameProperty,'Edit')
     $fields=@(foreach($el in $dialog.FindAll($Scope,$condition)){
       if($el.Current.IsEnabled -and !$el.Current.IsOffscreen -and $el.Current.NativeWindowHandle -ne 0){$el}
     })
     if($fields.Count -ne 1){throw 'SAVE_FILENAME_NOT_UNIQUE'}
     $field=$fields[0]
     $native=Get-OwnedNativeHandle $field $dialog $app $saveOwned
     Click-SaveControl $field $dialog $saveOwned
     $dh=[IntPtr]$dialog.Current.NativeWindowHandle
     if(![RapidNative]::TypeFilename($dh,$native,[uint32][RapidNative]::Pid($dh),$path)){throw 'SAVE_KEYBOARD_FOCUS_OR_INPUT'}
     Wait-For {if([RapidNative]::ReadText($native) -ceq $path){$true}} 5 'SAVE_FILENAME_READBACK'|Out-Null
     Click-SaveControl (Find-NativeButton $dialog 'Save') $dialog $saveOwned
   }
   Wait-For {if(!(Find-OwnedDialog $window $app $title $saveOwned)){$true}} 15 'PDP_SAVE_DIALOG_NOT_SETTLED'|Out-Null
   if($Cancel){
     $null=Await-Control 'Dataset Save As cancelled. No destination file was written.' '' 25 'PDP_SAVE_CANCEL_NOT_OBSERVED'
     if(@(Get-ChildItem -LiteralPath $exportDir -Force).Count){throw 'PDP_SAVE_CANCEL_WROTE'}
   }else{
     Wait-For {if(Test-Path -LiteralPath $path -PathType Leaf){$true}} 45 'PDP_SAVE_OUTPUT_NOT_OBSERVED'|Out-Null
     $file=Get-Item -LiteralPath $path -Force
     if(($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $file.Length -le 0 -or $file.Length -gt 65536){throw 'EXPORT_DESTINATION_FILE_SCOPE'}
   }
 }
 function Capture-FullJourney {
   $raw=@(& $AuditPython -I -B $AuditScript @auditScope $Scratch $exportDir)
   if($LASTEXITCODE -ne 0 -or $raw.Count -ne 1){throw 'PDP_FULL_JOURNEY_AUDIT_FAILED'}
   $data=$raw[0]|ConvertFrom-Json -AsHashtable
   Same-Pair $data.endpoints
   if($data.version -ne 3 -or $data.versions -ne 4 -or $data.cancelled -ne 1 -or $data.consumed -ne 3 -or
      !$data.exports.cancel_destination_absent -or $data.exports.outputs.Count -ne 2){throw 'PDP_FULL_JOURNEY_AUDIT_SCOPE'}
   return (ConvertTo-Json -InputObject $data -Compress -Depth 12)
 }
 function Test-PdpDialogDismissed([IntPtr]$DialogHandle){
   Assert-Window $h $app
   if($DialogHandle -eq [IntPtr]::Zero){throw 'PDP_DIALOG_HANDLE_MISSING'}
   return ![RapidNative]::IsWindow($DialogHandle)
 }
 function Invoke-PdpImportStages([IntPtr]$DialogHandle){
   $script:stage='import-dialog-dismissal'
   Wait-For {Test-PdpDialogDismissed $DialogHandle} 35 'PDP_IMPORT_DIALOG_NOT_DISMISSED'|Out-Null
   Write-Host 'RAPID_SMOKE_PDP_DIALOG_DISMISSED'
   $script:stage='analyse-available'
   $null=Await-Control 'Analyse dataset' 'ControlType.Button' 35 'PDP_ANALYSE_ENABLED_NOT_OBSERVED'
   # UI readiness only, not proof of selected filename or upload.
   Write-Host 'RAPID_SMOKE_PDP_ANALYSE_ENABLED_OBSERVED'
   $script:stage='analyse-click'
   Click-Ordinary 'Analyse dataset'
   Write-Host 'RAPID_SMOKE_PDP_ANALYSE_CLICK_RETURNED'
   $script:stage='import-active-project'
   $null=Await-Control 'ACTIVE PROJECT' '' 90 'PDP_ACTIVE_PROJECT_NOT_OBSERVED'
   $script:stage='import-filename'
   $null=Await-Control 'rapid_synthetic_revenue.csv' '' 35 'PDP_IMPORT_FILENAME_NOT_OBSERVED'
   Write-Host 'RAPID_SMOKE_PDP_ACTIVE_PROJECT_FILENAME_OBSERVED'
 }
 function Invoke-OfflineChecks([string]$StageName,[int]$EnginePid=0,[switch]$ProbeIpc){
   if(!$OfflineMode){return}
   $ownedNow=Observe-Owned
   $pidList=@($ownedNow.Keys | Where-Object { [int]$_ -gt 0 } | Sort-Object)
   if(!$pidList.Count){throw 'PDP_OFFLINE_NO_OWNED_PIDS'}
   $sockRaw=@(& $AuditPython -I -B $OfflineBoundaryScript --snapshot-sockets ($pidList -join ','))
   if($LASTEXITCODE -ne 0 -or $sockRaw.Count -ne 1){throw 'PDP_OFFLINE_SOCKET_SNAPSHOT_FAILED'}
   $sockData=$sockRaw[0] | ConvertFrom-Json -AsHashtable
   if($sockData.loopback_only -ne $true -or @($sockData.non_loopback_endpoints).Count -ne 0){throw 'PDP_OFFLINE_NON_LOOPBACK_SOCKET'}
   Write-Output ('RAPID_OFFLINE_SOCKETS_LOOPBACK_ONLY stage='+$StageName+' pids='+$pidList.Count+' listeners='+@($sockData.loopback_listeners).Count+' nonLoopback=0')
   if($ProbeIpc){
     if($EnginePid -le 0){throw 'PDP_OFFLINE_ENGINE_PID_MISSING'}
     $engineExe = Join-Path (Split-Path $Exe) 'pilotodin-engine.exe'
     $engineListeners = @($sockData.loopback_listeners | Where-Object {
       $p = [int]$_.pid
       $_.local_ip -ceq '127.0.0.1' -and $handles.ContainsKey($p) -and $handles[$p].Image -ieq $engineExe
     })
     if($engineListeners.Count -ne 1){throw 'PDP_OFFLINE_ENGINE_LISTENER_AMBIGUOUS'}
     $enginePort=[int]$engineListeners[0].local_port
     $ipcRaw=@(& $AuditPython -I -B $OfflineBoundaryScript --probe-live-ipc $enginePort)
     if($LASTEXITCODE -ne 0 -or $ipcRaw.Count -ne 1){throw 'PDP_OFFLINE_IPC_NEGATIVES_FAILED'}
     $ipcData=$ipcRaw[0] | ConvertFrom-Json -AsHashtable
     if($ipcData.ok -ne $true -or [int]$ipcData.checks -lt 13){throw 'PDP_OFFLINE_IPC_NEGATIVES_INCOMPLETE'}
     Write-Output ('RAPID_OFFLINE_IPC_NEGATIVES_PASS port='+$enginePort+' checks='+$ipcData.checks)
   }
 }
 function Ordinary-Start([string]$Session){
   if($LocalWindows){
     if($Session -eq 'admission' -and ((Test-Path -LiteralPath (Join-Path $local 'com.pilotodin.studio')) -or
         (Test-Path -LiteralPath (Join-Path $roaming 'com.pilotodin.studio')))){throw 'PDP_LOCAL_PROFILE_EXISTS'}
     $raw=@(& $AuditPython -I -B $AuditScript @auditScope '--local-baseline' $Scratch $Session)
     if($LASTEXITCODE -ne 0 -or $raw.Count -ne 1 -or !($raw[0]|ConvertFrom-Json).baseline){throw 'PDP_LOCAL_BASELINE_REFUSED'}
   }
   $script:baseline=@{};foreach($row in Get-CimInstance Win32_Process){$baseline[[int]$row.ProcessId]=$true}
   $script:handles=@{};$script:closeAttempted=$false
   $out=Join-Path $Scratch ($Session+'-stdout.log');$err=Join-Path $Scratch ($Session+'-stderr.log')
   if((Test-Path -LiteralPath $out) -or (Test-Path -LiteralPath $err)){throw 'PDP_LOG_SCOPE'}
   $script:app=Start-Process -FilePath $Exe -WorkingDirectory (Split-Path $Exe) -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
   $script:h=Wait-For {
     if($app.HasExited){throw 'PDP_DESKTOP_EXITED'}
     $wins=@([RapidNative]::OwnedTop([uint32]$app.Id,'pilotODIN'))
     if($wins.Count -gt 1){throw 'PDP_TOPLEVEL_AMBIGUOUS'}
     if($wins.Count -eq 1){$wins[0]}
   } 100 'PDP_TOPLEVEL_NOT_OBSERVED'
   $script:window=$AE::FromHandle($h)
   Assert-Window $h $app
   Restore-Owned $h $app | Write-Host
   if(![RapidNative]::Responsive($h)){throw 'PDP_DESKTOP_UNRESPONSIVE'}
   $engineId=Check-Engine $app
   $script:currentEngineId=[int]$engineId
   $owned=Observe-Owned
   if(!$owned.ContainsKey([int]$engineId) -or !$handles.ContainsKey([int]$engineId) -or $handles[[int]$engineId].Image -ine (Join-Path (Split-Path $Exe) 'pilotodin-engine.exe')){throw 'PDP_ENGINE_IDENTITY'}
   Write-Output ('RAPID_SMOKE_PDP_UNINSTRUMENTED_START_PASS session='+$Session+' observed='+$handles.Count)
 }
 function Ordinary-Close([string]$Session){
   $null=Observe-Owned
   $script:closeAttempted=$true
   Send-OwnedClose $h $app
   if(!$app.WaitForExit(65000) -or $app.ExitCode -ne 0){throw 'PDP_NORMAL_CLOSE_NOT_SETTLED'}
   Wait-For {if(@($handles.Values|Where-Object {!$_.Settled()}).Count -eq 0){$true}} 20 'PDP_OBSERVED_HANDLES_NOT_SETTLED'|Out-Null
   $ownedPaths=@($Exe,(Join-Path (Split-Path $Exe) 'pilotodin-engine.exe'),(Join-Path (Split-Path $Exe) 'pilotodin-inference.exe'))
   Wait-For {if(!@(Get-CimInstance Win32_Process|Where-Object {$_.ExecutablePath -in $ownedPaths}).Count){$true}} 20 'PDP_EXACT_PATH_NOT_SETTLED'|Out-Null
   if($LocalWindows){
     $raw=@(& $AuditPython -I -B $AuditScript @auditScope '--local-settlement' $Scratch $Session)
     if($LASTEXITCODE -ne 0 -or $raw.Count -ne 1){throw 'PDP_LOCAL_SETTLEMENT_UNVERIFIED'}
     $settlement=$raw[0]|ConvertFrom-Json
     if($settlement.cleanSamples -ne 2 -or $settlement.survivors -ne 0){throw 'PDP_LOCAL_SETTLEMENT_UNVERIFIED'}
   }
   Write-Output ('RAPID_SMOKE_PDP_OBSERVED_LIFECYCLE_PASS session='+$Session+' observed='+$handles.Count)
   foreach($handle in $handles.Values){$handle.Dispose()}
   $script:handles=@{}
   $script:app=$null;$script:h=[IntPtr]::Zero;$script:window=$null
 }
 try{
    if($FullQualityJourney){
      $docs=[Environment]::GetFolderPath([Environment+SpecialFolder]::MyDocuments)
      if(!$docs -or $docs -cne (Join-Path $env:USERPROFILE 'Documents') -or
         !(Test-Path -LiteralPath $docs -PathType Container) -or (!$LocalWindows -and $env:GITHUB_RUN_ID -cnotmatch '^[0-9]+$')){throw 'EXPORT_DOCUMENTS_SCOPE'}
      for($parent=Get-Item -LiteralPath $docs;$parent;$parent=$parent.Parent){
        if($parent.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'EXPORT_DOCUMENTS_REPARSE'}
      }
      $exportSuffix=if($LocalWindows){$localLeaf}else{$env:GITHUB_RUN_ID}
      $exportDir=Join-Path $docs ('pilotodin-rapid-export-'+$exportSuffix)
      if(Test-Path -LiteralPath $exportDir){throw 'EXPORT_SCRATCH_EXISTS'}
      New-Item -ItemType Directory -Path $exportDir -ErrorAction Stop|Out-Null
    }
   $source=Capture-Endpoint '--endpoint-source'
   $sourceStamp=ConvertTo-Json -InputObject $source.external -Compress
   Write-Output 'RAPID_SMOKE_PDP_EXTERNAL_BASELINE_CAPTURED'
   if($LocalWindows){
     $stage='local-startup'
     Ordinary-Start 'admission'
     if($OfflineMode){Invoke-OfflineChecks 'admission' $script:currentEngineId}
     $stage='local-foreground'
     $entry=Wait-For {if(Find-OrdinaryControl 'Choose dataset file' 'ControlType.Button'){'file'}elseif(Find-OrdinaryControl 'New project: import dataset' 'ControlType.Button'){'home'}} 30 'PDP_LOCAL_IMPORT_CONTROL'
     if($entry -eq 'home'){Click-Ordinary 'New project: import dataset'}
     Click-Ordinary 'Choose dataset file'
     $probeOwned=Observe-Owned
     $probeDialog=Wait-For {Find-OwnedDialog $window $app 'Open' $probeOwned} 25 'PDP_LOCAL_IMPORT_DIALOG'
     $probeHandle=[IntPtr]$probeDialog.Current.NativeWindowHandle
     Invoke-NativeButton $probeDialog $app 'Cancel' $probeOwned
     Wait-For {Test-PdpDialogDismissed $probeHandle} 15 'PDP_LOCAL_IMPORT_CANCEL_NOT_SETTLED'|Out-Null
     $stage='local-normal-close'
     Ordinary-Close 'admission'
     if((ConvertTo-Json -InputObject (Capture-Endpoint '--endpoint-source').external -Compress) -cne $sourceStamp){throw 'PDP_LOCAL_PREIMPORT_SOURCE_DRIFT'}
   }
   $stage='first-start'
   Ordinary-Start 'first'
   $stage='import-navigation'
   $first=Wait-For {if(Find-OrdinaryControl 'Choose dataset file' 'ControlType.Button'){'file'}elseif(Find-OrdinaryControl 'New project: import dataset' 'ControlType.Button'){'home'}} 60 'PDP_IMPORT_CONTROL_NOT_OBSERVED'
   if($first -eq 'home'){Click-Ordinary 'New project: import dataset'}
   Click-Ordinary 'Choose dataset file'
   $stage='import-dialog'
   $dialogOwned=Observe-Owned
   $dialog=Wait-For {Find-OwnedDialog $window $app 'Open' $dialogOwned} 25 'PDP_IMPORT_DIALOG_NOT_OBSERVED'
   Set-NativeFilename $dialog $app $csv $dialogOwned
   $dialogHandle=[IntPtr]$dialog.Current.NativeWindowHandle
   if($dialogHandle -eq [IntPtr]::Zero -or !$dialogOwned.ContainsKey([int][RapidNative]::Pid($dialogHandle))){throw 'PDP_DIALOG_HANDLE_MISSING'}
   Invoke-NativeButton $dialog $app 'Open' $dialogOwned
   Write-Output 'RAPID_SMOKE_PDP_DIALOG_OPEN_POST_RETURNED'
   Invoke-PdpImportStages $dialogHandle
   $stage='import-endpoints'
   $pair=Capture-Endpoint '--endpoint-pair'
   if((ConvertTo-Json -InputObject $pair.external -Compress) -cne $sourceStamp){throw 'PDP_EXTERNAL_IMPORT_DRIFT'}
   $managedStamp=ConvertTo-Json -InputObject $pair.managed -Compress
   Write-Output 'RAPID_SMOKE_PDP_NATIVE_IMPORT_ENDPOINTS_PASS rows=24 columns=4'
   if($OfflineMode){
     $stage='offline-post-import'
     Invoke-OfflineChecks 'first-post-import' $script:currentEngineId -ProbeIpc
   }
   $stage='import-profile'
   $null=Await-Control '24 records · 4 fields · rapid_synthetic_revenue.csv' '' 90 'PDP_IMPORT_PROFILE_NOT_OBSERVED'
   Write-Host 'RAPID_SMOKE_PDP_IMPORT_PROFILE_OBSERVED'
   $stage='quality-v0'
   Click-Ordinary 'Quality'
   $null=Await-Control 'WORKING VERSION 0' '' 45
   Same-Pair (Capture-Endpoint '--endpoint-v0')
   $stage='quality-cancel'
   Click-Ordinary 'Review 1 safe fixes'
   $null=Await-Control 'Review exact dataset change' '' 25
   $null=Await-Control 'trim_whitespace' '' 25
   Click-Ordinary 'Cancel approval'
   Wait-For {if(!(Find-OrdinaryControl 'Review exact dataset change')){$true}} 15 'PDP_CANCEL_NOT_SETTLED'|Out-Null
   Same-Pair (Capture-Endpoint '--endpoint-v0-cancel')
   Write-Output 'RAPID_SMOKE_PDP_QUALITY_CANCEL_PASS version=0'
   $stage='quality-approve'
   Click-Ordinary 'Review 1 safe fixes'
   $null=Await-Control 'Review exact dataset change' '' 25
   $null=Await-Control 'trim_whitespace' '' 25
   Same-Pair (Capture-Endpoint '--endpoint-v0-review')
   Click-Ordinary 'Approve these changes'
   $null=Await-Control 'WORKING VERSION 1' '' 45
   Same-Pair (Capture-Endpoint '--endpoint-v1')
   Write-Output 'RAPID_SMOKE_PDP_QUALITY_APPROVAL_PASS version=1'
    $version=1
    if($FullQualityJourney){
      $stage='quality-undo'
      Click-JourneyControl 'History'
      Click-JourneyControl 'Undo'
      Click-JourneyControl 'Approve these changes'
      $null=Await-Control 'WORKING VERSION 2' '' 45
      $stage='quality-restore'
      Click-JourneyControl 'Restore' 'ControlType.Button' 'Version 1 · apply'
      Click-JourneyControl 'Approve these changes'
      $null=Await-Control 'WORKING VERSION 3' '' 45
      $version=3
      $stage='export-cancel'
      Assert-ExportSelection 'Version' 'v3 · restore'
      Assert-ExportSelection 'Format' 'CSV'
      Save-JourneyExport 'rapid_cancelled.csv' $true
      $stage='export-csv'
      Save-JourneyExport 'rapid_current_v3.csv'
      $stage='export-xlsx'
      Select-JourneyExport 'Version' 0x24 'v0 · original'
      Select-JourneyExport 'Format' 0x23 'Excel XLSX'
      Save-JourneyExport 'rapid_historical_v0.xlsx'
      if($OfflineMode){
        $stage='offline-post-export'
        Invoke-OfflineChecks 'first-post-export' $script:currentEngineId
      }
      $journeyEvidence=Capture-FullJourney
    }
   $stage='first-close'
   Ordinary-Close 'first'
    if($FullQualityJourney){
      if((Capture-FullJourney) -cne $journeyEvidence){throw 'PDP_FIRST_CLOSE_AUDIT_DRIFT'}
    }else{Same-Pair (Capture-Endpoint '--endpoint-v1')}
   $stage='reopen'
   Ordinary-Start 'reopen'
   if($OfflineMode){Invoke-OfflineChecks 'reopen' $script:currentEngineId}
   if($LocalWindows){
     $reopenView=Wait-For {
       if((Find-OrdinaryControl '24 records · 4 fields · rapid_synthetic_revenue.csv' '' $true) -or (Find-JoinedTextControl '24 records · 4 fields · rapid_synthetic_revenue.csv')){'home'}
       elseif((Find-OrdinaryControl "WORKING VERSION $version" '' $true) -or (Find-JoinedTextControl "WORKING VERSION $version")){'quality'}
     } 90 'PDP_REOPEN_VIEW_NOT_OBSERVED'
     if($reopenView -eq 'quality'){
       Click-Ordinary 'Home'
       $null=Await-Control '24 records · 4 fields · rapid_synthetic_revenue.csv' '' 45
     }
   }else{
     $null=Await-Control '24 records · 4 fields · rapid_synthetic_revenue.csv' '' 90
   }
   Click-Ordinary 'Quality'
   $null=Await-Control "WORKING VERSION $version" '' 45
    if($FullQualityJourney){
      if((Capture-FullJourney) -cne $journeyEvidence){throw 'PDP_REOPEN_AUDIT_DRIFT'}
    }else{Same-Pair (Capture-Endpoint '--endpoint-v1')}
   $stage='final-close'
   Ordinary-Close 'reopen'
    if($FullQualityJourney){
      if((Capture-FullJourney) -cne $journeyEvidence){throw 'PDP_FINAL_CLOSE_AUDIT_DRIFT'}
      Write-Output 'RAPID_SMOKE_PDP_FULL_JOURNEY_AUDIT_PASS version=3 exports=2'
    }else{Same-Pair (Capture-Endpoint '--endpoint-v1')}
   Write-Output 'RAPID_SMOKE_PDP_UNINSTRUMENTED_IMPORT_QUALITY_REOPEN_PASS'
   $passed=$true
 }catch{
   Write-Output ('RAPID_SMOKE_PDP_FAILURE stage='+$stage+' type='+$_.Exception.GetType().Name)
   try{
     if($app -and !$app.HasExited -and $h -ne [IntPtr]::Zero -and (!$LocalWindows -or [RapidNative]::Responsive($h))){
       Assert-Window $h $app
       $owned=Observe-Owned
       foreach($rootHandle in @($h)+@([RapidNative]::RenderChildren($h))){
         if(!$owned.ContainsKey([int][RapidNative]::Pid($rootHandle))){throw 'PDP_DIAGNOSTIC_ROOT_NOT_OWNED'}
         $element=$AE::FromHandle($rootHandle)
         if($element){Dump-Tree $element $stage $owned | Write-Host}
       }
       if($LocalWindows){
         function Esc-Ascii([string]$s){
           if(!$s){return ''}
           $sb=[System.Text.StringBuilder]::new()
           foreach($ch in $s.ToCharArray()){
             $code=[int]$ch
             if($code -ge 32 -and $code -le 126){[void]$sb.Append($ch)}
             else{[void]$sb.Append(('\u{0:x4}' -f $code))}
           }
           return $sb.ToString()
         }
         $textDump=@()
         foreach($rootHandle in @([RapidNative]::RenderChildren($h))){
           $element=$AE::FromHandle($rootHandle)
           if(!$element){continue}
           if($textDump.Count -eq 0){
             foreach($e in $element.FindAll($Scope,[System.Windows.Automation.Condition]::TrueCondition)){
               $c=$e.Current
               if(!$owned.ContainsKey([int]$c.ProcessId)){continue}
               if($c.Name -and $c.Name -match '(?i)(24|records|fields|rapid|Ready to explore|ACTIVE PROJECT|completeness|Open project|WORKING VERSION|Version |Review |trim_whitespace|Save As|Export)'){
                 $p=$null
                 try{$p=[System.Windows.Automation.TreeWalker]::ControlViewWalker.GetParent($e)}catch{}
                 $pType=if($p){$p.Current.ControlType.ProgrammaticName}else{''}
                 $pName=if($p){Esc-Ascii $p.Current.Name}else{''}
                 $sibs=0
                 if($p){
                   try{
                     $ch=[System.Windows.Automation.TreeWalker]::ControlViewWalker.GetFirstChild($p)
                     while($ch -and $sibs -lt 25){$sibs++;$ch=[System.Windows.Automation.TreeWalker]::ControlViewWalker.GetNextSibling($ch)}
                   }catch{}
                 }
                 $textDump+=,@{type=$c.ControlType.ProgrammaticName;name=(Esc-Ascii $c.Name);offscreen=[bool]$c.IsOffscreen;parentType=$pType;parentName=$pName;siblingCount=$sibs}
                 if($textDump.Count -ge 30){break}
               }
             }
           }
         }
         Write-Host ('RAPID_SMOKE_TEXT_DUMP '+(ConvertTo-Json -InputObject @($textDump) -Compress))
       }
     }
   }catch{Write-Host 'RAPID_SMOKE_PDP_DIAGNOSTIC_UNAVAILABLE'}
   throw
 }finally{
   if(!$passed -and $app -and !$app.HasExited -and !$closeAttempted -and $h -ne [IntPtr]::Zero -and (!$LocalWindows -or [RapidNative]::Responsive($h))){
     try{
       if($stage -in @('import-dialog','import-dialog-dismissal')){
         $finOwned=Observe-Owned
         $dialog=Find-OwnedDialog $window $app 'Open' $finOwned
         if($dialog){Invoke-NativeButton $dialog $app 'Cancel' $finOwned}
        }elseif($FullQualityJourney -and $stage -in @('export-cancel','export-csv','export-xlsx')){
          $finOwned=Observe-Owned
          $dialog=Find-OwnedDialog $window $app 'Save PilotODIN cleaned dataset (new file only)' $finOwned
          if($dialog){Invoke-NativeButton $dialog $app 'Cancel' $finOwned}
       }
       Send-OwnedClose $h $app
       [void]$app.WaitForExit(15000)
       Write-Output ('RAPID_SMOKE_PDP_FAILURE_CLOSE_OBSERVED exit='+$app.HasExited)
     }catch{Write-Output 'RAPID_SMOKE_PDP_FAILURE_CLOSE_UNVERIFIED'}
   }
   if(!$passed){
     try{
       $deadline=[DateTime]::UtcNow.AddSeconds(15)
       do{
         $unsettled=@($handles.Values|Where-Object {!$_.Settled()}).Count
         if($unsettled -eq 0){break}
         Start-Sleep -Milliseconds 250
       }while([DateTime]::UtcNow -lt $deadline)
       $ownedPaths=@($Exe,(Join-Path (Split-Path $Exe) 'pilotodin-engine.exe'),(Join-Path (Split-Path $Exe) 'pilotodin-inference.exe'))
       $remaining=@(Get-CimInstance Win32_Process|Where-Object {$_.ExecutablePath -in $ownedPaths}).Count
       Write-Host ('RAPID_PDP_FAILURE_SETTLEMENT_OBSERVED knownHandles='+$handles.Count+' unsettled='+$unsettled+' exactPathRemaining='+$remaining+' completeDescendantSettlement=UNVERIFIED')
     }catch{Write-Host 'RAPID_PDP_FAILURE_SETTLEMENT_UNVERIFIED'}
   }
   foreach($handle in $handles.Values){$handle.Dispose()}
 }
 return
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
