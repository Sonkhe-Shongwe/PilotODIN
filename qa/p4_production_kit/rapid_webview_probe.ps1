param([Parameter(Mandatory=$true)][string]$Scratch,[switch]$SaveProbe,[string]$ProductSmoke)
$ErrorActionPreference='Stop'
if($env:GITHUB_ACTIONS -ne 'true' -or $env:GITHUB_REPOSITORY -ne 'Sonkhe-Shongwe/PilotODIN' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted'){throw 'PROBE_HOST'}
if(Test-Path -LiteralPath $Scratch){throw 'PROBE_SCRATCH_EXISTS'}
New-Item -ItemType Directory -Path $Scratch | Out-Null
$version='1.0.2903.40'
$package=Join-Path $Scratch "microsoft.web.webview2.$version.nupkg"
$curl='C:\Windows\System32\curl.exe'
& $curl --disable --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --max-time 90 --max-filesize 67108864 --output $package "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/$version/microsoft.web.webview2.$version.nupkg"
if($LASTEXITCODE -ne 0){throw 'SDK_DOWNLOAD'}
$dotnet=(Get-Command dotnet.exe -CommandType Application -ErrorAction Stop).Source
& $dotnet nuget verify $package --all
if($LASTEXITCODE -ne 0){throw 'SDK_SIGNATURE'}
$sdkHash=(Get-FileHash -LiteralPath $package -Algorithm SHA256).Hash
if($sdkHash -ne 'EF128016DD1E51C59178C827ED5B8AA3322C57AFA8675D930F8109505542AD74'){throw 'SDK_HASH'}
Write-Output ("RAPID_UI_SDK version=$version sha256="+$sdkHash)
Add-Type -AssemblyName System.IO.Compression.FileSystem
$extract=Join-Path $Scratch 'sdk'
[IO.Compression.ZipFile]::ExtractToDirectory($package,$extract)
$license=@(Get-ChildItem -LiteralPath $extract -File | Where-Object {$_.Name -match 'license|notice'})
if(!$license.Count){throw 'SDK_NOTICE_NOT_FOUND'}
$bin=Join-Path $Scratch 'bin'
New-Item -ItemType Directory -Path $bin | Out-Null
foreach($name in @('Microsoft.Web.WebView2.Core.dll','Microsoft.Web.WebView2.WinForms.dll')){
  Copy-Item -LiteralPath (Join-Path $extract "lib/net462/$name") -Destination (Join-Path $bin $name)
}
Copy-Item -LiteralPath (Join-Path $extract 'runtimes/win-x64/native/WebView2Loader.dll') -Destination (Join-Path $bin 'WebView2Loader.dll')
$cs=Join-Path $bin 'Probe.cs'
@'
using System;
using System.IO;
using System.Windows.Forms;
using System.Runtime.InteropServices;
using System.Text.RegularExpressions;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
class Probe {
 [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr value);
 [STAThread] static void Main(string[] args) {
  SetProcessDpiAwarenessContext(new IntPtr(-4));
  Application.EnableVisualStyles();
  var form=new Form {Text="RAPID WebView2 synthetic probe", Width=900, Height=650, StartPosition=FormStartPosition.CenterScreen};
  var web=new WebView2 {Dock=DockStyle.Fill};
  form.Controls.Add(web);
  form.Shown += async (s,e) => {
   try {
    File.WriteAllText(Path.Combine(args[0],"window.txt"),form.Handle.ToInt64().ToString());
    var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(args[0],"profile"));
    await web.EnsureCoreWebView2Async(env);
    File.WriteAllText(Path.Combine(args[0],"runtime.txt"),env.BrowserVersionString);
    web.CoreWebView2.WebMessageReceived += (sender,msg) => {
      var value=msg.TryGetWebMessageAsString();
      if(value=="trusted:save" && args.Length==2 && args[1]=="save") {
       // Defer the modal until after the WebView2 message callback returns.
       form.BeginInvoke(new Action(() => {
       File.AppendAllText(Path.Combine(args[0],"events.txt"),"save:requested"+Environment.NewLine);
       try {
        using(var save=new SaveFileDialog {Title="Save PilotODIN cleaned dataset (new file only)",InitialDirectory=args[0],FileName="rapid_cancelled.csv",Filter="CSV dataset (*.csv)|*.csv",AutoUpgradeEnabled=true,OverwritePrompt=true}) {
         var outcome=save.ShowDialog(form);
         File.AppendAllText(Path.Combine(args[0],"events.txt"),(outcome==DialogResult.Cancel?"save:cancelled":"save:unexpected_accept")+Environment.NewLine);
        }
       } catch {File.AppendAllText(Path.Combine(args[0],"events.txt"),"save:exception"+Environment.NewLine);}
       }));
       return;
      }
      if(value=="selected:rapid_probe.csv" || value=="analysed:rapid_probe.csv" ||
         value=="trusted:home" || value=="trusted:file" || value=="trusted:analyse" ||
         Regex.IsMatch(value,@"^bounds:(home|file|analyse|save):[0-9]{1,5}:[0-9]{1,5}:[0-9]{1,5}:[0-9]{1,5}$"))
       File.AppendAllText(Path.Combine(args[0],"events.txt"),value+Environment.NewLine);
    };
    web.NavigateToString(@"<!doctype html><html><head><meta charset='utf-8'><style>body{font:18px Arial;padding:30px}button{padding:12px}.file-choose{display:block;border:1px dashed #bfd6cc;border-radius:8px;max-width:330px;margin:24px auto 12px;padding:13px 18px;cursor:pointer;font-weight:700;color:#367f64;background:#f9fcfa;overflow-wrap:anywhere}.file-choose input{position:absolute;opacity:0;width:1px;height:1px}</style></head><body><button aria-label='New project: import dataset' id='new'>New project</button><section id='import' hidden><h3>Start with your dataset</h3><label class='file-choose'><input type='file' accept='.csv,.xlsx' id='file'><span id='name'>Choose a file</span></label><button id='analyse' disabled>Analyse dataset</button><div id='status' role='status'></div><button id='save' hidden>Export dataset</button></section><script>document.getElementById('new').onclick=e=>{if(e.isTrusted)chrome.webview.postMessage('trusted:home');document.getElementById('import').hidden=false};let f=document.getElementById('file'),a=document.getElementById('analyse');f.onchange=()=>{if(f.files.length){document.getElementById('name').textContent=f.files[0].name;a.disabled=false;chrome.webview.postMessage('selected:'+f.files[0].name)}};f.closest('label').addEventListener('click',e=>{if(e.isTrusted)chrome.webview.postMessage('trusted:file')});a.onclick=e=>{if(e.isTrusted)chrome.webview.postMessage('trusted:analyse');document.getElementById('status').textContent='Dataset imported and profiled successfully';chrome.webview.postMessage('analysed:'+f.files[0].name);document.getElementById('save').hidden=false};document.getElementById('save').onclick=e=>{if(e.isTrusted)chrome.webview.postMessage('trusted:save')};setInterval(()=>{let target=!document.getElementById('save').hidden?'save':document.getElementById('import').hidden?'home':f.files.length?'analyse':'file';let el=target==='save'?document.getElementById('save'):target==='home'?document.getElementById('new'):target==='file'?f.closest('label'):a;if(el.disabled)return;let r=el.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2,d=devicePixelRatio;if(r.width>0&&r.height>0&&el.contains(document.elementFromPoint(x,y)))chrome.webview.postMessage(['bounds',target,Math.round(x*d),Math.round(y*d),Math.round(innerWidth*d),Math.round(innerHeight*d)].join(':'))},400)</script></body></html>");
   } catch(Exception ex) {File.WriteAllText(Path.Combine(args[0],"host-error.txt"),ex.ToString());form.Close();}
  };
  Application.Run(form);
  web.Dispose();
 }
}
'@ | Set-Content -LiteralPath $cs -Encoding utf8
$csc='C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$exe=Join-Path $bin 'Probe.exe'
& $csc /nologo /target:winexe /platform:x64 "/out:$exe" /r:System.Windows.Forms.dll /r:System.Drawing.dll "/r:$(Join-Path $bin 'Microsoft.Web.WebView2.Core.dll')" "/r:$(Join-Path $bin 'Microsoft.Web.WebView2.WinForms.dll')" $cs
if($LASTEXITCODE -ne 0){throw 'PROBE_COMPILE'}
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
 public static int[] ClickChecked(IntPtr h,uint pid,int x,int y,int w,int height) {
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
   mouse_event(2,0,0,0,UIntPtr.Zero);mouse_event(4,0,0,0,UIntPtr.Zero);
   return new int[]{cw,ch};
  }finally{SetThreadDpiAwarenessContext(old);}
 }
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
   if($c.ClassName -notin @('#32770','Edit','Button','ComboBox','ComboBoxEx32') -and $c.Name -notmatch '^(New project: import dataset|Start with your dataset|Choose a file(: No file chosen)?|Analyse dataset|Open|Cancel|File name:|Dataset imported and profiled successfully|rapid_probe\.csv)$'){continue}
   $name=if($c.Name -match '^(New project: import dataset|Start with your dataset|Choose a file(: No file chosen)?|Analyse dataset|Open|Cancel|File name:|Dataset imported and profiled successfully|rapid_probe\.csv)$'){$c.Name}else{''}
   $rows+=@{name=$name;type=$c.ControlType.ProgrammaticName;class=$c.ClassName;id=$c.AutomationId;enabled=$c.IsEnabled;offscreen=$c.IsOffscreen;pid=$c.ProcessId}
   if($rows.Count -ge 30){break}
  }
  Write-Output ("RAPID_UI_TREE "+$Stage+" "+(ConvertTo-Json -InputObject $rows -Depth 3 -Compress))
 } catch {Write-Output ("RAPID_UI_TREE_ERROR "+$Stage+" "+$_.Exception.GetType().Name)}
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
# For the focused Save As fixture, load the exact production witness detector.
if($SaveProbe){
 if(!$ProductSmoke -or !(Test-Path -LiteralPath $ProductSmoke -PathType Leaf)){throw 'PRODUCT_SMOKE_SCOPE'}
 $tokens=$null;$errors=$null
 $ast=[System.Management.Automation.Language.Parser]::ParseFile($ProductSmoke,[ref]$tokens,[ref]$errors)
 if($errors.Count -ne 0){throw 'PRODUCT_SMOKE_SYNTAX'}
 $detector=@($ast.FindAll({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -ceq 'Find-OwnedDialog'},$true))
 if($detector.Count -ne 1){throw 'PRODUCT_DIALOG_DETECTOR_IDENTITY'}
 . ([scriptblock]::Create($detector[0].Extent.Text))
 Write-Output 'RAPID_UI_EXACT_PRODUCT_DIALOG_DETECTOR'
}
function Report-SaveDialog($Process,[IntPtr]$Main){
 $condition=[System.Windows.Automation.PropertyCondition]::new($AE::ClassNameProperty,'#32770')
 $owned=0;$title=0;$rootOwner=0;$visible=0
 foreach($d in $Root.FindAll([System.Windows.Automation.TreeScope]::Children,$condition)){
  $c=$d.Current
  if($c.ProcessId -ne $Process.Id){continue}
  $owned++
  if($c.Name -ceq 'Save PilotODIN cleaned dataset (new file only)'){$title++}
  if($c.NativeWindowHandle -ne 0 -and [RapidNative]::GetAncestor([IntPtr]$c.NativeWindowHandle,3) -eq $Main){$rootOwner++}
  if(!$c.IsOffscreen){$visible++}
 }
 Write-Output ("RAPID_UI_SAVE_DIALOG_FACTS same_pid="+$owned+" exact_title="+$title+" root_owner="+$rootOwner+" visible="+$visible)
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
 Write-Output ("RAPID_UI_FILENAME_SET class="+$field.Current.ClassName+" id="+$field.Current.AutomationId)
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
# The fixture publishes its own actual HWND; never infer it solely from
# Process.MainWindowHandle or the accessibility object's handle.
$events=Join-Path $Scratch 'events.txt'
function Event-Seen([string]$Name){
 if(Test-Path -LiteralPath $events){return $Name -cin @(Get-Content -LiteralPath $events -ErrorAction SilentlyContinue)}
 return $false
}
function Read-Target([string]$Target){
 if(!(Test-Path -LiteralPath $events)){return}
 $pattern='^bounds:'+$Target+':([0-9]{1,5}):([0-9]{1,5}):([0-9]{1,5}):([0-9]{1,5})$'
 $lines=@(Get-Content -LiteralPath $events -ErrorAction SilentlyContinue | Where-Object {$_ -match $pattern})
 if($lines.Count -gt 0 -and $lines[-1] -match $pattern){
  [pscustomobject]@{X=[int]$Matches[1];Y=[int]$Matches[2];W=[int]$Matches[3];H=[int]$Matches[4];Count=$lines.Count}
 }
}
function Click-Target([IntPtr]$Handle,$Process,[string]$Target){
 [void][RapidNative]::SetForegroundWindow($Handle)
 Start-Sleep -Milliseconds 250
 $prior=Read-Target $Target
 $count=if($prior){$prior.Count}else{0}
 $b=Wait-For {$next=Read-Target $Target;if($next -and $next.Count -gt $count){$next}} 12 ('FRESH_TARGET_'+$Target)
 $Process.Refresh()
 $native=[RapidNative]::ClientSize($Handle)
 $legacy=[RapidNative+RECT]::new()
 $legacyOk=[RapidNative]::GetClientRect($Handle,[ref]$legacy)
 Write-Output ("RAPID_UI_GEOMETRY target="+$Target+" dom="+$b.W+"x"+$b.H+" native="+$native[0]+"x"+$native[1]+" legacy="+($legacy.Right-$legacy.Left)+"x"+($legacy.Bottom-$legacy.Top)+" legacy_ok="+$legacyOk+" process_handle_match="+($Process.MainWindowHandle -eq $Handle)+" iconic="+[RapidNative]::IsIconic($Handle))
 $clicked=[RapidNative]::ClickChecked($Handle,[uint32]$Process.Id,$b.X,$b.Y,$b.W,$b.H)
 Write-Output ("RAPID_UI_CHECKED_CLICK target="+$Target+" client="+$clicked[0]+"x"+$clicked[1])
}
$csv=Join-Path $Scratch 'rapid_probe.csv'
[IO.File]::WriteAllLines($csv,@('Region,Revenue','North,20'),[Text.UTF8Encoding]::new($false))
$hash=(Get-FileHash -LiteralPath $csv).Hash
$app=$null;$window=$null;$handle=[IntPtr]::Zero;$stage='launch';$passed=$false
try{
 $launchArgs='"'+$Scratch+'"'
 if($SaveProbe){$launchArgs+=' save'}
 $app=Start-Process -FilePath $exe -ArgumentList $launchArgs -WorkingDirectory $bin -PassThru
 $handleFile=Join-Path $Scratch 'window.txt'
 $handle=Wait-For {
  $app.Refresh()
  if($app.HasExited){throw 'PROBE_HOST_EXIT'}
  if(Test-Path -LiteralPath $handleFile){
   $raw=Get-Content -LiteralPath $handleFile -Raw
   if($raw -match '^[0-9]+$'){
    $h=[IntPtr]([long]$raw)
    if([RapidNative]::IsWindow($h) -and [RapidNative]::Pid($h) -eq $app.Id -and [RapidNative]::GetAncestor($h,2) -eq $h -and [RapidNative]::IsWindowVisible($h)){$h}
   }
  }
 } 45 'PROBE_EXPLICIT_WINDOW'
 $window=$AE::FromHandle($handle)
 $stage='home'
 Click-Target $handle $app 'home'
 Wait-For {if(Event-Seen 'trusted:home'){$true}} 10 'HOME_TRUST_NOT_OBSERVED'|Out-Null
 $stage='file'
 Click-Target $handle $app 'file'
 $stage='file-dialog'
 $dialog=Wait-For {Find-OwnedDialog $window $app} 20 'PROBE_DIALOG_NOT_OBSERVED'
 Write-Output 'RAPID_UI_OWNED_DIALOG_OBSERVED'
 Set-NativeFilename $dialog $app $csv
 Invoke-NativeButton $dialog $app 'Open'
 $stage='selection'
 Wait-For {if((Event-Seen 'selected:rapid_probe.csv') -and (Event-Seen 'trusted:file')){$true}} 20 'PROBE_SELECTION_NOT_OBSERVED'|Out-Null
 $stage='analyse'
 Click-Target $handle $app 'analyse'
 Wait-For {if((Event-Seen 'analysed:rapid_probe.csv') -and (Event-Seen 'trusted:analyse')){$true}} 15 'PROBE_ANALYSE_NOT_OBSERVED'|Out-Null
 if((Get-FileHash -LiteralPath $csv).Hash -ne $hash){throw 'PROBE_SOURCE_CHANGED'}
 if($SaveProbe){
  $stage='save-dialog'
  $title='Save PilotODIN cleaned dataset (new file only)'
  Click-Target $handle $app 'save'
  Wait-For {if(Event-Seen 'save:requested'){$true}} 10 'SAVE_REQUEST_NOT_OBSERVED'|Out-Null
  Write-Output 'RAPID_UI_SAVE_REQUEST_TRUSTED'
  try{$dialog=Wait-For {Find-OwnedDialog $window $app $title} 20 'SAVE_PRODUCT_DETECTOR_NOT_OBSERVED'}catch{Report-SaveDialog $app $handle;throw}
  Report-SaveDialog $app $handle
  Write-Output 'RAPID_UI_SAVE_PRODUCT_DETECTOR_PASS'
  $destination=Join-Path $Scratch 'rapid_cancelled.csv'
  if(Test-Path -LiteralPath $destination){throw 'SAVE_FIXTURE_DESTINATION_EXISTS'}
  Set-NativeFilename $dialog $app $destination
  Invoke-NativeButton $dialog $app 'Cancel'
  Wait-For {if(Event-Seen 'save:cancelled'){$true}} 15 'SAVE_CANCEL_NOT_OBSERVED'|Out-Null
  if(Test-Path -LiteralPath $destination){throw 'SAVE_FIXTURE_DESTINATION_WRITTEN'}
  Write-Output 'RAPID_UI_SAVE_CANCEL_PASS no_file=true'
  $stage='save-complete'
 }
 $stage='minimize-restore'
 [void][RapidNative]::ShowWindow($handle,6)
 Wait-For {if([RapidNative]::IsIconic($handle)){$true}} 5 'MINIMIZE_NOT_OBSERVED'|Out-Null
 $min=[RapidNative]::ClientSize($handle)
 Write-Output ("RAPID_UI_MINIMIZED_CLIENT "+$min[0]+"x"+$min[1])
 [void][RapidNative]::ShowWindow($handle,9)
 Wait-For {if(![RapidNative]::IsIconic($handle)){$true}} 5 'RESTORE_NOT_OBSERVED'|Out-Null
 $restored=[RapidNative]::ClientSize($handle)
 if($restored[0] -le 0 -or $restored[1] -le 0){throw 'RESTORED_CLIENT_EMPTY'}
 Write-Output ("RAPID_UI_RESTORED_CLIENT "+$restored[0]+"x"+$restored[1])
 $passed=$true
 Write-Output 'RAPID_UI_INTERACTION_PASS fixture_only=true source_unchanged=true'
}catch{
 Write-Output ("RAPID_UI_FAILURE stage="+$stage+" reason="+$_.Exception.Message)
 throw
}finally{
 if($app -and !$app.HasExited){
  if($stage -eq 'save-dialog' -and $window){
   try{$pending=Find-OwnedDialog $window $app 'Save PilotODIN cleaned dataset (new file only)';if($pending){Invoke-NativeButton $pending $app 'Cancel'}}catch{Write-Output 'RAPID_UI_SAVE_CANCEL_UNVERIFIED'}
  }
  if($stage -eq 'file-dialog' -and $window){
   try{$pending=Find-OwnedDialog $window $app;if($pending){Invoke-NativeButton $pending $app 'Cancel'}}catch{Write-Output 'RAPID_UI_CANCEL_UNVERIFIED'}
  }
  if($handle -ne [IntPtr]::Zero -and [RapidNative]::IsWindow($handle) -and [RapidNative]::Pid($handle) -eq $app.Id){
   if(![RapidNative]::PostMessage($handle,16,[UIntPtr]::Zero,[IntPtr]::Zero)){throw 'PROBE_CLOSE_POST'}
   if(!$app.WaitForExit(15000)){throw 'PROBE_GRACEFUL_CLOSE_FAILED'}
   Write-Output ("RAPID_UI_CLOSE exit="+$app.ExitCode)
   if($app.ExitCode -ne 0){throw 'PROBE_EXIT_NONZERO'}
  }else{throw 'PROBE_CLOSE_IDENTITY_UNAVAILABLE'}
 }
}
if(!$passed){throw 'PROBE_NOT_PASSED'}
Write-Output 'RAPID_UI_PROBE_COMPLETE_NO_PRODUCT_BUILD'
