param([Parameter(Mandatory=$true)][string]$Scratch)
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
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
class Probe {
 [STAThread] static void Main(string[] args) {
  Application.EnableVisualStyles();
  var form=new Form {Text="RAPID WebView2 synthetic probe", Width=900, Height=650, StartPosition=FormStartPosition.CenterScreen};
  var web=new WebView2 {Dock=DockStyle.Fill};
  form.Controls.Add(web);
  form.Shown += async (s,e) => {
   try {
    var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(args[0],"profile"));
    await web.EnsureCoreWebView2Async(env);
    File.WriteAllText(Path.Combine(args[0],"runtime.txt"),env.BrowserVersionString);
    web.CoreWebView2.WebMessageReceived += (sender,msg) => {
      var value=msg.TryGetWebMessageAsString();
      if(value=="selected:rapid_probe.csv" || value=="analysed:rapid_probe.csv")
       File.AppendAllText(Path.Combine(args[0],"events.txt"),value+Environment.NewLine);
    };
    web.NavigateToString(@"<!doctype html><html><head><meta charset='utf-8'><style>body{font:18px Arial;padding:30px}button{padding:12px}.file-choose{display:block;border:1px dashed #bfd6cc;border-radius:8px;max-width:330px;margin:24px auto 12px;padding:13px 18px;cursor:pointer;font-weight:700;color:#367f64;background:#f9fcfa;overflow-wrap:anywhere}.file-choose input{position:absolute;opacity:0;width:1px;height:1px}</style></head><body><button aria-label='New project: import dataset' id='new'>New project</button><section id='import' hidden><h3>Start with your dataset</h3><label class='file-choose'><input type='file' accept='.csv,.xlsx' id='file'><span id='name'>Choose a file</span></label><button id='analyse' disabled>Analyse dataset</button><div id='status' role='status'></div></section><script>document.getElementById('new').onclick=()=>document.getElementById('import').hidden=false;let f=document.getElementById('file'),a=document.getElementById('analyse');f.onchange=()=>{if(f.files.length){document.getElementById('name').textContent=f.files[0].name;a.disabled=false;chrome.webview.postMessage('selected:'+f.files[0].name)}};a.onclick=()=>{document.getElementById('status').textContent='Dataset imported and profiled successfully';chrome.webview.postMessage('analysed:'+f.files[0].name)}</script></body></html>");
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
$csv=Join-Path $Scratch 'rapid_probe.csv'
[IO.File]::WriteAllLines($csv,@('Region,Revenue','North,20'),[Text.UTF8Encoding]::new($false))
$hash=(Get-FileHash -LiteralPath $csv).Hash
$app=$null;$window=$null;$dialog=$null;$stage='launch';$passed=$false
try{
 $app=Start-Process -FilePath $exe -ArgumentList ('"'+$Scratch+'"') -WorkingDirectory $bin -PassThru
 $window=Wait-For {$app.Refresh();if($app.HasExited){if(Test-Path (Join-Path $Scratch 'host-error.txt')){Get-Content (Join-Path $Scratch 'host-error.txt') | Write-Host};throw 'PROBE_HOST_EXIT'};if($app.MainWindowHandle -ne 0){$AE::FromHandle($app.MainWindowHandle)}} 45 'PROBE_WINDOW'
 $stage='navigation'
 $nav=Wait-For {Find-Name $window 'New project: import dataset'} 35 'PROBE_NAV_NOT_ACCESSIBLE'
 Write-Output ("RAPID_UI_RUNTIME "+(Get-Content (Join-Path $Scratch 'runtime.txt') -Raw))
 Dump-Tree $window 'initial'
 Invoke-Control $nav
 $stage='file-control'
 $choose=Wait-For {Find-Name $window 'Choose a file'} 15 'PROBE_FILE_NOT_ACCESSIBLE'
 Dump-Tree $window 'import'
 Write-Output ("RAPID_UI_FILE_CONTROL type="+$choose.Current.ControlType.ProgrammaticName+" class="+$choose.Current.ClassName)
 Click-Owned $choose $app.MainWindowHandle
 $stage='file-dialog'
 $dialog=Wait-For {Find-OwnedDialog $window $app} 20 'PROBE_DIALOG_NOT_OBSERVED'
 Write-Output ("RAPID_UI_DIALOG_OBSERVED class="+$dialog.Current.ClassName+" pid="+$dialog.Current.ProcessId)
 Dump-Tree $dialog 'dialog'
 $stage='filename'
 Set-NativeFilename $dialog $app $csv
 $stage='open'
 Invoke-NativeButton $dialog $app 'Open'
 $stage='analysis'
 Wait-For {if((Test-Path (Join-Path $Scratch 'events.txt')) -and (Get-Content (Join-Path $Scratch 'events.txt') -Raw).Contains('selected:rapid_probe.csv')){$true}} 20 'PROBE_SELECTION_NOT_OBSERVED' | Out-Null
 $analyse=Wait-For {$e=Find-Name $window 'Analyse dataset';if($e -and $e.Current.IsEnabled){$e}} 15 'PROBE_ANALYSE_NOT_READY'
 Invoke-Control $analyse
 Wait-For {if((Get-Content (Join-Path $Scratch 'events.txt') -Raw).Contains('analysed:rapid_probe.csv')){$true}} 15 'PROBE_ANALYSE_NOT_OBSERVED' | Out-Null
 if((Get-FileHash -LiteralPath $csv).Hash -ne $hash){throw 'PROBE_SOURCE_CHANGED'}
 $passed=$true
 Write-Output 'RAPID_UI_INTERACTION_PASS fixture_only=true source_unchanged=true'
} catch {
 Write-Output ("RAPID_UI_FAILURE stage="+$stage+" reason="+$_.Exception.Message)
 if($window){Dump-Tree $window 'failure'}
 throw
} finally {
 if($app -and !$app.HasExited){
  try{
   $pending=Find-OwnedDialog $window $app
   if($pending){Invoke-NativeButton $pending $app 'Cancel';Wait-For {if(!(Find-OwnedDialog $window $app)){$true}} 5 'DIALOG_CANCEL_NOT_SETTLED' | Out-Null}
  }catch{Write-Output ("RAPID_UI_CANCEL_FAILED "+$_.Exception.Message)}
  [void]$app.CloseMainWindow()
  if(!$app.WaitForExit(15000)){Write-Output 'RAPID_UI_CLOSE_NOT_SETTLED';$app.Kill();$app.WaitForExit(5000)|Out-Null;if($passed){throw 'PROBE_GRACEFUL_CLOSE_FAILED'}}
  else{Write-Output ("RAPID_UI_CLOSE exit="+$app.ExitCode);if($passed -and $app.ExitCode -ne 0){throw 'PROBE_EXIT_NONZERO'}}
 }
}
Write-Output 'RAPID_UI_PROBE_COMPLETE_NO_PRODUCT_BUILD'
