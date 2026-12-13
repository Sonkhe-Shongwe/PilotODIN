param([Parameter(Mandatory=$true)][string]$Scratch,[Parameter(Mandatory=$true)][string]$ProductSmoke)
$ErrorActionPreference='Stop'
if($env:GITHUB_ACTIONS -ne 'true' -or $env:GITHUB_REPOSITORY -ne 'Sonkhe-Shongwe/PilotODIN' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted'){throw 'PROBE_HOST'}
if($env:GITHUB_REF -cne 'refs/heads/qa/standing-hosted-engineering' -or $env:GITHUB_RUN_ATTEMPT -cne '1'){throw 'PROBE_RUN_SCOPE'}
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
# Same previously pinned SDK, no new dependency version, product or external data.
$cs=Join-Path $bin 'ProfileProbe.cs'
@'
using System;
using System.IO;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
class ProfileProbe {
 [STAThread] static void Main(string[] args) {
  if(args.Length!=2) throw new ArgumentException("FIXTURE_ARGS");
  string mode=args[1];
  if(mode!="fragmented" && mode!="positive" && mode!="wrong" && mode!="mixed") throw new ArgumentException("FIXTURE_MODE");
  Application.EnableVisualStyles();
  var form=new Form {Text="RAPID profile observer fixture",Width=1000,Height=740,StartPosition=FormStartPosition.CenterScreen};
  var web=new WebView2 {Dock=DockStyle.Fill};
  form.Controls.Add(web);
  form.Shown+=async (s,e)=>{
   try {
    var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(args[0],"profile"));
    await web.EnsureCoreWebView2Async(env);
    string metrics=(mode=="positive" || mode=="fragmented")?"24 records &#183; 4 fields &#183; rapid_synthetic_revenue.csv":mode=="wrong"?"23 records &#183; 5 fields &#183; rapid_synthetic_revenue.csv":"24 records &#183; 5 fields &#183; rapid_synthetic_revenue.csv";
    string other=mode=="mixed"?"<section><h3>Other project</h3><p>23 records &#183; 4 fields &#183; other.csv</p></section>":"";
    string split=mode=="fragmented"?"<script>var p=document.getElementById('profile-metrics');p.textContent='';['24',' records \u00b7 ','4',' fields \u00b7 ','rapid_synthetic_revenue.csv'].forEach(function(t){p.appendChild(document.createTextNode(t));});</script>":"";
    string html="<!doctype html><html><head><meta charset='utf-8'><style>body{font:18px Arial;padding:24px}section{border:1px solid #aaa;padding:16px;margin:10px}p{margin:12px 0}strong{display:block}</style></head><body><main><section><div><span>ACTIVE PROJECT</span></div><h3>rapid_synthetic_revenue.csv</h3><p id='profile-metrics'>"+metrics+"</p><div><span>Ready to explore</span></div></section><div><div><strong>"+(mode=="wrong"?"23":"24")+"</strong><span>Records</span></div><div><strong>"+((mode=="positive" || mode=="fragmented")?"4":"5")+"</strong><span>Columns</span></div></div>"+other+"</main>"+split+"</body></html>";
    web.NavigationCompleted+=async (sender,eventArgs)=>{
     try{
      if(!eventArgs.IsSuccess){form.Close();return;}
      if(mode=="fragmented" || mode=="positive"){
       string check="(function(){var p=document.getElementById('profile-metrics');return !!p && p.childNodes.length==="+(mode=="fragmented"?"5":"1")+" && Array.prototype.every.call(p.childNodes,function(n){return n.nodeType===3;}) && p.textContent==='24 records \u00b7 4 fields \u00b7 rapid_synthetic_revenue.csv';})()";
       if(await web.CoreWebView2.ExecuteScriptAsync(check)!="true")throw new InvalidOperationException("FIXTURE_DOM_SHAPE");
      }
      File.WriteAllText(Path.Combine(args[0],"ready.txt"),form.Handle.ToInt64().ToString());
     }catch(Exception){File.WriteAllText(Path.Combine(args[0],"host-error.txt"),"HOST_FAILED");form.Close();}
    };
    web.NavigateToString(html);
   }catch(Exception){File.WriteAllText(Path.Combine(args[0],"host-error.txt"),"HOST_FAILED");form.Close();}
  };
  Application.Run(form);
  web.Dispose();
 }
}
'@ | Set-Content -LiteralPath $cs -Encoding utf8
$csc='C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$exe=Join-Path $bin 'ProfileProbe.exe'
& $csc /nologo /target:winexe /platform:x64 "/out:$exe" /r:System.Windows.Forms.dll /r:System.Drawing.dll "/r:$(Join-Path $bin 'Microsoft.Web.WebView2.Core.dll')" "/r:$(Join-Path $bin 'Microsoft.Web.WebView2.WinForms.dll')" $cs
if($LASTEXITCODE -ne 0){throw 'PROFILE_PROBE_COMPILE'}
# Reuse exact product interop and ownership/visibility observer, not simulated UIA.
& $ProductSmoke -Exe $exe -Scratch $Scratch -InteropOnly | Write-Host
$tokens=$null;$errors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile($ProductSmoke,[ref]$tokens,[ref]$errors)
if($errors.Count){throw 'PROFILE_PRODUCT_PARSE'}
foreach($name in @('Wait-For','Assert-Window','Observe-Owned','Find-OrdinaryControl','Await-Control')){
 $defs=@($ast.FindAll({param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -ceq $name},$true))
 if($defs.Count -ne 1){throw 'PROFILE_OBSERVER_IDENTITY'}
 . ([scriptblock]::Create($defs[0].Extent.Text))
}
$AE=[System.Windows.Automation.AutomationElement]
$Scope=[System.Windows.Automation.TreeScope]::Descendants
$expected='24 records · 4 fields · rapid_synthetic_revenue.csv'
$allowed=@($expected,'ACTIVE PROJECT','rapid_synthetic_revenue.csv','Ready to explore','24','23','4','5','Records','Columns','24 records','4 fields','5 fields','23 records','records ·','fields ·',' records · ',' fields · ','23 records · 5 fields · rapid_synthetic_revenue.csv','24 records · 5 fields · rapid_synthetic_revenue.csv','23 records · 4 fields · other.csv')
$results=@()
foreach($mode in @('fragmented','positive','wrong','mixed')){
 $case=Join-Path $Scratch $mode
 New-Item -ItemType Directory -Path $case | Out-Null
 $script:baseline=@{};foreach($row in Get-CimInstance Win32_Process){$baseline[[int]$row.ProcessId]=$true}
 $script:handles=@{};$script:app=$null;$script:h=[IntPtr]::Zero
 try{
  $app=Start-Process -FilePath $exe -ArgumentList ('"'+$case+'" '+$mode) -WorkingDirectory $bin -PassThru
  $h=Wait-For {
   if($app.HasExited){throw 'PROFILE_HOST_EXIT'}
   $ready=Join-Path $case 'ready.txt'
   if(Test-Path -LiteralPath $ready){
    $raw=Get-Content -LiteralPath $ready -Raw
    if($raw -match '^[0-9]+$'){
     $hw=[IntPtr]([long]$raw)
     if([RapidNative]::IsWindow($hw) -and [RapidNative]::Pid($hw) -eq $app.Id -and [RapidNative]::IsWindowVisible($hw)){$hw}
    }
   }
  } 40 'PROFILE_WINDOW_NOT_OBSERVED'
  if($mode -cin @('fragmented','positive')){Write-Output ('PROFILE_DOM_SHAPE_VERIFIED case='+$mode+' nodes='+$(if($mode -eq 'fragmented'){5}else{1}))}
  $null=Await-Control 'ACTIVE PROJECT' '' 20 'PROFILE_ACTIVE_NOT_OBSERVED'
  $null=Await-Control 'rapid_synthetic_revenue.csv' '' 20 'PROFILE_FILENAME_NOT_OBSERVED'
  $owned=Observe-Owned
  $exact=[bool](Find-OrdinaryControl $expected)
  $rows=@{}
  foreach($rootHandle in @($h)+@([RapidNative]::RenderChildren($h))){
   if(!$owned.ContainsKey([int][RapidNative]::Pid($rootHandle))){throw 'PROFILE_RENDER_OWNER'}
   $root=$AE::FromHandle($rootHandle)
   if(!$root){continue}
   foreach($el in $root.FindAll($Scope,[System.Windows.Automation.Condition]::TrueCondition)){
    $c=$el.Current
    if($c.Name -cnotin $allowed){continue}
    if(!$owned.ContainsKey([int]$c.ProcessId)){throw 'PROFILE_ELEMENT_OWNER'}
    $r=$c.BoundingRectangle
    $rid=$el.GetRuntimeId() -join ':'
    if(!$rid){throw 'PROFILE_RUNTIME_ID'}
    $rows[$rid]=@{name=$c.Name;visible=(!$c.IsOffscreen -and !$r.IsEmpty -and $r.Width -ge 1 -and $r.Height -ge 1);enabled=$c.IsEnabled;type=$c.ControlType.ProgrammaticName}
    if($rows.Count -gt 64){throw 'PROFILE_ROWS_BOUND'}
   }
  }
  if($mode -cin @('wrong','mixed') -and $exact){throw 'PROFILE_FALSE_POSITIVE'}
  if($mode -eq 'positive' -and !$exact){throw 'PROFILE_COMPOSED_NOT_OBSERVED'}
  $result=@{case=$mode;combined_exact=$exact;rows=@($rows.Values)}
  Write-Output ('PROFILE_UIA_ACTUAL '+(ConvertTo-Json -InputObject $result -Depth 5 -Compress))
  $results+=,$result
  $null=Observe-Owned
  Assert-Window $h $app
  if(![RapidNative]::PostMessage($h,16,[UIntPtr]::Zero,[IntPtr]::Zero)){throw 'PROFILE_CLOSE_POST'}
  if(!$app.WaitForExit(20000) -or $app.ExitCode -ne 0){throw 'PROFILE_CLOSE_UNSETTLED'}
  Wait-For {if(@($handles.Values|Where-Object {!$_.Settled()}).Count -eq 0){$true}} 20 'PROFILE_HANDLES_UNSETTLED'|Out-Null
  if(@(Get-CimInstance Win32_Process|Where-Object {$_.ExecutablePath -eq $exe}).Count){throw 'PROFILE_EXACT_PATH_UNSETTLED'}
  Write-Output ('PROFILE_SCOPED_SETTLED case='+$mode+' observed='+$handles.Count)
 }finally{
  if($app -and !$app.HasExited -and $h -ne [IntPtr]::Zero -and [RapidNative]::IsWindow($h) -and [RapidNative]::Pid($h) -eq $app.Id){
   [void][RapidNative]::PostMessage($h,16,[UIntPtr]::Zero,[IntPtr]::Zero)
   [void]$app.WaitForExit(15000)
  }
  foreach($handle in $handles.Values){$handle.Dispose()}
 }
}
if($results.Count -ne 4){throw 'PROFILE_CASE_COUNT'}
Write-Output ('PROFILE_FRAGMENTATION_TERMINAL_PASS fragmentedExact='+$results[0].combined_exact+' composedExact='+$results[1].combined_exact+' negativeCases=2 productBuild=false formalCredit=0')
