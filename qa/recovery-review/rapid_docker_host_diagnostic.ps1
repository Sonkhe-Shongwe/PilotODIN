# Read-only host admission diagnostic. No service, context, image or daemon changes.
$ErrorActionPreference='Stop'
if($env:GITHUB_REPOSITORY -cne 'Sonkhe-Shongwe/PilotODIN' -or $env:GITHUB_REF -cne 'refs/heads/qa/standing-hosted-engineering' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:RUNNER_OS -cne 'Windows' -or $env:RUNNER_ARCH -cne 'X64' -or $env:GITHUB_RUN_ATTEMPT -cne '1'){throw 'HOST_SCOPE'}
foreach($n in @('DOCKER_HOST','DOCKER_CONTEXT','DOCKER_TLS_VERIFY','DOCKER_CERT_PATH','GH_TOKEN','GITHUB_TOKEN','HF_TOKEN','HUGGING_FACE_HUB_TOKEN','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','SSH_AUTH_SOCK')){Remove-Item "Env:$n" -ErrorAction SilentlyContinue}
function Emit($label,$value){Write-Host ($label+' '+(ConvertTo-Json -InputObject $value -Compress -Depth 5))}
function Classify([string]$s){
 if($s -match '(?i)access is denied|permission denied|requires elevated'){return 'ACCESS_DENIED'}
 if($s -match '(?i)the system cannot find the file specified|cannot find the file|no such file or directory'){return 'ENDPOINT_OR_FILE_NOT_FOUND'}
 if($s -match '(?i)connection refused|cannot connect|error during connect|daemon is not running'){return 'DAEMON_CONNECT_FAILURE'}
 if($s -match '(?i)context.*(not found|does not exist)'){return 'CONTEXT_NOT_FOUND'}
 if($s -match '(?i)client version.*(too old|too new)|unsupported API'){return 'API_VERSION_MISMATCH'}
 if($s -match '(?i)no such image'){return 'CACHED_IMAGE_MISSING'}
 return 'UNCLASSIFIED'
}
$os=Get-CimInstance Win32_OperatingSystem
$lic=@(Get-CimInstance SoftwareLicensingProduct -Filter "ApplicationID='55c92734-d682-4d71-983e-d6ec3f16059f' AND LicenseStatus=1"|Where-Object {$_.Name -like 'Windows*'})
$hostOk=$os.BuildNumber -eq '20348' -and $os.Caption -match 'Windows Server 2022 (Standard|Datacenter)' -and $lic.Count -ge 1
$services=@(Get-Service -Name docker,com.docker.service -ErrorAction SilentlyContinue|ForEach-Object {@{name=$_.Name;status=[string]$_.Status}})
Emit 'RAPID_DOCKER_HOST' @{image=$env:ImageVersion;build=$os.BuildNumber;licences=$lic.Count;host_pass=$hostOk;services=$services}
$cmd=Get-Command docker.exe -CommandType Application -ErrorAction SilentlyContinue|Select-Object -First 1
if(!$cmd){Emit 'RAPID_DOCKER_TERMINAL' @{admitted=$false;reason='CLI_NOT_FOUND'};exit 1}
$docker=$cmd.Source
if($docker -notmatch '^C:\\Program Files\\(?:Docker|docker)\\(?:[^\\]+\\)*docker\.exe$'){Emit 'RAPID_DOCKER_TERMINAL' @{admitted=$false;reason='CLI_PATH_NOT_ADMITTED'};exit 1}
function Query([string]$id,[string[]]$argsList){
 $psi=[System.Diagnostics.ProcessStartInfo]::new()
 $psi.FileName=$docker;$psi.UseShellExecute=$false;$psi.RedirectStandardOutput=$true;$psi.RedirectStandardError=$true;$psi.CreateNoWindow=$true
 foreach($arg in $argsList){$psi.ArgumentList.Add($arg)}
 $p=[System.Diagnostics.Process]::Start($psi)
 try{
  $out=$p.StandardOutput.ReadToEndAsync();$err=$p.StandardError.ReadToEndAsync()
  if(!$p.WaitForExit(15000)){
   # Only the exact diagnostic CLI process; no daemon/service or descendant termination.
   $p.Kill();$p.WaitForExit(5000)|Out-Null
   Emit 'RAPID_DOCKER_QUERY' @{id=$id;exit=$null;class='TIMEOUT';settled=$p.HasExited}
   throw 'DIAGNOSTIC_TIMEOUT'
  }
  if(!$out.Wait(2000) -or !$err.Wait(2000)){throw 'DIAGNOSTIC_STREAM_UNSETTLED'}
  $rc=$p.ExitCode;$value=$out.Result.Trim();$errorText=$err.Result
  if($value.Length+$errorText.Length -gt 65536){throw 'DIAGNOSTIC_OUTPUT_BOUND'}
  $classification=if($rc -eq 0){'OK'}else{Classify ($value+' '+$errorText)}
  # Never emit arbitrary Docker output, paths, context endpoints or credentials.
  Emit 'RAPID_DOCKER_QUERY' @{id=$id;exit=$rc;class=$classification;settled=$true}
  return ,@{exit=$rc;value=$value}
 }finally{$p.Dispose()}
}
# Confirm local default route before any daemon connection.
$ctx=Query 'context_default' @('context','inspect','default','--format','{{.Endpoints.docker.Host}}')
$ctxOk=$ctx.exit -eq 0 -and $ctx.value -ceq 'npipe:////./pipe/docker_engine'
$selected=Query 'context_show' @('context','show')
$selectedOk=$selected.exit -eq 0 -and $selected.value -ceq 'default'
Emit 'RAPID_DOCKER_CONTEXT' @{local_default=$ctxOk;selected_default=$selectedOk}
if(!$ctxOk -or !$selectedOk){Emit 'RAPID_DOCKER_TERMINAL' @{admitted=$false;reason='CONTEXT_NOT_ADMITTED'};exit 1}
$v=Query 'server_version' @('version','--format','{{.Server.Version}}')
$i=Query 'server_info' @('info','--format','{{.OSType}}|{{.Architecture}}')
$versionOk=$v.exit -eq 0 -and $v.value -match '^\d+\.\d+\.\d+$' -and [version]$v.value -ge [version]'29.7.2'
$platformOk=$i.exit -eq 0 -and $i.value -match '^windows\|(x86_64|amd64)$'
$versionSafe=if($v.value -match '^\d+\.\d+\.\d+$'){$v.value}else{'WITHHELD'}
Emit 'RAPID_DOCKER_SERVER' @{version=$versionSafe;version_pass=$versionOk;windows_x64=$platformOk}
if(!$hostOk -or !$versionOk -or !$platformOk){Emit 'RAPID_DOCKER_TERMINAL' @{admitted=$false;reason='HOST_OR_SERVER_NOT_ADMITTED'};exit 1}
# Inspect only local image metadata; never pull an image.
$image=Query 'cached_image' @('image','inspect','mcr.microsoft.com/windows/servercore:ltsc2022')
$imageOk=$false
if($image.exit -eq 0){
 $im=@(ConvertFrom-Json -InputObject $image.value)[0]
 $digest=@($im.RepoDigests|Where-Object {$_ -ceq 'mcr.microsoft.com/windows/servercore@sha256:f1a914079973258061ddbc95a9af579eab2ee252a6fddb254b1be5d769761acd'}).Count -eq 1
 $imageOk=$digest -and $im.Os -eq 'windows' -and $im.Architecture -eq 'amd64' -and $im.OsVersion -match '^10\.0\.20348\.' -and $im.Id -match '^sha256:[0-9a-f]{64}$'
 Emit 'RAPID_DOCKER_IMAGE' @{digest_match=$digest;image_pass=$imageOk}
}
Emit 'RAPID_DOCKER_TERMINAL' @{admitted=$imageOk;reason=if($imageOk){'ALL_READ_ONLY_GUARDS_PASS'}else{'CACHED_IMAGE_NOT_ADMITTED'}}
if(!$imageOk){exit 1}
