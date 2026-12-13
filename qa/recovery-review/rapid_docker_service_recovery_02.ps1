# Owner-authorised bounded service start, fresh disposable Windows runner only. No config, network, image pull, build or product changes.
$ErrorActionPreference='Stop'
if($env:GITHUB_REPOSITORY -cne 'Sonkhe-Shongwe/PilotODIN' -or $env:GITHUB_REF -cne 'refs/heads/qa/standing-hosted-engineering' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:RUNNER_OS -cne 'Windows' -or $env:RUNNER_ARCH -cne 'X64' -or $env:GITHUB_RUN_ATTEMPT -cne '1'){throw 'HOST_SCOPE'}
foreach($n in @('DOCKER_CONFIG','DOCKER_HOST','DOCKER_CONTEXT','DOCKER_TLS_VERIFY','DOCKER_CERT_PATH','GH_TOKEN','GITHUB_TOKEN','HF_TOKEN','HUGGING_FACE_HUB_TOKEN','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','SSH_AUTH_SOCK')){Remove-Item "Env:$n" -ErrorAction SilentlyContinue}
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
if(!$hostOk -or $env:ImageVersion -cne '20261207.389.1' -or ![Environment]::Is64BitProcess){throw 'HOST_NOT_ADMITTED'}
$system=Join-Path $env:SystemRoot 'System32'
$docker=Join-Path $system 'docker.exe'
$dockerd=Join-Path $system 'dockerd.exe'
$cmd=Get-Command docker.exe -CommandType Application -ErrorAction SilentlyContinue|Select-Object -First 1
if(!$cmd -or $cmd.Source -ine $docker){throw 'CLI_SHADOW_OR_PATH_NOT_ADMITTED'}
$trusted=@('S-1-5-18','S-1-5-32-544','S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464')
function CheckManaged([string]$p){
 $item=Get-Item -LiteralPath $p -Force
 if($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'MANAGED_BINARY_ALIAS'}
 $acl=Get-Acl -LiteralPath $p
 $owner=$acl.GetOwner([Security.Principal.SecurityIdentifier]).Value
 if($trusted -notcontains $owner){throw 'MANAGED_BINARY_OWNER'}
 foreach($ace in $acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])){
  if($ace.AccessControlType -eq 'Allow' -and !($ace.PropagationFlags -band [Security.AccessControl.PropagationFlags]::InheritOnly) -and ([int64]$ace.FileSystemRights -band 852310) -and $trusted -notcontains $ace.IdentityReference.Value){throw 'MANAGED_BINARY_WRITE_ACL'}
 }
 return (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash
}
foreach($dir in @($env:SystemRoot,$system)){if((Get-Item -LiteralPath $dir -Force).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'SYSTEM_PATH_ALIAS'}}
$cliHash=CheckManaged $docker
$daemonHash=CheckManaged $dockerd
$svc=Get-CimInstance Win32_Service -Filter "Name='docker'"
if(!$svc -or $svc.StartName -notin @('LocalSystem','NT AUTHORITY\SYSTEM') -or $svc.StartMode -eq 'Disabled'){throw 'MANAGED_SERVICE_IDENTITY'}
$escaped=[regex]::Escape($dockerd)
# The exact Microsoft installer registers --service-name docker; Moby 29.7.2
# prepends --run-service and retains that argument. Do not accept arbitrary flags.
$commandPattern='^(?:"'+$escaped+'"|'+$escaped+')\s+--run-service\s+--service-name\s+docker\s*
Emit 'RAPID_DOCKER_MANAGED_BINARIES' @{cli_sha256=$cliHash;daemon_sha256=$daemonHash;path_and_acl_pass=$true;service_identity_pass=$true}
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
$service=Get-Service -Name docker
$initial=[string]$service.Status
$started=$false
if($initial -eq 'Stopped'){
 Emit 'RAPID_DOCKER_SERVICE_START_INTENT' @{initial=$initial;scope='EXISTING_MANAGED_SERVICE_ON_FRESH_RUNNER';attempt=1}
 Start-Service -Name docker -ErrorAction Stop
 $started=$true
 $service.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Running,[TimeSpan]::FromSeconds(20))
}elseif($initial -ne 'Running'){throw 'SERVICE_STATE_NOT_ADMITTED'}
$service.Refresh()
Emit 'RAPID_DOCKER_SERVICE' @{initial=$initial;final=[string]$service.Status;start_requested=$started}
if($service.Status -ne 'Running'){throw 'SERVICE_NOT_RUNNING'}
if((CheckManaged $docker) -cne $cliHash -or (CheckManaged $dockerd) -cne $daemonHash){throw 'MANAGED_BINARY_DRIFT'}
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
if((CheckManaged $docker) -cne $cliHash -or (CheckManaged $dockerd) -cne $daemonHash){throw 'MANAGED_BINARY_DRIFT'}
$service.Refresh();if($service.Status -ne 'Running'){throw 'SERVICE_NOT_RUNNING_AT_USE'}
Emit 'RAPID_DOCKER_TERMINAL' @{admitted=$imageOk;reason=if($imageOk){'BOUNDED_SERVICE_AND_HOST_GUARDS_PASS'}else{'CACHED_IMAGE_NOT_ADMITTED'}}
if(!$imageOk){exit 1}

foreach($sample in @("$dockerd --run-service --service-name docker",('"' + $dockerd + '" --run-service --service-name docker'))){
 if($sample -notmatch $commandPattern){throw 'SERVICE_PATTERN_POSITIVE_CONTROL'}
}
foreach($sample in @("$dockerd --run-service --service-name other","$dockerd --run-service --service-name docker -H tcp://0.0.0.0:2375","$dockerd --run-service","C:\Temp\dockerd.exe --run-service --service-name docker")){
 if($sample -match $commandPattern){throw 'SERVICE_PATTERN_NEGATIVE_CONTROL'}
}
Emit 'RAPID_DOCKER_SERVICE_PATTERN_CONTROLS' @{positive=2;negative=4}
if($svc.PathName -notmatch $commandPattern){
 Emit 'RAPID_DOCKER_SERVICE_COMMAND_REFUSAL' @{managed_prefix=($svc.PathName -match ('^(?:"'+$escaped+'"|'+$escaped+')(?=\s|$)'));expected_service_name=($svc.PathName -match '(?i)(?:^|\s)--service-name\s+docker(?:\s|$)')}
 throw 'MANAGED_SERVICE_BINARY_MISMATCH'
}
Emit 'RAPID_DOCKER_MANAGED_BINARIES' @{cli_sha256=$cliHash;daemon_sha256=$daemonHash;path_and_acl_pass=$true;service_identity_pass=$true}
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
$service=Get-Service -Name docker
$initial=[string]$service.Status
$started=$false
if($initial -eq 'Stopped'){
 Emit 'RAPID_DOCKER_SERVICE_START_INTENT' @{initial=$initial;scope='EXISTING_MANAGED_SERVICE_ON_FRESH_RUNNER';attempt=1}
 Start-Service -Name docker -ErrorAction Stop
 $started=$true
 $service.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Running,[TimeSpan]::FromSeconds(20))
}elseif($initial -ne 'Running'){throw 'SERVICE_STATE_NOT_ADMITTED'}
$service.Refresh()
Emit 'RAPID_DOCKER_SERVICE' @{initial=$initial;final=[string]$service.Status;start_requested=$started}
if($service.Status -ne 'Running'){throw 'SERVICE_NOT_RUNNING'}
if((CheckManaged $docker) -cne $cliHash -or (CheckManaged $dockerd) -cne $daemonHash){throw 'MANAGED_BINARY_DRIFT'}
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
if((CheckManaged $docker) -cne $cliHash -or (CheckManaged $dockerd) -cne $daemonHash){throw 'MANAGED_BINARY_DRIFT'}
$service.Refresh();if($service.Status -ne 'Running'){throw 'SERVICE_NOT_RUNNING_AT_USE'}
Emit 'RAPID_DOCKER_TERMINAL' @{admitted=$imageOk;reason=if($imageOk){'BOUNDED_SERVICE_AND_HOST_GUARDS_PASS'}else{'CACHED_IMAGE_NOT_ADMITTED'}}
if(!$imageOk){exit 1}
