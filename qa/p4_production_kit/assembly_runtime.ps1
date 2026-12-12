param([switch]$AdmissionOnly)
$ErrorActionPreference = 'Stop'
# Prepared assembly adapter. No workflow is bound or activated.
if($env:PILLOW_OPERATION -cne 'P4-D1-STATIC-ASSEMBLY-01' -or $env:GITHUB_ACTIONS -cne 'true' -or $env:GITHUB_REPOSITORY -cne 'Sonkhe-Shongwe/PilotODIN' -or $env:GITHUB_REF -cne 'refs/heads/qa/standing-hosted-engineering'){throw 'ASSEMBLY_HOST_SCOPE'}
$ProgressPreference = 'SilentlyContinue'
function Require([bool]$ok,[string]$why) { if(-not $ok) { throw $why } }
function Emit([string]$label,$v) { Write-Host ($label+' '+($v|ConvertTo-Json -Compress -Depth 6)) }
function Dock([string[]]$arguments) {
  $out = & $script:docker @arguments 2>&1
  $code = $LASTEXITCODE
  if($code -ne 0){ Emit 'M01_DOCKER_FAILURE' @{stage=$script:stage;exit=$code}; throw ('DOCKER_'+$script:stage) }
  return ($out -join [Environment]::NewLine)
}
Require ($env:RUNNER_ENVIRONMENT -eq 'github-hosted' -and $env:RUNNER_OS -eq 'Windows' -and $env:RUNNER_ARCH -eq 'X64' -and $env:GITHUB_RUN_ATTEMPT -eq '1') 'HOST_PROFILE'
foreach($n in @('DOCKER_HOST','DOCKER_CONTEXT','DOCKER_TLS_VERIFY','DOCKER_CERT_PATH','GH_TOKEN','GITHUB_TOKEN','HF_TOKEN','HUGGING_FACE_HUB_TOKEN','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','SSH_AUTH_SOCK')) { Remove-Item "Env:$n" -ErrorAction SilentlyContinue }
$stage='host'
$docker=[string](Get-Command docker.exe -CommandType Application -ErrorAction Stop|Select-Object -First 1).Source
$os=Get-CimInstance Win32_OperatingSystem
$edition=[string]$os.Caption
$licenses=@(Get-CimInstance SoftwareLicensingProduct -Filter "ApplicationID='55c92734-d682-4d71-983e-d6ec3f16059f' AND LicenseStatus=1" | Where-Object { $_.Name -like 'Windows*' })
$version=Dock @('version','--format','{{.Server.Version}}')
$platform=Dock @('info','--format','{{.OSType}}|{{.Architecture}}')
$context=Dock @('context','inspect','default','--format','{{.Endpoints.docker.Host}}')
Emit 'M01_HOST' @{image=$env:ImageVersion;build=[string]$os.BuildNumber;edition=$edition;activeWindowsLicenses=$licenses.Count;docker=$version;platform=$platform;localDaemon=($context -eq 'npipe:////./pipe/docker_engine')}
Require ($os.BuildNumber -eq '20348' -and $edition -match 'Windows Server 2022 (Standard|Datacenter)' -and $licenses.Count -ge 1) 'HOST_LICENSE_OR_BUILD_NOT_OBSERVED'
Require ($platform -match '^windows\|(x86_64|amd64)$' -and $context -eq 'npipe:////./pipe/docker_engine') 'LOCAL_DOCKER_ENGINE_NOT_OBSERVED'
Require ($version -match '^\d+\.\d+\.\d+$' -and [version]$version -ge [version]'29.7.2') 'DOCKER_VERSION_NOT_ADMITTED'
$stage='cached_image'
$image='mcr.microsoft.com/windows/servercore:ltsc2022'
$expected='mcr.microsoft.com/windows/servercore@sha256:f1a914079973258061ddbc95a9af579eab2ee252a6fddb254b1be5d769761acd'
$im=@((Dock @('image','inspect',$image)|ConvertFrom-Json))[0]
$matchingDigests=@($im.RepoDigests|Where-Object {$_ -eq $expected})
Emit 'M01_CACHED_IMAGE' @{repoDigestMatch=($matchingDigests.Count -eq 1);imageId=$im.Id;os=$im.Os;osVersion=$im.OsVersion;arch=$im.Architecture}
Require ($matchingDigests.Count -eq 1 -and $im.Os -eq 'windows' -and $im.Architecture -eq 'amd64' -and $im.OsVersion -match '^10\.0\.20348\.' -and $im.Id -match '^sha256:[0-9a-f]{64}$') 'CACHED_IMAGE_IDENTITY_NOT_ADMITTED'
if($AdmissionOnly){
  Emit 'M01_HOST_ADMISSION_PASS' @{scope='READ_ONLY_HOST_AND_CACHED_IMAGE';build=[string]$os.BuildNumber;activeWindowsLicenses=$licenses.Count;cachedImageVerified=$true}
  return
}
$stage='scratch'
$root=Join-Path $env:RUNNER_TEMP 'P4-D1-STATIC-ASSEMBLY-01-runtime'
Require (!(Test-Path -LiteralPath $root)) 'SCRATCH_EXISTS'
$null=New-Item -ItemType Directory -Path $root
$owned=$null
$handoffReady=$false
$stage='acquire'
function Capture([string]$exe,[string[]]$a){
  $v=& $exe @a 2>&1
  $rc=$LASTEXITCODE
  if($rc -ne 0){Emit 'M01_NATIVE_FAILURE' @{stage=$script:stage;exit=$rc;detail=(@($v|Select-Object -Last 8) -join ' ')};throw ('NATIVE_'+$script:stage)}
  return ($v -join [Environment]::NewLine)
}
function Asset([string]$name,[string]$url,[long]$bytes,[string]$sha,[string]$destination){
  $script:stage='acquire_'+$name
  $zip=Join-Path $root ($name+'.zip')
  $null=Capture $curl @('--fail','--location','--silent','--show-error','--max-time','240','--proto','=https','--proto-redir','=https','--output',$zip,$url)
  $actual=(Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant()
  $size=(Get-Item -LiteralPath $zip).Length
  Emit 'M01_ASSET' @{name=$name;bytes=$size;sha256=$actual}
  Require ($actual -eq $sha -and $size -eq $bytes) 'ASSET_IDENTITY'
  $dir=Join-Path $root $destination
  $null=New-Item -ItemType Directory -Path $dir
  $script:stage='extract_'+$name
  $null=Capture $tar @('-xf',$zip,'-C',$dir)
  Remove-Item -LiteralPath $zip -Force
}
try{
  $stage='build_script'
  $code=@'
param([switch]$FixtureOnly)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
function Require([bool]$ok,[string]$why){if(!$ok){throw $why}}
function Emit([string]$label,$v){Write-Host ($label+' '+($v|ConvertTo-Json -Compress -Depth 5))}
function Run([string]$exe,[string[]]$a){
  & $exe @a
  $rc=$LASTEXITCODE
  Emit 'M01_NATIVE_EXIT' @{stage=$script:stage;exit=$rc}
  Require ($rc -eq 0) ('NATIVE_'+$script:stage)
}
function Offline([string]$when){
  $ips=@([Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()|Where-Object {$_.OperationalStatus -eq 'Up'}|ForEach-Object {$_.GetIPProperties().UnicastAddresses}|Where-Object {-not [Net.IPAddress]::IsLoopback($_.Address) -and -not $_.Address.Equals([Net.IPAddress]::Any) -and -not $_.Address.Equals([Net.IPAddress]::IPv6Any)})
  $routes=@(Get-NetRoute -ErrorAction Stop|Where-Object {$_.DestinationPrefix -in @('0.0.0.0/0','::/0')})
  Emit 'M01_BUILD_ISOLATION' @{when=$when;nonLoopbackAddressCount=$ips.Count;defaultRouteCount=$routes.Count}
  Require ($ips.Count -eq 0 -and $routes.Count -eq 0) 'OFFLINE_INTERVAL'
}
function UnitEvidence([string]$json,[string]$sourceRoot){
  # Separate assignment intentionally avoids legacy pipeline array wrapping.
  $parsed=ConvertFrom-Json -InputObject $json -ErrorAction Stop
  $type=if($null -eq $parsed){'null'}else{$parsed.GetType().FullName}
  $rows=0;$reg=0;$dl=0;$bad=0;$invalid=0
  $regPath=[IO.Path]::GetFullPath((Join-Path $sourceRoot 'ggml\src\ggml-backend-reg.cpp'))
  $dlPath=[IO.Path]::GetFullPath((Join-Path $sourceRoot 'ggml\src\ggml-backend-dl.cpp'))
  foreach($row in $parsed){
    $rows++
    if($null -eq $row -or $row.file -isnot [string] -or $row.command -isnot [string]){$invalid++;continue}
    $path=$row.file.Replace('/','\')
    if(-not [IO.Path]::IsPathRooted($path)){
      if($row.directory -isnot [string]){$invalid++;continue}
      $path=Join-Path ($row.directory.Replace('/','\')) $path
    }
    $path=[IO.Path]::GetFullPath($path)
    if($path -ieq $regPath){$reg++}
    elseif($path -ieq $dlPath){$dl++}
    else{continue}
    if($row.command -match '\bGGML_BACKEND_DL\b' -or $row.command -match '-march=native' -or $row.command -notmatch '(?:^|\s)"?-march=x86-64"?(?:\s|$)'){$bad++}
  }
  return [pscustomobject]@{rawType=$type;rows=$rows;reg=$reg;dl=$dl;badDefinitions=$bad;invalidRows=$invalid;valid=($reg -eq 1 -and $dl -eq 1 -and $bad -eq 0 -and $invalid -eq 0)}
}
function PEImports([string]$txt){
  $names=[System.Collections.Generic.List[string]]::new()
  foreach($m in [regex]::Matches($txt,'(?im)^\s*Name:\s+([^\s]+\.dll)\s*$')){$names.Add($m.Groups[1].Value.ToLowerInvariant())}
  return ($names.ToArray()|Sort-Object -Unique)
}
function UnexpectedImports([string[]]$names){
  foreach($name in $names){if($name -match '^(ggml|llama|libomp|libgcc|libstdc|libc\+\+|libunwind|libwinpthread|msvcp\d|vcruntime\d|msvcr\d)'){$name}}
}
function HarnessFixtures {
  $src='C:\m01\src'
  $a=@{file='C:/m01/src/ggml/src/ggml-backend-reg.cpp';command='clang++ -march=x86-64 -c reg.cpp'}
  $b=@{file='ggml/src/ggml-backend-dl.cpp';directory='C:/m01/src';command='clang++ -march=x86-64 -c dl.cpp'}
  $other=@{file='C:/m01/src/common/other.cpp';command='clang++ -march=x86-64 -c other.cpp'}
  $wrong=@{file='C:/m01/src/other/ggml-backend-dl.cpp';command='clang++ -march=x86-64 -c wrong.cpp'}
  $dynamic=@{file=$b.file;directory=$b.directory;command='clang++ -march=x86-64 -D"GGML_BACKEND_DL" -c dl.cpp'}
  $native=@{file=$b.file;directory=$b.directory;command='clang++ -march=x86-64 -march=native -c dl.cpp'}
  $missingArch=@{file=$b.file;directory=$b.directory;command='clang++ -c dl.cpp'}
  $cases=@(
    @{id='valid';rows=@($a,$b,$other);reg=1;dl=1;bad=0;valid=$true},
    @{id='missing';rows=@($a,$other);reg=1;dl=0;bad=0;valid=$false},
    @{id='duplicate';rows=@($a,$b,$b);reg=1;dl=2;bad=0;valid=$false},
    @{id='wrong_path';rows=@($a,$wrong);reg=1;dl=0;bad=0;valid=$false},
    @{id='dynamic';rows=@($a,$dynamic);reg=1;dl=1;bad=1;valid=$false},
    @{id='native';rows=@($a,$native);reg=1;dl=1;bad=1;valid=$false},
    @{id='missing_arch';rows=@($a,$missingArch);reg=1;dl=1;bad=1;valid=$false},
    @{id='empty';rows=@();reg=0;dl=0;bad=0;valid=$false}
  )
  foreach($case in $cases){
    $json=ConvertTo-Json -InputObject $case.rows -Depth 5 -Compress
    $e=UnitEvidence $json $src
    Require ($e.reg -eq $case.reg -and $e.dl -eq $case.dl -and $e.badDefinitions -eq $case.bad -and $e.valid -eq $case.valid -and $e.rows -eq $case.rows.Count) ('HARNESS_FIXTURE_'+$case.id)
  }
  $peText="Machine: IMAGE_FILE_MACHINE_AMD64 (0x8664)`nImport {`n  Name: KERNEL32.dll`n}`nImport {`n  Name: libc++.dll`n}"
  $names=@(PEImports $peText)
  $badNames=@(UnexpectedImports $names)
  Require ($names.Count -eq 2 -and $names -contains 'kernel32.dll' -and $badNames.Count -eq 1 -and $badNames[0] -eq 'libc++.dll') 'HARNESS_PE_FIXTURE'
  Emit 'M01_HARNESS_FIXTURES' @{passed=9;total=9;psVersion=$PSVersionTable.PSVersion.ToString();fixtureOnly=[bool]$FixtureOnly}
}
function CaptureLink([string]$exe,[string[]]$a,[string]$label,[string]$cwd){
  $log=Join-Path $root ($label+'.stdout.txt')
  $err=Join-Path $root ($label+'.stderr.txt')
  $p=Start-Process -FilePath $exe -ArgumentList $a -WorkingDirectory $cwd -RedirectStandardOutput $log -RedirectStandardError $err -PassThru -Wait -NoNewWindow
  $rc=$p.ExitCode
  $p.Dispose()
  $size=(Get-Item -LiteralPath $log).Length+(Get-Item -LiteralPath $err).Length
  Emit 'M01_B4_NATIVE_EXIT' @{stage=$label;exit=$rc;logBytes=$size}
  Require ($size -le 16777216) 'LINK_LOG_BOUND'
  $lines=@(Get-Content -LiteralPath $log)+@(Get-Content -LiteralPath $err)
  if($rc -ne 0){
    $tail=(@($lines|Select-Object -Last 12) -join ' ').Replace($root,'<scratch>')
    Emit 'M01_B4_NATIVE_FAILURE' @{stage=$label;exit=$rc;detail=$tail.Substring(0,[Math]::Min(2000,$tail.Length))}
    throw ('NATIVE_'+$label)
  }
  return $lines
}
function LinkedMembers([string[]]$lines){
  foreach($line in $lines){
    if($line -match '(?i)(?:^|\s)Loaded\s+(.+?)\(([^()]+)\)\s+for\s+'){
      [pscustomobject]@{archive=$Matches[1].Trim('"');member=$Matches[2]}
    }
  }
}
function ArchiveClass([string]$path,[string]$buildRoot,[string]$toolRoot){
  try{
    $p=$path.Replace('/','\')
    if(![IO.Path]::IsPathRooted($p)){$p=Join-Path $buildRoot $p}
    $p=[IO.Path]::GetFullPath($p)
    foreach($entry in @(@{root=$buildRoot;kind='build'},@{root=$toolRoot;kind='toolchain'})){
      $prefix=$entry.root.TrimEnd('\')+'\'
      if($p.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase) -and (Test-Path -LiteralPath $p -PathType Leaf)){
        return [pscustomobject]@{kind=$entry.kind;path=$p;relative=$p.Substring($prefix.Length).Replace('\','/')}
      }
    }
  }catch{}
  return [pscustomobject]@{kind='unresolved';path='';relative=(Split-Path $path -Leaf)}
}
function ResolveArchive([string]$reported,[string[]]$members,[string[]]$explicit,[string]$buildRoot,[string]$toolRoot,[bool]$allowDriver){
  $name=Split-Path ($reported.Replace('/','\')) -Leaf
  $candidates=@($explicit|Where-Object {(Split-Path ($_.Replace('/','\')) -Leaf) -ieq $name})
  if($candidates.Count -eq 0 -and $allowDriver){
    $resolved=@(& $cxx '-static' '-pthread' ('-print-file-name='+$name))
    $rc=$LASTEXITCODE
    if($rc -eq 0 -and $resolved.Count -eq 1 -and [IO.Path]::IsPathRooted([string]$resolved[0])){$candidates=@([string]$resolved[0])}
    if($candidates.Count -eq 0 -and $name -ieq 'libclang_rt.builtins-x86_64.a'){
      $resolved=@(& $cxx '-print-libgcc-file-name')
      $rc=$LASTEXITCODE
      if($rc -eq 0 -and $resolved.Count -eq 1 -and [IO.Path]::IsPathRooted([string]$resolved[0]) -and (Split-Path ([string]$resolved[0]) -Leaf) -ieq $name){$candidates=@([string]$resolved[0])}
    }
  }
  $locs=@($candidates|ForEach-Object {ArchiveClass $_ $buildRoot $toolRoot}|Where-Object {$_.kind -ne 'unresolved'}|Sort-Object path -Unique)
  if($locs.Count -ne 1){return [pscustomobject]@{kind='unresolved';relative=$name;path='';reason='candidate_count';missing=@();candidateCount=$locs.Count}}
  $loc=$locs[0]
  if($loc.kind -eq 'toolchain' -and $loc.relative -match '(?i)(^|/)(aarch64|armv7|i686)-w64-mingw32(/|$)'){return [pscustomobject]@{kind='unresolved';relative=$name;path='';reason='wrong_arch';missing=@();candidateCount=1}}
  $table=@(& (Join-Path $tc 'bin\llvm-ar.exe') 't' $loc.path)
  $arExit=$LASTEXITCODE
  if($arExit -ne 0){return [pscustomobject]@{kind='unresolved';relative=$name;path='';reason='ar_exit';missing=@();candidateCount=1}}
  $tableNames=@($table|ForEach-Object {Split-Path (([string]$_).Replace('/','\')) -Leaf})
  $missing=@($members|Where-Object {$tableNames -cnotcontains $_})
  if($missing.Count -ne 0){return [pscustomobject]@{kind='unresolved';relative=$loc.relative;path='';reason='member_missing';missing=$missing;candidateCount=1}}
  return [pscustomobject]@{kind=$loc.kind;relative=$loc.relative;path=$loc.path;reason='verified_members';missing=@();candidateCount=1;tableCount=$tableNames.Count}
}
function LinkControl {
  $stage='link_control'
  $dir=Join-Path $root 'link-control'
  $null=New-Item -ItemType Directory -Path $dir
  $a=Join-Path $dir 'helper.c';$b=Join-Path $dir 'main.c'
  $obj=Join-Path $dir 'helper.obj';$main=Join-Path $dir 'main.obj'
  $archive=Join-Path $dir 'libhelper.a';$probe=Join-Path $dir 'probe.exe';$map=Join-Path $dir 'probe.map'
  [IO.File]::WriteAllText($a,'int m01_helper(void){return 42;}')
  [IO.File]::WriteAllText($b,'extern int m01_helper(void); int main(void){return m01_helper()==42?0:17;}')
  $ar=Join-Path $tc 'bin\llvm-ar.exe'
  Require (Test-Path -LiteralPath $ar -PathType Leaf) 'AR_NOT_PRESENT'
  Run $cc @('-c',$a,'-o',$obj)
  Run $cc @('-c',$b,'-o',$main)
  Run $ar @('rcs',$archive,$obj)
  $lines=@(CaptureLink $cc @('-static','-Wl,--verbose',('-Wl,-Map,'+$map.Replace('\','/')),$main,$archive,'-o',$probe) 'link_control' $dir)
  $rows=@(LinkedMembers $lines)
  $hit=@($rows|Where-Object {($_.archive.Replace('\','/') -match '(^|/)libhelper\.a$') -and $_.member -eq 'helper.obj'})
  Require ($hit.Count -ge 1 -and (Test-Path -LiteralPath $map -PathType Leaf)) 'LINK_CONTROL_ARCHIVE_MAP'
  Require ((Get-Content -LiteralPath $map -Raw) -match 'm01_helper') 'LINK_CONTROL_SYMBOL'
  $good=ResolveArchive $hit[0].archive @('helper.obj') @($archive) $dir $tc $false
  $bad=ResolveArchive 'unknown.a' @('helper.obj') @($archive) $dir $tc $false
  $badMember=ResolveArchive $hit[0].archive @('absent.obj') @($archive) $dir $tc $false
  $dupe=Join-Path $dir 'duplicate';$null=New-Item -ItemType Directory -Path $dupe
  $copy=Join-Path $dupe 'libhelper.a';Copy-Item -LiteralPath $archive -Destination $copy
  $ambiguous=ResolveArchive $hit[0].archive @('helper.obj') @($archive,$copy) $dir $tc $false
  Require ($good.kind -eq 'build' -and $good.reason -eq 'verified_members' -and $bad.kind -eq 'unresolved' -and $badMember.reason -eq 'member_missing' -and $ambiguous.candidateCount -eq 2 -and @(LinkedMembers @('not a loaded archive')).Count -eq 0) 'LINK_CONTROL_BASENAME_NEGATIVE'
  Emit 'M01_B4_R2_ATTRIBUTION_CONTROL' @{reported=$hit[0].archive;resolved=$good.relative;memberVerified=$true;missingRefused=$true;ambiguousRefused=$true;unknownRefused=$true}
  Run $probe @()
  Emit 'M01_B4_LINK_CONTROL' @{archiveMember=$true;mapSymbol=$true;nativeExit=0;unknownRefused=$true;nonRecordRefused=$true;arSha256=(Get-FileHash -LiteralPath $ar -Algorithm SHA256).Hash.ToLowerInvariant()}
}
function CleanVersion([string]$exe){
  $runtime=Join-Path $root 'runtime-only'
  $null=New-Item -ItemType Directory -Path $runtime
  $child=Join-Path $runtime 'llama-server.exe'
  Copy-Item -LiteralPath $exe -Destination $child
  $sha=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()
  Require ((Get-FileHash -LiteralPath $child -Algorithm SHA256).Hash.ToLowerInvariant() -eq $sha) 'RUNTIME_COPY_IDENTITY'
  Require (@(Get-ChildItem -LiteralPath $runtime -Force).Count -eq 1) 'RUNTIME_DIR_CONTENTS'
  $si=[Diagnostics.ProcessStartInfo]::new()
  $si.FileName=$child;$si.Arguments='--version';$si.WorkingDirectory=$runtime
  $si.UseShellExecute=$false;$si.CreateNoWindow=$true
  $si.RedirectStandardOutput=$true;$si.RedirectStandardError=$true
  $si.EnvironmentVariables.Clear()
  foreach($item in @(@{k='SystemRoot';v='C:\Windows'},@{k='WINDIR';v='C:\Windows'},@{k='PATH';v='C:\Windows\System32;C:\Windows'},@{k='TEMP';v=$runtime},@{k='TMP';v=$runtime})){$si.EnvironmentVariables[$item.k]=$item.v}
  $proc=[Diagnostics.Process]::new();$proc.StartInfo=$si
  $started=$false
  try{
    $started=$proc.Start()
    Require $started 'CLEAN_VERSION_START'
    $stdout=$proc.StandardOutput.ReadToEndAsync();$stderr=$proc.StandardError.ReadToEndAsync()
    if(!$proc.WaitForExit(30000)){ $proc.Kill();$proc.WaitForExit();throw 'CLEAN_VERSION_TIMEOUT' }
    $proc.WaitForExit()
    $body=$stdout.GetAwaiter().GetResult()+' '+$stderr.GetAwaiter().GetResult()
    $ok=($body -match '12864' -and $body -match '2924a0e26b10f75e3f970443d5fca204cea4cae1')
    Emit 'M01_B4_CLEAN_VERSION' @{sha256=$sha;exit=$proc.ExitCode;versionMatched=$ok;toolchainPath=$false;environmentKeys=$si.EnvironmentVariables.Count;moduleInventory=$false}
    Require ($proc.ExitCode -eq 0 -and $ok) 'CLEAN_VERSION_ORACLE'
  }finally{
    if($started -and !$proc.HasExited){$proc.Kill();$proc.WaitForExit()}
    $proc.Dispose()
  }
}

function OwnedListeners {
  $lines=@(& 'C:\Windows\System32\netstat.exe' '-ano' '-p' 'tcp')
  Require ($LASTEXITCODE -eq 0) 'NETSTAT_EXIT'
  return @($lines|Where-Object {$_ -match '^\s*TCP\s+\S+:17831\s+\S+\s+LISTENING\s+\d+\s*$'})
}
function ObserveQualified([string]$child,[string]$mode){
  $cwd=Split-Path $child
  Require (Test-Path -LiteralPath $child -PathType Leaf) 'OBSERVED_CHILD_MISSING'
  Require (@(Get-ChildItem -LiteralPath $cwd -Force|Where-Object {$_.Extension -ieq '.dll'}).Count -eq 0) 'RUNTIME_LOCAL_DLL'
  $before=@(OwnedListeners)
  Require ($before.Count -eq 0) 'OWNED_PORT_ALREADY_LISTENING'
  Write-Host ('M01_RUNTIME_OBS_BEGIN '+$mode)
  $lines=@(& $observerExe $child $cwd $mode)
  $obsExit=$LASTEXITCODE
  $out=Join-Path $root ('child-'+$mode+'.out');$err=Join-Path $root ('child-'+$mode+'.err')
  Require ((Test-Path -LiteralPath $out -PathType Leaf) -and (Test-Path -LiteralPath $err -PathType Leaf)) 'CHILD_OUTPUT_MISSING'
  Require (((Get-Item -LiteralPath $out).Length+(Get-Item -LiteralPath $err).Length) -le 1000000) 'OBS_OUTPUT_BOUND'
  $body=(Get-Content -LiteralPath $out -Raw)+' '+(Get-Content -LiteralPath $err -Raw)
  foreach($line in $lines){if($line -match '^M01_'){Write-Host $line}}
  $proofRows=@($lines|Where-Object {$_ -match '^M01_NATIVE_PROOF '})
  $names=@()
  foreach($line in $proofRows){
    $p=$line.Substring('M01_NATIVE_PROOF '.Length).Split('|')
    Require ($p.Count -eq 10) 'NATIVE_PROOF_FORMAT'
    if($p[7] -match '(?i)\\Windows\\System32\\([a-z0-9_.-]+\.dll)$'){$names+=$Matches[1]}
  }
  foreach($n in @($names|Sort-Object -Unique)){
    $file=Join-Path 'C:\Windows\System32' $n
    Require (Test-Path -LiteralPath $file -PathType Leaf) 'CONTAINER_CANDIDATE_MISSING'
    $signature='UNOBSERVED'
    try{$signature=[string](Get-AuthenticodeSignature -LiteralPath $file -ErrorAction Stop).Status}catch{}
    Emit 'M01_LAYER_CANDIDATE' @{name=$n;sha256=(Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant();bytes=(Get-Item -LiteralPath $file).Length;signature=$signature}
  }
  $pids=@($lines|Where-Object {$_ -match '^M01_RUNTIME_CHILD_PID [0-9]+$'})
  Require ($pids.Count -eq 1) 'CHILD_PID_MISSING'
  $childPid=[int]$pids[0].Substring('M01_RUNTIME_CHILD_PID '.Length)
  $alive=$null -ne (Get-Process -Id $childPid -ErrorAction SilentlyContinue)
  $after=@(OwnedListeners)
  $matched=switch($mode){
    'control' {($body -match 'M01_DIAG_CHILD expected_version_loaded=1' -and $body -match 'M01_DIAG_CHILD expected_version_released=1')}
    'version' {($body -match '12864' -and $body -match '2924a0e26b10f75e3f970443d5fca204cea4cae1')}
    'missing' {($body -match 'exiting due to model loading error' -and $body -match 'cleaning up before exit' -and $body -match 'absent\.gguf')}
  }
  Emit 'M01_RUNTIME_OPERATION' @{mode=$mode;observerExit=$obsExit;sha256=(Get-FileHash -LiteralPath $child -Algorithm SHA256).Hash.ToLowerInvariant();expectedOutput=[bool]$matched;pidSettled=(!$alive);listenerBefore=$before.Count;listenerAfter=$after.Count;normalTrustUnchanged=$true;explicitEnvironmentKeys=5;absoluteChild=$true;systemOnlyPath=$true;inheritedHandles=3;noModel=$true}
  if(!$matched){Emit 'M01_RUNTIME_OUTPUT_MISMATCH' @{mode=$mode;tail=$body.Substring([Math]::Max(0,$body.Length-1500)).Replace($root,'<scratch>')}}
  $expectedExit=if($mode -eq 'missing'){'1'}else{'0'}
  Require (@($lines|Where-Object {$_ -eq ('M01_RUNTIME_NATIVE_STATE 1|0|'+$expectedExit+'|'+$expectedExit)}).Count -eq 1) ('NATIVE_STATE_'+$mode)
  Require ($obsExit -in @(0,22) -and $matched -and !$alive -and $after.Count -eq 0) ('OPERATION_'+$mode)
  Write-Host ('M01_RUNTIME_OBS_END '+$mode)
}
HarnessFixtures
if($FixtureOnly){exit 0}
$stage='offline_pre'
Offline 'before'
$root='C:\m01'
$tc=Join-Path $root 'llvm\llvm-mingw-20261202-ucrt-x86_64'
$cmake=Join-Path $root 'cmake\cmake-4.2.0-windows-x86_64\bin\cmake.exe'
$ninja=Join-Path $root 'ninja\ninja.exe'
$cc=Join-Path $tc 'bin\x86_64-w64-mingw32-clang.exe'
$cxx=Join-Path $tc 'bin\x86_64-w64-mingw32-clang++.exe'
$readobj=Join-Path $tc 'bin\llvm-readobj.exe'
foreach($p in @($cmake,$ninja,$cc,$cxx,$readobj)){Require (Test-Path -LiteralPath $p -PathType Leaf) 'TOOL_ENTRY_MISSING';Emit 'M01_TOOL_ID' @{name=(Split-Path $p -Leaf);sha256=(Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant()}}
$env:PATH=(Join-Path $tc 'bin')+';'+(Split-Path $cmake)+';'+(Split-Path $ninja)+';C:\Windows\System32;C:\Windows;C:\Windows\System32\WindowsPowerShell\v1.0'
$env:TEMP=Join-Path $root 'tmp';$env:TMP=$env:TEMP
$null=New-Item -ItemType Directory -Path $env:TEMP -Force
$stage='tool_versions'
Run $cc @('--version');Run $cmake @('--version');Run $ninja @('--version')
$stage='minimal_native_compile'
$smoke=Join-Path $root 'smoke.cpp'
[IO.File]::WriteAllText($smoke,'#include <iostream>' + [Environment]::NewLine + 'int main(){std::cout<<"M01_NATIVE_SMOKE_OK";return 0;}',[Text.UTF8Encoding]::new($false))
$smokeExe=Join-Path $root 'smoke.exe'
Run $cxx @('-std=c++17','-march=x86-64','-static',$smoke,'-o',$smokeExe)
$stage='minimal_native_run'
$out=& $smokeExe
$rc=$LASTEXITCODE
Require ($rc -eq 0 -and ($out -join '') -eq 'M01_NATIVE_SMOKE_OK') 'SMOKE_ORACLE'
Emit 'M01_NATIVE_SMOKE' @{exit=$rc;expectedMatched=$true;sha256=(Get-FileHash $smokeExe -Algorithm SHA256).Hash.ToLowerInvariant()}
LinkControl
$stage='driver_archive_preflight'
$known=@(
  @{name='libmingw32.a';member='lib64_libmingw32_a-_newmode.o'},
  @{name='libmingwex.a';member='lib64_libmingwex_a-btowc.o'},
  @{name='libmsvcrt.a';member='lib64_libucrt_extra_a-__initenv.o'},
  @{name='libclang_rt.builtins-x86_64.a';member='divti3.c.obj'},
  @{name='libunwind.a';member='libunwind.cpp.obj'},
  @{name='libc++.a';member='algorithm.cpp.obj'}
)
foreach($k in $known){
  $a=ResolveArchive $k.name @($k.member) @() (Join-Path $root 'link-control') $tc $true
  Emit 'M01_B4_R2_DRIVER_PREFLIGHT' @{name=$k.name;kind=$a.kind;reason=$a.reason;relative=$a.relative;member=$k.member;missing=$a.missing}
  Require ($a.kind -eq 'toolchain' -and $a.reason -eq 'verified_members') ('DRIVER_ARCHIVE_'+$k.name)
}
$stage='module_observer_control'
$observer=Join-Path $root 'module-observer.cpp';$observerExe=Join-Path $root 'module-observer.exe'
$controlDir=Join-Path $root 'module-control';$null=New-Item -ItemType Directory -Path $controlDir
$child=Join-Path $root 'module-child.cpp';$childExe=Join-Path $controlDir 'module-child.exe'
$ol=@(
    '#include <windows.h>',
    '#include <psapi.h>',
    '#include <string>',
    '#include <vector>',
    '#include <cstdio>',
    '#include <cwchar>',
    '#include <cstdint>',
    '#include <fstream>',
    '#include <cwctype>',
    'struct Obs { std::wstring path; DWORD error=0, infoError=0, volume=0, hi=0, lo=0; bool info=false; };',
    'static bool starts(const std::wstring &s,const std::wstring &p) {',
    ' return s.size()>=p.size() && _wcsnicmp(s.c_str(),p.c_str(),p.size())==0;',
    '}',
    'static std::wstring leaf(const std::wstring &p) {',
    ' size_t k=p.find_last_of(L"\\/"); return k==std::wstring::npos?p:p.substr(k+1);',
    '}',
    'static std::wstring dos(std::wstring p) {',
    ' if(starts(p,L"\\\\?\\")) p.erase(0,4);',
    ' if(p.size()>2&&p[1]==L'':'') return p;',
    ' wchar_t target[32768];',
    ' if(QueryDosDeviceW(L"C:",target,32768)){',
    '   std::wstring t(target);',
    '   if(starts(p,t)&&p.size()>t.size()&&p[t.size()]==L''\\'') return L"C:"+p.substr(t.size());',
    ' }',
    ' return L"";',
    '}',
    'static std::wstring systemPath(const std::wstring &p) {',
    ' std::wstring d=dos(p), prefix=L"C:\\Windows\\System32\\";',
    ' if(starts(d,prefix) && d.substr(prefix.size()).find_first_of(L"\\/")==std::wstring::npos) return d;',
    ' return L"";',
    '}',
    'static Obs byHandle(HANDLE h) {',
    ' Obs o;',
    ' if(!h||h==INVALID_HANDLE_VALUE){o.error=ERROR_INVALID_HANDLE;o.infoError=ERROR_INVALID_HANDLE;return o;}',
    ' wchar_t p[32768]; SetLastError(0);',
    ' DWORD n=GetFinalPathNameByHandleW(h,p,32768,FILE_NAME_NORMALIZED|VOLUME_NAME_DOS);',
    ' if(!n||n>=32768){o.error=n>=32768?ERROR_INSUFFICIENT_BUFFER:GetLastError();}',
    ' else o.path.assign(p,n);',
    ' BY_HANDLE_FILE_INFORMATION fi{};',
    ' SetLastError(0);',
    ' if(GetFileInformationByHandle(h,&fi)){o.info=true;o.volume=fi.dwVolumeSerialNumber;o.hi=fi.nFileIndexHigh;o.lo=fi.nFileIndexLow;}else{o.infoError=GetLastError();}',
    ' return o;',
    '}',
    'struct NativeProof { std::wstring candidate, mapped, nt; DWORD openError=0,mapError=0,viewError=0,queryError=0,ntError=0; bool matched=false; };',
    'static bool equalPath(const std::wstring &a,const std::wstring &b){return !a.empty()&&!b.empty()&&_wcsicmp(a.c_str(),b.c_str())==0;}',
    'static NativeProof verifyNative(const std::wstring &observed,const std::wstring &candidate){',
    ' NativeProof x;x.candidate=candidate;',
    ' if(observed.empty()||candidate.empty())return x;',
    ' HANDLE h=CreateFileW(candidate.c_str(),GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);',
    ' if(h==INVALID_HANDLE_VALUE){x.openError=GetLastError();return x;}',
    ' wchar_t p[32768];DWORD n=GetFinalPathNameByHandleW(h,p,32768,FILE_NAME_NORMALIZED|VOLUME_NAME_NT);',
    ' if(n&&n<32768)x.nt.assign(p,n);else x.ntError=n>=32768?ERROR_INSUFFICIENT_BUFFER:GetLastError();',
    ' HANDLE m=CreateFileMappingW(h,nullptr,PAGE_READONLY|SEC_IMAGE_NO_EXECUTE,0,0,nullptr);',
    ' if(!m)x.mapError=GetLastError();',
    ' else{',
    '  void *v=MapViewOfFile(m,FILE_MAP_READ,0,0,0);',
    '  if(!v)x.viewError=GetLastError();',
    '  else{n=GetMappedFileNameW(GetCurrentProcess(),v,p,32768);if(n&&n<32768)x.mapped.assign(p,n);else x.queryError=n>=32768?ERROR_INSUFFICIENT_BUFFER:GetLastError();UnmapViewOfFile(v);}',
    '  CloseHandle(m);',
    ' }',
    ' CloseHandle(h);',
    ' x.matched=equalPath(observed,x.mapped)||equalPath(observed,x.nt);',
    ' return x;',
    '}',
    'static std::wstring candidateFor(const std::wstring &mapped,const std::wstring &exe,bool dll){',
    ' if(!dll)return exe;',
    ' std::wstring n=leaf(mapped);',
    ' if(n.size()<5||_wcsicmp(n.c_str()+n.size()-4,L".dll")!=0||n.find_first_not_of(L"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")!=std::wstring::npos)return L"";',
    ' return L"C:\\Windows\\System32\\"+n;',
    '}',
    'struct Row { bool dll; uintptr_t base; int handleState; Obs handle; DWORD infoError, mappedError, moduleError, reopenError; std::wstring mapped, module, chosen; Obs reopened; NativeProof proof; bool conflict; };',
    'int wmain(int argc,wchar_t **argv) {',
    'if(argc!=4) return 20;',
    ' std::wstring exe=argv[1],cwd=argv[2],mode=argv[3],cmd=L"\""+exe+L"\"";',
    ' std::ifstream layerFile("C:\\m01\\layer-ids.txt");std::string layer;std::vector<std::wstring> layers;',
    ' while(std::getline(layerFile,layer)){if(!layer.empty()&&layer.back()==''\r'')layer.pop_back();if(layer.size()!=64||layer.find_first_not_of("0123456789abcdef")!=std::string::npos)return 20;layers.emplace_back(layer.begin(),layer.end());}',
    ' if(layers.empty()||layers.size()>64)return 20;',
    ' if(mode==L"version")cmd+=L" --version";',
    ' else if(mode==L"missing")cmd+=L" --model C:\\m01\\runtime-only\\absent.gguf --host 127.0.0.1 --port 17831";',
    ' else if(mode!=L"control")return 20;',
    ' DWORD expectedExit=mode==L"missing"?1:0;',
    ' auto layerAllowed=[&](const std::wstring &path){',
    '   std::wstring p=path;for(auto &ch:p)ch=(wchar_t)towlower(ch);',
    '   std::wstring token=L"\\windowsfilter\\",suffix=L"\\files\\windows\\system32\\";',
    '   auto pos=p.find(token);if(pos==std::wstring::npos||!starts(p,L"\\device\\harddiskvolume"))return false;',
    '   pos+=token.size();if(p.size()<pos+64+suffix.size()+5)return false;',
    '   std::wstring id=p.substr(pos,64);bool known=false;for(const auto &x:layers)if(x==id)known=true;',
    '   if(!known||p.compare(pos+64,suffix.size(),suffix)!=0)return false;',
    '   std::wstring n=p.substr(pos+64+suffix.size());',
    '   return n.size()>=5&&n.substr(n.size()-4)==L".dll"&&n.find_first_not_of(L"abcdefghijklmnopqrstuvwxyz0123456789-_.")==std::wstring::npos;',
    ' };',
    ' std::vector<wchar_t> env;',
    ' auto add=[&](const std::wstring &s){env.insert(env.end(),s.begin(),s.end());env.push_back(0);};',
    ' add(L"PATH=C:\\Windows\\System32;C:\\Windows");add(L"SystemRoot=C:\\Windows");',
    ' add(L"TEMP="+cwd);add(L"TMP="+cwd);add(L"WINDIR=C:\\Windows");env.push_back(0);',
    'SECURITY_ATTRIBUTES sa{sizeof(sa),nullptr,TRUE};',
    ' std::wstring outPath=L"C:\\m01\\child-"+mode+L".out",errPath=L"C:\\m01\\child-"+mode+L".err";',
    ' HANDLE io[3]={CreateFileW(L"NUL",GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,&sa,OPEN_EXISTING,0,nullptr),CreateFileW(outPath.c_str(),GENERIC_WRITE,FILE_SHARE_READ,&sa,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr),CreateFileW(errPath.c_str(),GENERIC_WRITE,FILE_SHARE_READ,&sa,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr)};',
    ' for(auto h:io)if(h==INVALID_HANDLE_VALUE){for(auto x:io)if(x!=INVALID_HANDLE_VALUE)CloseHandle(x);return 21;}',
    ' SIZE_T attrBytes=0;InitializeProcThreadAttributeList(nullptr,1,0,&attrBytes);',
    ' std::vector<unsigned char> attr(attrBytes);auto attrs=(LPPROC_THREAD_ATTRIBUTE_LIST)attr.data();',
    ' if(!attrBytes||!InitializeProcThreadAttributeList(attrs,1,0,&attrBytes)){for(auto h:io)CloseHandle(h);return 21;}',
    ' if(!UpdateProcThreadAttribute(attrs,0,PROC_THREAD_ATTRIBUTE_HANDLE_LIST,io,sizeof(io),nullptr,nullptr)){DeleteProcThreadAttributeList(attrs);for(auto h:io)CloseHandle(h);return 21;}',
    ' STARTUPINFOEXW si{};si.StartupInfo.cb=sizeof(si);si.StartupInfo.dwFlags=STARTF_USESTDHANDLES;',
    ' si.StartupInfo.hStdInput=io[0];si.StartupInfo.hStdOutput=io[1];si.StartupInfo.hStdError=io[2];si.lpAttributeList=attrs;PROCESS_INFORMATION pi{};',
    ' BOOL made=CreateProcessW(exe.c_str(),cmd.data(),nullptr,nullptr,TRUE,DEBUG_ONLY_THIS_PROCESS|CREATE_UNICODE_ENVIRONMENT|EXTENDED_STARTUPINFO_PRESENT,env.data(),cwd.c_str(),&si.StartupInfo,&pi);',
    ' DWORD createError=made?0:GetLastError();DeleteProcThreadAttributeList(attrs);for(auto h:io)CloseHandle(h);',
    ' if(!made){std::printf("M01_DIAG_CREATE_ERROR %lu\n",(unsigned long)createError);return 21;}',
    'bool bad=false,done=false,initial=false,guardRefusal=false;DWORD exitcode=999,creates=0,dlls=0,unloads=0;',
    ' std::wprintf(L"\nM01_RUNTIME_CHILD_PID %lu\n",(unsigned long)pi.dwProcessId);',
    ' std::vector<Row> rows;std::vector<uintptr_t> unloaded;',
    ' auto collect=[&](HANDLE h,void *base,bool dll){',
    '  Row r{};r.dll=dll;r.base=(uintptr_t)base;r.handleState=h==nullptr?0:(h==INVALID_HANDLE_VALUE?-1:1);',
    '  r.handle=byHandle(h);r.infoError=r.handle.infoError;',
    '  wchar_t p[32768];SetLastError(0);',
    '  DWORD n=GetMappedFileNameW(pi.hProcess,base,p,32768);',
    '  if(n&&n<32768)r.mapped.assign(p,n);else r.mappedError=n>=32768?ERROR_INSUFFICIENT_BUFFER:GetLastError();',
    '  SetLastError(0);',
    '  n=GetModuleFileNameExW(pi.hProcess,(HMODULE)base,p,32768);',
    '  if(n&&n<32768)r.module.assign(p,n);else r.moduleError=n>=32768?ERROR_INSUFFICIENT_BUFFER:GetLastError();',
    '  std::wstring a=dos(r.handle.path),b=dos(r.mapped),c=dos(r.module);',
    '  auto disagree=[](const std::wstring &x,const std::wstring &y){return !x.empty()&&!y.empty()&&_wcsicmp(x.c_str(),y.c_str())!=0;};',
    '  r.conflict=disagree(a,b)||disagree(a,c)||disagree(b,c);',
    'r.proof=verifyNative(r.mapped,candidateFor(r.mapped,exe,dll));',
    '  r.chosen=!a.empty()?a:(!b.empty()?b:c);',
    '  if(r.chosen.empty()&&r.proof.matched)r.chosen=r.proof.candidate;',
    '  if(r.proof.matched&&disagree(r.chosen,r.proof.candidate))r.conflict=true;',
    '  if(!r.chosen.empty()){',
    '   HANDLE file=CreateFileW(r.chosen.c_str(),FILE_READ_ATTRIBUTES,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);',
    '   if(file==INVALID_HANDLE_VALUE)r.reopenError=GetLastError();',
    '   else{r.reopened=byHandle(file);CloseHandle(file);}',
    '  }',
    '  if(h&&h!=INVALID_HANDLE_VALUE)CloseHandle(h);',
    'if(dll && !(layerAllowed(r.mapped)||(r.proof.matched&&!systemPath(r.proof.candidate).empty())))guardRefusal=true;',
    '  if(!dll && !r.proof.matched)guardRefusal=true;',
    '  rows.push_back(r);',
    ' };',
    ' ULONGLONG end=GetTickCount64()+30000;',
    ' while(!done&&GetTickCount64()<end){',
    '  DEBUG_EVENT e{};if(!WaitForDebugEvent(&e,250)){if(GetLastError()!=ERROR_SEM_TIMEOUT){bad=true;break;}continue;}',
    '  DWORD disp=DBG_CONTINUE;if(e.dwProcessId!=pi.dwProcessId)bad=true;',
    '  switch(e.dwDebugEventCode){',
    '   case CREATE_PROCESS_DEBUG_EVENT:++creates;collect(e.u.CreateProcessInfo.hFile,e.u.CreateProcessInfo.lpBaseOfImage,false);break;',
    '   case LOAD_DLL_DEBUG_EVENT:++dlls;collect(e.u.LoadDll.hFile,e.u.LoadDll.lpBaseOfDll,true);break;',
    '   case UNLOAD_DLL_DEBUG_EVENT:++unloads;unloaded.push_back((uintptr_t)e.u.UnloadDll.lpBaseOfDll);break;',
    '   case EXCEPTION_DEBUG_EVENT:',
    '    if(e.u.Exception.ExceptionRecord.ExceptionCode==EXCEPTION_BREAKPOINT&&!initial)initial=true;',
    '    else disp=DBG_EXCEPTION_NOT_HANDLED;',
    '    break;',
    '   case EXIT_PROCESS_DEBUG_EVENT:done=true;exitcode=e.u.ExitProcess.dwExitCode;break;',
    '  }',
    'if(guardRefusal){TerminateProcess(pi.hProcess,26);bad=true;}',
    '  if(!ContinueDebugEvent(e.dwProcessId,e.dwThreadId,disp)){bad=true;break;}',
    ' }',
    ' if(!done){TerminateProcess(pi.hProcess,25);WaitForSingleObject(pi.hProcess,3000);bad=true;}',
    ' DWORD wait=WaitForSingleObject(pi.hProcess,3000);',
    ' CloseHandle(pi.hThread);CloseHandle(pi.hProcess);',
    'unsigned resolved=0,missing=0,conflicts=0,system=0,identities=0,nativeMatches=0;bool nt=false,k32=false,ver=false,versionUnload=false,negative=false,exeIdentity=false;',
    ' for(auto base:unloaded)std::wprintf(L"\nM01_NATIVE_UNLOAD %llx\n",(unsigned long long)base);',
    ' for(const auto &r:rows){',
    '  bool trusted=!systemPath(r.chosen).empty();',
    '  bool id=r.reopened.info&&!r.reopened.path.empty()&&!r.chosen.empty()&&_wcsicmp(dos(r.reopened.path).c_str(),r.chosen.c_str())==0;',
    '  bool fileMatch=!r.handle.info||!id||(r.handle.volume==r.reopened.volume&&r.handle.hi==r.reopened.hi&&r.handle.lo==r.reopened.lo);',
    'if(!r.dll)exeIdentity=id&&fileMatch&&equalPath(r.chosen,exe);',
    '  if(r.dll){',
    '   if(r.chosen.empty())++missing;else ++resolved;',
    '   if(r.conflict||!fileMatch)++conflicts;',
    'if(trusted)++system;if(id&&fileMatch)++identities;if(r.proof.matched)++nativeMatches;',
    '   std::wstring name=leaf(r.chosen);',
    'if(trusted&&_wcsicmp(name.c_str(),L"ntdll.dll")==0){nt=true;auto wrong=verifyNative(r.mapped,L"C:\\Windows\\System32\\kernel32.dll");negative=!wrong.matched&&(!wrong.mapped.empty()||!wrong.nt.empty());}',
    '   if(trusted&&_wcsicmp(name.c_str(),L"kernel32.dll")==0)k32=true;',
    '   if(trusted&&_wcsicmp(name.c_str(),L"version.dll")==0){ver=true;for(auto x:unloaded)if(x==r.base)versionUnload=true;}',
    '  }',
    '  std::wprintf(L"\nM01_DIAG_EVENT %ls|%llx|%d|%lu|%d|%lu|%lu|%lu|%lu|%d|%d|%d|%ls|%ls|%ls|%lu|%lu|%lu\n",',
    '   r.dll?L"dll":L"exe",(unsigned long long)r.base,r.handleState,(unsigned long)r.handle.error,(int)r.handle.info,(unsigned long)r.infoError,',
    '   (unsigned long)r.mappedError,(unsigned long)r.moduleError,(unsigned long)r.reopenError,(int)trusted,(int)id,(int)(r.conflict||!fileMatch),',
    '   leaf(r.handle.path).c_str(),leaf(r.mapped).c_str(),leaf(r.module).c_str(),(unsigned long)r.reopened.volume,(unsigned long)r.reopened.hi,(unsigned long)r.reopened.lo);',
    '  std::wprintf(L"\nM01_DIAG_PATH_STATUS %llx|%d|%d|%d|%lu|%lu\n",(unsigned long long)r.base,(int)!dos(r.handle.path).empty(),(int)!dos(r.mapped).empty(),(int)!dos(r.module).empty(),(unsigned long)r.reopened.error,(unsigned long)r.reopened.infoError);',
    'std::wprintf(L"\nM01_NATIVE_PROOF %llx|%d|%lu|%lu|%lu|%lu|%lu|%.1024ls|%.1024ls|%.1024ls\n",(unsigned long long)r.base,(int)r.proof.matched,(unsigned long)r.proof.openError,(unsigned long)r.proof.mapError,(unsigned long)r.proof.viewError,(unsigned long)r.proof.queryError,(unsigned long)r.proof.ntError,r.mapped.c_str(),r.proof.mapped.c_str(),r.proof.nt.c_str());',
    ' }',
    'bool baseOK=!bad&&done&&wait==WAIT_OBJECT_0&&creates==1&&dlls>0&&initial&&exitcode==expectedExit&&!guardRefusal;',
    ' std::wprintf(L"\nM01_RUNTIME_NATIVE_STATE %d|%d|%lu|%lu\n",(int)baseOK,(int)guardRefusal,(unsigned long)expectedExit,(unsigned long)exitcode);',
    ' bool ok=baseOK&&missing==0&&conflicts==0&&system==dlls&&identities==dlls&&nt&&k32&&negative&&exeIdentity&&(mode!=L"control"||(ver&&versionUnload));',
    ' std::wprintf(L"\nM01_NATIVE_PROOF_SUMMARY %u|%d|%d\n",nativeMatches,(int)negative,(int)exeIdentity);',
    ' std::wprintf(L"\nM01_DIAG_SUMMARY %lu|%lu|%u|%u|%u|%u|%u|%lu|%lu|%d|%d|%d|%d|%d|%d|%lu\n",',
    '  (unsigned long)creates,(unsigned long)dlls,resolved,missing,conflicts,system,identities,(unsigned long)unloads,(unsigned long)exitcode,(int)done,(int)initial,(int)nt,(int)k32,(int)ver,(int)versionUnload,(unsigned long)wait);',
    ' return ok?0:22;',
    '}'
)
$cl=@(
    '#include <windows.h>',
    '#include <cstdio>',
    'int main(){',
    ' HMODULE v=LoadLibraryExW(L"version.dll",nullptr,LOAD_LIBRARY_SEARCH_SYSTEM32);',
    ' if(!v){std::printf("M01_DIAG_CHILD load_error=%lu\n",(unsigned long)GetLastError());return 11;}',
    ' if(!GetProcAddress(v,"GetFileVersionInfoW")){FreeLibrary(v);return 12;}',
    ' std::printf("M01_DIAG_CHILD expected_version_loaded=1\n");',
    ' if(!FreeLibrary(v))return 13;',
    ' std::printf("M01_DIAG_CHILD expected_version_released=1\n");return 0;',
    '}'
)
[IO.File]::WriteAllText($observer,($ol -join [Environment]::NewLine),[Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText($child,($cl -join [Environment]::NewLine),[Text.UTF8Encoding]::new($false))
Run $cxx @('-std=c++17','-municode','-static','-D_WIN32_WINNT=0x0A00','-DWINVER=0x0A00',$observer,'-lpsapi','-o',$observerExe)
Run $cxx @('-std=c++17','-static','-D_WIN32_WINNT=0x0A00','-DWINVER=0x0A00',$child,'-o',$childExe)
Emit 'M01_DIAG_CONTROL_IDENTITIES' @{observerSha=(Get-FileHash -LiteralPath $observerExe -Algorithm SHA256).Hash.ToLowerInvariant();childSha=(Get-FileHash -LiteralPath $childExe -Algorithm SHA256).Hash.ToLowerInvariant()}

ObserveQualified $childExe 'control'
$stage='windows_api_preflight'
$targetFlags=@('-D_WIN32_WINNT=0x0A00','-DWINVER=0x0A00')
$headerProbe=Join-Path $root 'windows-header-probe.cpp'
[IO.File]::WriteAllText($headerProbe,'#include <windows.h>' + [Environment]::NewLine,[Text.UTF8Encoding]::new($false))
foreach($mode in @('default','explicit')){
  $macroArgs=@('-march=x86-64','-dM','-E','-x','c++')
  if($mode -eq 'explicit'){$macroArgs+=$targetFlags}
  $macroArgs+=$headerProbe
  $macroOut=@(& $cxx @macroArgs)
  $rc=$LASTEXITCODE
  Require ($rc -eq 0) 'WINDOWS_MACRO_PREPROCESS'
  $values=@{}
  foreach($line in $macroOut){
    if($line -match '^#define (_WIN32_WINNT|WINVER|NTDDI_VERSION) (.+)$'){$values[$Matches[1]]=$Matches[2]}
  }
  Emit 'M01_WINDOWS_API_MACROS' @{mode=$mode;win32=$values['_WIN32_WINNT'];winver=$values['WINVER'];ntddi=$values['NTDDI_VERSION'];exit=$rc}
  Require ($values.ContainsKey('_WIN32_WINNT') -and $values.ContainsKey('WINVER')) 'WINDOWS_MACROS_MISSING'
  if($mode -eq 'explicit'){
    Require ($values['_WIN32_WINNT'] -ieq '0x0A00' -and $values['WINVER'] -ieq '0x0A00') 'WINDOWS_TARGET_MACROS'
  }
}
$apiSource=Join-Path $root 'windows-api-probe.cpp'
$apiExe=Join-Path $root 'windows-api-probe.exe'
$apiData=Join-Path $root 'windows-api-probe.txt'
[IO.File]::WriteAllText($apiData,'ODIN',[Text.UTF8Encoding]::new($false))
$apiCode=@(
  '#include <windows.h>',
  '#include <cstdio>',
  '#if _WIN32_WINNT != 0x0A00 || WINVER != 0x0A00',
  '#error unexpected Windows target',
  '#endif',
  'int main() {',
  '  CREATEFILE2_EXTENDED_PARAMETERS p{};',
  '  p.dwSize = sizeof(p);',
  '  HANDLE h = ::CreateFile2(L"C:\\m01\\windows-api-probe.txt", GENERIC_READ, FILE_SHARE_READ, OPEN_EXISTING, &p);',
  '  if (h == INVALID_HANDLE_VALUE) { std::fprintf(stderr, "CreateFile2 error %lu\n", (unsigned long)GetLastError()); return 10; }',
  '  char data[4]{}; DWORD count = 0;',
  '  BOOL read = ReadFile(h, data, sizeof(data), &count, nullptr);',
  '  BOOL closed = CloseHandle(h);',
  '  if (!read || !closed || count != 4 || data[0] != 79 || data[1] != 68 || data[2] != 73 || data[3] != 78) return 11;',
  '  std::puts("M01_CREATEFILE2_OK"); return 0;',
  '}'
) -join [Environment]::NewLine
[IO.File]::WriteAllText($apiSource,$apiCode,[Text.UTF8Encoding]::new($false))
$stage='windows_api_compile'
Run $cxx (@('-std=c++17','-march=x86-64','-static')+$targetFlags+@($apiSource,'-o',$apiExe))
$stage='windows_api_run'
$apiOut=@(& $apiExe)
$rc=$LASTEXITCODE
Emit 'M01_WINDOWS_API_WITNESS' @{exit=$rc;expectedMatched=(($apiOut -join '') -eq 'M01_CREATEFILE2_OK');sha256=(Get-FileHash -LiteralPath $apiExe -Algorithm SHA256).Hash.ToLowerInvariant()}
Require ($rc -eq 0 -and ($apiOut -join '') -eq 'M01_CREATEFILE2_OK') 'CREATEFILE2_ORACLE'
$src=Join-Path $root 'src';$build=Join-Path $root 'build'
$opts=@(
  'BUILD_SHARED_LIBS=OFF',
  'GGML_STATIC=ON',
  'GGML_CPU=ON',
  'GGML_NATIVE=OFF',
  'GGML_BACKEND_DL=OFF',
  'GGML_CPU_ALL_VARIANTS=OFF',
  'GGML_OPENMP=OFF',
  'GGML_OPENMP_FETCH=OFF',
  'GGML_RPC=OFF',
  'GGML_BLAS=OFF',
  'GGML_CUDA=OFF',
  'GGML_HIP=OFF',
  'GGML_VULKAN=OFF',
  'GGML_SYCL=OFF',
  'GGML_OPENCL=OFF',
  'GGML_METAL=OFF',
  'GGML_WEBGPU=OFF',
  'GGML_CCACHE=OFF',
  'GGML_AVX=OFF',
  'GGML_AVX2=OFF',
  'GGML_AVX_VNNI=OFF',
  'GGML_AVX512=OFF',
  'GGML_SSE42=OFF',
  'GGML_BMI2=OFF',
  'GGML_FMA=OFF',
  'GGML_F16C=OFF',
  'GGML_LLAMAFILE=OFF',
  'LLAMA_BUILD_COMMON=ON',
  'LLAMA_BUILD_TOOLS=ON',
  'LLAMA_BUILD_SERVER=ON',
  'LLAMA_BUILD_TESTS=OFF',
  'LLAMA_BUILD_EXAMPLES=OFF',
  'LLAMA_BUILD_APP=OFF',
  'LLAMA_BUILD_UI=OFF',
  'LLAMA_USE_PREBUILT_UI=OFF',
  'LLAMA_CONNECT=OFF',
  'LLAMA_SUBPROCESS=OFF',
  'LLAMA_OPENSSL=OFF',
  'LLAMA_LLGUIDANCE=OFF'
)
$stage='configure'
$args=@('-S',$src,'-B',$build,'-G','Ninja',"-DCMAKE_MAKE_PROGRAM=$ninja","-DCMAKE_C_COMPILER=$cc","-DCMAKE_CXX_COMPILER=$cxx",'-DCMAKE_C_FLAGS=-march=x86-64 -D_WIN32_WINNT=0x0A00 -DWINVER=0x0A00','-DCMAKE_CXX_FLAGS=-march=x86-64 -D_WIN32_WINNT=0x0A00 -DWINVER=0x0A00','-DCMAKE_BUILD_TYPE=Release','-DCMAKE_EXE_LINKER_FLAGS=-static -Wl,--verbose,-Map,C:/m01/llama-server.map','-DCMAKE_EXPORT_COMPILE_COMMANDS=ON','-DLLAMA_BUILD_NUMBER=12864','-DLLAMA_BUILD_COMMIT=2924a0e26b10f75e3f970443d5fca204cea4cae1','-DFETCHCONTENT_FULLY_DISCONNECTED=ON')
foreach($o in $opts){$args+=('-D'+$o)}
Run $cmake $args
$stage='configuration_verify'
$cache=Get-Content -LiteralPath (Join-Path $build 'CMakeCache.txt') -Raw
foreach($o in $opts){$k,$v=$o.Split('=',2);Require ($cache -match ('(?m)^'+[regex]::Escape($k)+':BOOL='+[regex]::Escape($v)+'\r?$')) ('CACHE_'+$k)}
$e=UnitEvidence (Get-Content -LiteralPath (Join-Path $build 'compile_commands.json') -Raw) $src
Emit 'M01_COMPILE_DATABASE' @{psVersion=$PSVersionTable.PSVersion.ToString();rawType=$e.rawType;rows=$e.rows;reg=$e.reg;dl=$e.dl;badDefinitions=$e.badDefinitions;invalidRows=$e.invalidRows}
Require ($e.reg -eq 1 -and $e.dl -eq 1 -and $e.invalidRows -eq 0) 'PATCH_COMPILE_UNITS'
Require ($e.badDefinitions -eq 0 -and $e.valid) 'STATIC_COMPILE_DEFINITIONS'
Require ($cache -match '(?m)^CMAKE_EXE_LINKER_FLAGS:STRING=-static -Wl,--verbose,-Map,C:/m01/llama-server\.map\r?$') 'STATIC_EXECUTABLE_LINK_FLAGS'
Emit 'M01_BUILD_CONFIG' @{requiredFlags=$opts.Count;patchedUnits=($e.reg+$e.dl);cpu='x86-64 generic';static=$true;staticExecutableLink=$true;openmp=$false;dynamicBackend=$false}
$stage='windows_api_configuration'
$database=ConvertFrom-Json -InputObject (Get-Content -LiteralPath (Join-Path $build 'compile_commands.json') -Raw) -ErrorAction Stop
$expectedUnits=@('ggml/src/ggml-backend-reg.cpp','ggml/src/ggml-backend-dl.cpp','vendor/cpp-httplib/httplib.cpp')
$hits=@{};$badTarget=0
foreach($rel in $expectedUnits){$hits[$rel]=0}
foreach($row in $database){
  $path=$row.file.Replace('/','\')
  if(-not [IO.Path]::IsPathRooted($path)){$path=Join-Path ($row.directory.Replace('/','\')) $path}
  $path=[IO.Path]::GetFullPath($path)
  foreach($rel in $expectedUnits){
    if($path -ine [IO.Path]::GetFullPath((Join-Path $src ($rel.Replace('/','\'))))){continue}
    $hits[$rel]++
    $targetOK=($row.command -match '(?:^|\s)"?-D_WIN32_WINNT=0x0A00"?(?:\s|$)' -and $row.command -match '(?:^|\s)"?-DWINVER=0x0A00"?(?:\s|$)')
    if(-not $targetOK){$badTarget++}
    Emit 'M01_WINDOWS_API_UNIT' @{unit=$rel;targetFlags=$targetOK}
  }
}
Emit 'M01_WINDOWS_API_CONFIG' @{hits=$hits;badTarget=$badTarget}
Require ($badTarget -eq 0 -and @($expectedUnits|Where-Object {$hits[$_] -ne 1}).Count -eq 0) 'WINDOWS_API_UNIT_FLAGS'
$sw=[Diagnostics.Stopwatch]::StartNew()
$stage='build_cpp_httplib_first'
Run $cmake @('--build',$build,'--target','cpp-httplib','--parallel','2')
Emit 'M01_CPPHTTPLIB_FIRST_PASS' @{compiled=$true;elapsedSeconds=[math]::Round($sw.Elapsed.TotalSeconds,2)}
$stage='build_server'
$commands=@(& $ninja '-C' $build '-t' 'commands' 'llama-server')
$cmdExit=$LASTEXITCODE
Require ($cmdExit -eq 0 -and $commands.Count -gt 0) 'NINJA_COMMANDS'
$final=[string]$commands[-1]
Require ($final -match 'llama-server\.exe' -and $final -match '--verbose' -and $final -match 'llama-server\.map' -and $final -match '(?:^|\s)-static(?:\s|$)') 'FINAL_LINK_COMMAND'
$finalBytes=[Text.Encoding]::UTF8.GetBytes($final)
$hasher=[Security.Cryptography.SHA256]::Create()
try{$finalSha=([BitConverter]::ToString($hasher.ComputeHash($finalBytes))).Replace('-','').ToLowerInvariant()}finally{$hasher.Dispose()}
Require ($final.Length -le 16000) 'FINAL_LINK_COMMAND_BOUND'
Emit 'M01_B4_FINAL_LINK_COMMAND' @{sha256=$finalSha;characters=$final.Length;command=$final.Replace($root,'<scratch>')}
$buildLines=@(CaptureLink $cmake @('--build',$build,'--target','llama-server','--parallel','2') 'build_server' $build)
$sw.Stop()
$map=Join-Path $root 'llama-server.map'
Require ((Test-Path -LiteralPath $map -PathType Leaf) -and (Get-Item -LiteralPath $map).Length -gt 0) 'FINAL_LINK_MAP'
$rows=@(LinkedMembers $buildLines)
Require ($rows.Count -gt 0 -and $rows.Count -le 10000) 'FINAL_LINK_MEMBERS'
$explicit=@([regex]::Matches($final,'(?i)(?:^|\s)([A-Za-z0-9_./\\-]+\.a)(?=\s|$)')|ForEach-Object {$_.Groups[1].Value})
Require ($explicit.Count -gt 0) 'EXPLICIT_LINK_ARCHIVE_LIST'
Emit 'M01_B4_R2_EXPLICIT_ARCHIVES' @{count=$explicit.Count;paths=$explicit}
$unresolved=0
foreach($group in @($rows|Group-Object archive)){
  $members=@($group.Group|ForEach-Object {$_.member}|Sort-Object -Unique)
  $loc=ResolveArchive $group.Name $members $explicit $build $tc $true
  if($loc.kind -eq 'unresolved'){$unresolved++;$hash=$null}else{$hash=(Get-FileHash -LiteralPath $loc.path -Algorithm SHA256).Hash.ToLowerInvariant()}
  Emit 'M01_B4_LINK_ARCHIVE' @{kind=$loc.kind;reported=$group.Name;relative=$loc.relative;sha256=$hash;memberCount=$members.Count;members=$members;reason=$loc.reason;missing=$loc.missing;candidateCount=$loc.candidateCount;tableCount=$loc.tableCount}
}
Emit 'M01_B4_LINK_EVIDENCE' @{memberRecords=$rows.Count;archives=@($rows|Group-Object archive).Count;unresolved=$unresolved;mapBytes=(Get-Item -LiteralPath $map).Length;mapSha256=(Get-FileHash -LiteralPath $map -Algorithm SHA256).Hash.ToLowerInvariant();completeNoticeClosure=$false}
Require ($unresolved -eq 0 -and @($rows|Group-Object archive).Count -eq 18) 'FRESH_ARCHIVE_CLOSURE'
$stage='pe_inspect'
$exe=Join-Path $build 'bin\llama-server.exe'
Require (Test-Path -LiteralPath $exe -PathType Leaf) 'SERVER_OUTPUT_MISSING'
$pe=& $readobj '--file-headers' '--coff-imports' $exe
$rc=$LASTEXITCODE
Require ($rc -eq 0) 'PE_READ'
$txt=$pe -join [Environment]::NewLine
Require ($txt -match 'IMAGE_FILE_MACHINE_AMD64') 'PE_NOT_X64'
$imports=@(PEImports $txt)
Require ($imports.Count -gt 0) 'PE_IMPORTS_EMPTY'
Emit 'M01_RUNTIME_PE' @{machine='AMD64';bytes=(Get-Item -LiteralPath $exe).Length;sha256=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant();imports=$imports;compileSeconds=[math]::Round($sw.Elapsed.TotalSeconds,2)}
$unexpected=@(UnexpectedImports $imports)
Emit 'M01_PE_IMPORT_DISPOSITION' @{importCount=$imports.Count;unexpected=$unexpected}
Require ($unexpected.Count -eq 0) 'UNEXPECTED_DYNAMIC_RUNTIME'
$stage='clean_version'
CleanVersion $exe
$stage='runtime_startup_modules'
$actualChild=Join-Path $root 'runtime-only\llama-server.exe'
Require (!(Test-Path -LiteralPath (Join-Path $root 'runtime-only\absent.gguf'))) 'MISSING_MODEL_PRESENT'
ObserveQualified $actualChild 'version'
$stage='runtime_missing_model'
ObserveQualified $actualChild 'missing'
$stage='offline_post'
Offline 'after'
Emit 'M01_BUILD_SCOPED_PASS' @{serverBuilt=$true;peInspected=$true;noModel=$true;scope='disposable isolated compile, corrected archive attribution and clean no-model version plus debug startup module witness'}
exit 0
'@
  $tokens=$null;$errors=$null
  $null=[Management.Automation.Language.Parser]::ParseInput($code,[ref]$tokens,[ref]$errors)
  Require (@($errors).Count -eq 0) 'BUILD_SCRIPT_PARSE'
  $scriptFile=Join-Path $root 'build.ps1'
  [IO.File]::WriteAllText($scriptFile,$code,[Text.UTF8Encoding]::new($false))
  $stage='legacy_fixture_preflight'
  $legacy=[string](Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe')
  Require (Test-Path -LiteralPath $legacy -PathType Leaf) 'LEGACY_POWERSHELL_MISSING'
  & $legacy -NoProfile -NonInteractive -File $scriptFile -FixtureOnly
  $fixtureExit=$LASTEXITCODE
  Require ($fixtureExit -eq 0) 'LEGACY_FIXTURE_PREFLIGHT'
  $stage='host_tools'
  $curl=[string](Join-Path $env:SystemRoot 'System32\curl.exe')
  $tar=[string](Join-Path $env:SystemRoot 'System32\tar.exe')
  $git=[string](Join-Path $env:ProgramFiles 'Git\cmd\git.exe')
  foreach($tool in @($curl,$tar,$git)){Require (Test-Path -LiteralPath $tool -PathType Leaf) ('HOST_TOOL_MISSING_'+(Split-Path $tool -Leaf))}
  Emit 'M01_HOST_TOOLS' @{curl=(Split-Path $curl -Leaf);tar=(Split-Path $tar -Leaf);git=(Split-Path $git -Leaf);scalar=$true}
  $stage='acquire'
  $env:GIT_TERMINAL_PROMPT='0'
  $env:GIT_CONFIG_NOSYSTEM='1'
  $env:GIT_CONFIG_GLOBAL=Join-Path $root 'empty.gitconfig'
  [IO.File]::WriteAllText($env:GIT_CONFIG_GLOBAL,'',[Text.UTF8Encoding]::new($false))
  $env:GIT_LFS_SKIP_SMUDGE='1'
  Asset 'llvm' 'https://github.com/mstorsjo/llvm-mingw/releases/download/20261202/llvm-mingw-20261202-ucrt-x86_64.zip' 190692164 '89853ceeae5863c9e69b13576d0da910b586aff5b250a3a4c2951cd71b497158' 'llvm'
  Asset 'cmake' 'https://github.com/Kitware/CMake/releases/download/v4.2.0/cmake-4.2.0-windows-x86_64.zip' 50377806 'cf35a516c4f5f4646b301e51c8e24b168cc012c3b1453b8f675303b54eb0ef45' 'cmake'
  Asset 'ninja' 'https://github.com/ninja-build/ninja/releases/download/v1.13.2/ninja-win.zip' 291570 '07fc8261b42b20e71d1720b39068c2e14ffcee6396b76fb7a795fb460b78dc65' 'ninja'
  $stage='source_fetch'
  $src=Join-Path $root 'src'
  $null=New-Item -ItemType Directory -Path $src
  $null=Capture $git @('-C',$src,'init','--quiet')
  $null=Capture $git @('-C',$src,'config','core.autocrlf','false')
  $null=Capture $git @('-C',$src,'config','core.longpaths','true')
  $rev='2924a0e26b10f75e3f970443d5fca204cea4cae1'
  $null=Capture $git @('-C',$src,'-c','credential.helper=','fetch','--depth=1','--no-tags','--no-recurse-submodules','https://github.com/ggml-org/llama.cpp.git',$rev)
  $null=Capture $git @('-C',$src,'checkout','--detach','--quiet','FETCH_HEAD')
  $actual=Capture $git @('-C',$src,'rev-parse','HEAD')
  $tree=Capture $git @('-C',$src,'rev-parse','HEAD^{tree}')
  Require ($actual -eq $rev -and $tree -eq 'd3499e6b37c06b7ab0ec4dbf38dec1a9f20ac1d7') 'SOURCE_IDENTITY'
  $stage='source_patch'
  $patchText=@'
PilotODIN M01: held upstream overlay, exact base 2924a0e26b10f75e3f970443d5fca204cea4cae1
MIT License

Copyright (c) 2023-2026 The ggml authors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

diff --git a/ggml/src/ggml-backend-reg.cpp b/ggml/src/ggml-backend-reg.cpp
index c3bc92679ffd60b62027bbcef741405861228d15..8237806250c706db532171b97aa1f8882653d25f 100644
--- a/ggml/src/ggml-backend-reg.cpp
+++ b/ggml/src/ggml-backend-reg.cpp
@@ -217,7 +217,8 @@
         devices.push_back(device);
     }
 
-    ggml_backend_reg_t load_backend(const fs::path & path, bool silent) {
+#ifdef GGML_BACKEND_DL
+    ggml_backend_reg_t load_backend(const fs::path & path, bool silent) {
         dl_handle_ptr handle { dl_load_library(path) };
         if (!handle) {
             if (!silent) {
@@ -285,9 +286,10 @@
             devices.end());
 
         // remove backend
-        backends.erase(it);
-    }
-};
+        backends.erase(it);
+    }
+#endif // GGML_BACKEND_DL
+};
 
 static ggml_backend_registry & get_reg() {
     static ggml_backend_registry reg;
@@ -390,15 +392,25 @@
 }
 
 // Dynamic loading
-ggml_backend_reg_t ggml_backend_load(const char * path) {
-    return get_reg().load_backend(path, false);
-}
-
-void ggml_backend_unload(ggml_backend_reg_t reg) {
-    get_reg().unload_backend(reg, true);
-}
-
-static fs::path get_executable_path() {
+ggml_backend_reg_t ggml_backend_load(const char * path) {
+#ifdef GGML_BACKEND_DL
+    return get_reg().load_backend(path, false);
+#else
+    (void) path;
+    return nullptr;
+#endif
+}
+
+void ggml_backend_unload(ggml_backend_reg_t reg) {
+#ifdef GGML_BACKEND_DL
+    get_reg().unload_backend(reg, true);
+#else
+    (void) reg;
+#endif
+}
+
+#ifdef GGML_BACKEND_DL
+static fs::path get_executable_path() {
 #if defined(__APPLE__)
     // get executable path
     std::vector<char> path;
@@ -561,15 +573,17 @@
         return nullptr;
     }
 
-    return get_reg().load_backend(best_path, silent);
-}
-
-void ggml_backend_load_all() {
+    return get_reg().load_backend(best_path, silent);
+}
+#endif // GGML_BACKEND_DL
+
+void ggml_backend_load_all() {
     ggml_backend_load_all_from_path(nullptr);
 }
 
-void ggml_backend_load_all_from_path(const char * dir_path) {
-#ifdef NDEBUG
+void ggml_backend_load_all_from_path(const char * dir_path) {
+#ifdef GGML_BACKEND_DL
+#ifdef NDEBUG
     bool silent = true;
 #else
     bool silent = false;
@@ -593,7 +607,12 @@
     ggml_backend_load_best("cpu",      silent, dir_path);
     // check the environment variable GGML_BACKEND_PATH to load an out-of-tree backend
     const char * backend_path = std::getenv("GGML_BACKEND_PATH");
-    if (backend_path) {
-        ggml_backend_load(backend_path);
-    }
-}
+    if (backend_path) {
+        ggml_backend_load(backend_path);
+    }
+#else
+    // Static registry only: never enumerate directories or consult backend paths.
+    (void) dir_path;
+    (void) get_reg();
+#endif
+}
diff --git a/ggml/src/ggml-backend-dl.cpp b/ggml/src/ggml-backend-dl.cpp
index a65cf009055283d8b0b583326452d66c62908aed..b23a4481ffb197bf39e54f56250ba20c57428588 100644
--- a/ggml/src/ggml-backend-dl.cpp
+++ b/ggml/src/ggml-backend-dl.cpp
@@ -1,6 +1,24 @@
 #include "ggml-backend-dl.h"
 
-#ifdef _WIN32
+#ifndef GGML_BACKEND_DL
+
+// Defence in depth: direct low-level calls cannot load dynamic backends.
+dl_handle * dl_load_library(const fs::path & path) {
+    (void) path;
+    return nullptr;
+}
+
+void * dl_get_sym(dl_handle * handle, const char * name) {
+    (void) handle;
+    (void) name;
+    return nullptr;
+}
+
+const char * dl_error() {
+    return "dynamic backend loading disabled";
+}
+
+#elif defined(_WIN32)
 
 dl_handle * dl_load_library(const fs::path & path) {
     // suppress error dialogs for missing DLLs
'@
  $patchFile=Join-Path $root 'overlay.patch'
  [IO.File]::WriteAllText($patchFile,($patchText.Replace([string][char]13,'')+[char]10),[Text.UTF8Encoding]::new($false))
  Require ((Capture $git @('hash-object',$patchFile)) -eq '8905b1a233cbd01cd31bec30b39e67cc09c49a71') 'PATCH_IDENTITY'
  $sourceNames=@('ggml/src/ggml-backend-reg.cpp','ggml/src/ggml-backend-dl.cpp')
  $pre=@('c3bc92679ffd60b62027bbcef741405861228d15','a65cf009055283d8b0b583326452d66c62908aed')
  $post=@('8237806250c706db532171b97aa1f8882653d25f','b23a4481ffb197bf39e54f56250ba20c57428588')
  for($i=0;$i -lt 2;$i++){Require ((Capture $git @('-C',$src,'hash-object',$sourceNames[$i])) -eq $pre[$i]) 'PATCH_PREIMAGE'}
  $null=Capture $git @('-C',$src,'apply','--check',$patchFile)
  $null=Capture $git @('-C',$src,'apply',$patchFile)
  for($i=0;$i -lt 2;$i++){Require ((Capture $git @('-C',$src,'hash-object',$sourceNames[$i])) -eq $post[$i]) 'PATCH_POSTIMAGE'}
  $changed=@((Capture $git @('-C',$src,'diff','--name-only')) -split '\r?\n'|Sort-Object)
  Require (($changed -join '|') -eq (($sourceNames|Sort-Object) -join '|')) 'PATCH_SCOPE'
  Emit 'M01_SOURCE' @{commit=$actual;tree=$tree;overlay='8905b1a233cbd01cd31bec30b39e67cc09c49a71';postimages=$post;changed=$changed}
  $stage='notices'
  $tc=Join-Path $root 'llvm\llvm-mingw-20261202-ucrt-x86_64'
  $notices=@((Join-Path $tc 'LICENSE.TXT'),(Join-Path $tc 'x86_64-w64-mingw32\share\mingw32\COPYING'),(Join-Path $tc 'x86_64-w64-mingw32\share\mingw32\COPYING.MinGW-w64.txt'),(Join-Path $tc 'x86_64-w64-mingw32\share\mingw32\COPYING.MinGW-w64-runtime.txt'),(Join-Path $src 'LICENSE'))
  foreach($p in $notices){Require (Test-Path -LiteralPath $p -PathType Leaf) 'NOTICE_MISSING';Require ((Get-Item -LiteralPath $p).Length -gt 0) 'NOTICE_EMPTY';Emit 'M01_NOTICE' @{name=(Split-Path $p -Leaf);sha256=(Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant()}}
  $sourceNotices=@(
    @{path='licenses/LICENSE-jsonhpp';blob='b5a10275c1cdff6d2d1b4d84f51922d42499dec5'},
    @{path='vendor/cpp-httplib/LICENSE';blob='3e5ed359a2bb16f52c383745c25f14bb7a81c9e4'},
    @{path='vendor/nlohmann/json.hpp';blob='8547911c08984414c680fc2b775b87de63cc9499'},
    @{path='vendor/hash/xxhash/LICENSE';blob='e4c5da7234eca7baad9a46f0b144e49ccad2e500'},
    @{path='vendor/hash/rotate-bits/LICENSE.md';blob='4a07c57f26755bfe13453ad4a23f8ebb8b3d3d92'},
    @{path='vendor/hash/sha1/sha1.c';blob='4d84340d43e625f90011c39d7694a48aa539d80a'},
    @{path='vendor/hash/sha256/LICENSE';blob='950b19483ab03709fc810c59a76c24666b99dab2'},
    @{path='vendor/miniaudio/miniaudio.h';blob='b8f61372d97c88b54b97227a5d1d60902726b8e4'},
    @{path='vendor/stb/stb_image.h';blob='9e65b834cfd7e34d9f8f8bd81d1c5e6eae128fc7'},
    @{path='vendor/sheredom/subprocess.h';blob='67420c10356bcdad03b89d04700a598ac0c768df'}
  )
  foreach($n in $sourceNotices){$p=Join-Path $src $n.path;Require ((Capture $git @('-C',$src,'hash-object',$n.path)) -eq $n.blob) 'SOURCE_NOTICE_IDENTITY';Emit 'M01_B4_SOURCE_NOTICE' @{relative=$n.path;blob=$n.blob;sha256=(Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant();bytes=(Get-Item -LiteralPath $p).Length}}
  $toolNotices=@(Get-ChildItem -LiteralPath $tc -Recurse -File|Where-Object {$_.Name -match '^(LICENSE|COPYING|NOTICE)([._-]|$)'})
  Require ($toolNotices.Count -ge 4 -and $toolNotices.Count -le 500) 'TOOL_NOTICE_INVENTORY_BOUND'
  foreach($p in $toolNotices){Emit 'M01_B4_TOOL_NOTICE' @{relative=$p.FullName.Substring($tc.Length+1).Replace('\','/');bytes=$p.Length;sha256=(Get-FileHash -LiteralPath $p.FullName -Algorithm SHA256).Hash.ToLowerInvariant()}}
  $stage='exact_image_layer_metadata'
  $driver=Dock @('info','--format','{{.Driver}}')
  $dockerRoot=Dock @('info','--format','{{.DockerRootDir}}')
  Require ($driver -eq 'windowsfilter' -and [IO.Path]::IsPathRooted($dockerRoot) -and (Test-Path -LiteralPath $dockerRoot -PathType Container)) 'LAYER_DRIVER_ROOT'
  $diffs=@($im.RootFS.Layers)
  Require ($diffs.Count -gt 0 -and $diffs.Count -le 64 -and @($diffs|Where-Object {$_ -notmatch '^sha256:[a-f0-9]{64}$'}).Count -eq 0) 'ROOTFS_DIFF_IDS'
  $chain=$null;$cacheIds=@()
  foreach($diff in $diffs){
    if($null -eq $chain){$chain=$diff}else{$chain='sha256:'+([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($chain+' '+$diff))).ToLowerInvariant())}
    $db=Join-Path $dockerRoot ('image\windowsfilter\layerdb\sha256\'+$chain.Substring(7))
    Require (Test-Path -LiteralPath (Join-Path $db 'cache-id') -PathType Leaf) 'LAYER_CACHE_ID_MISSING'
    $cache=(Get-Content -LiteralPath (Join-Path $db 'cache-id') -Raw).Trim()
    $storedDiff=(Get-Content -LiteralPath (Join-Path $db 'diff') -Raw).Trim()
    Require ($cache -match '^[a-f0-9]{64}$' -and $storedDiff -eq $diff -and $cacheIds -notcontains $cache) 'LAYER_METADATA_IDENTITY'
    $cacheIds+=$cache
    Emit 'M01_LAYER_CHAIN' @{chain=$chain;diff=$diff;cache=$cache}
  }
  Require ($cacheIds.Count -eq $diffs.Count) 'LAYER_CHAIN_COMPLETE'
  [IO.File]::WriteAllLines((Join-Path $root 'layer-ids.txt'),[string[]]$cacheIds,[Text.UTF8Encoding]::new($false))
  $cs=@"
using System;
using System.IO;
using System.Text;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;
public static class M01LayerPath {
  [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)]
  static extern uint GetFinalPathNameByHandle(SafeFileHandle h,StringBuilder b,uint size,uint flags);
  public static string Native(SafeFileHandle h){
    var b=new StringBuilder(32768);
    uint n=GetFinalPathNameByHandle(h,b,(uint)b.Capacity,2);
    if(n==0||n>=b.Capacity)throw new IOException("native path error "+Marshal.GetLastWin32Error());
    return b.ToString();
  }
}
"@
  Add-Type -TypeDefinition $cs
  function VerifyLayer([string]$native,[string]$expectedHash,[long]$expectedBytes){
    if($native -notmatch '(?i)^\\Device\\HarddiskVolume\d+\\.*\\windowsfilter\\([a-f0-9]{64})\\Files\\Windows\\System32\\([a-z0-9_.-]+\.dll)$'){return $false}
    $layer=$Matches[1];$leaf=$Matches[2]
    if($cacheIds -cnotcontains $layer){return $false}
    $candidate=Join-Path $dockerRoot ('windowsfilter\'+$layer+'\Files\Windows\System32\'+$leaf)
    if(!(Test-Path -LiteralPath $candidate -PathType Leaf)){return $false}
    $fs=[IO.File]::Open($candidate,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete)
    try{
      $actualNative=[M01LayerPath]::Native($fs.SafeFileHandle)
      $actualSha=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($fs)).ToLowerInvariant()
      $ok=($actualNative -ieq $native -and $actualSha -ceq $expectedHash -and $fs.Length -eq $expectedBytes)
      Emit 'M01_LAYER_VERIFIED' @{layer=$layer;name=$leaf;nativeMatch=($actualNative -ieq $native);hashMatch=($actualSha -ceq $expectedHash);bytes=$fs.Length;sha256=$actualSha;ok=$ok}
      return $ok
    }finally{$fs.Dispose()}
  }

  $stage='build_container_create'
  $name='pilotodin-m01-build-'+$env:GITHUB_RUN_ID
  $owned=Dock @('create','--pull','never','--name',$name,'--isolation','process','--network','none','--mount',('type=bind,source='+$root+',target=C:\m01'),'--entrypoint','powershell.exe',$im.Id,'-NoProfile','-NonInteractive','-File','C:\m01\build.ps1')
  Require ($owned -match '^[0-9a-f]{64}$') 'CONTAINER_ID'
  $ci=@((Dock @('container','inspect',$owned)|ConvertFrom-Json))[0]
  $mounts=@($ci.Mounts)
  $ports=if($null -eq $ci.HostConfig.PortBindings){0}else{@($ci.HostConfig.PortBindings.PSObject.Properties|ForEach-Object {$_.Name}).Count}
  $mountOK=($mounts.Count -eq 1 -and $mounts[0].Type -eq 'bind' -and $mounts[0].Source -eq $root -and $mounts[0].Destination -eq 'C:\m01' -and $mounts[0].RW -eq $true)
  $conf=@{image=($ci.Image -eq $im.Id);isolation=($ci.HostConfig.Isolation -eq 'process');network=($ci.HostConfig.NetworkMode -eq 'none');mountCount=$mounts.Count;mountExact=$mountOK;portCount=$ports;publishAll=($ci.HostConfig.PublishAllPorts -eq $true)}
  Emit 'M01_BUILD_CONTAINER_CONFIG' $conf
  Require ($conf.image -and $conf.isolation -and $conf.network -and $conf.mountExact -and $ports -eq 0 -and -not $conf.publishAll) 'BUILD_CONTAINER_CONFIG'
  $stage='actual_build'
  $output=@(& $docker start -a $owned)
  $native=$LASTEXITCODE
  foreach($line in $output){Write-Host $line}
  $ci=@((Dock @('container','inspect',$owned)|ConvertFrom-Json))[0]
  Emit 'M01_BUILD_CONTAINER_EXIT' @{startExit=$native;exit=$ci.State.ExitCode;status=$ci.State.Status;network=$ci.HostConfig.NetworkMode}
  Require ($native -eq 0 -and $ci.State.ExitCode -eq 0 -and $ci.State.Status -eq 'exited' -and $ci.HostConfig.NetworkMode -eq 'none') 'BUILD_CONTAINER_FAILED'
  $stage='host_output_identity'
  $exe=Join-Path $root 'build\bin\llama-server.exe'
  Require (Test-Path -LiteralPath $exe -PathType Leaf) 'HOST_OUTPUT_MISSING'
  Emit 'M01_HOST_OUTPUT' @{bytes=(Get-Item -LiteralPath $exe).Length;sha256=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant();retainedOutsideRunner=$false}
  function ReconcileObserved([string]$mode,[string[]]$output,[string]$expectedSha){
  $summary=@($output|Where-Object {$_ -match '^M01_DIAG_SUMMARY '})
  $psummary=@($output|Where-Object {$_ -match '^M01_NATIVE_PROOF_SUMMARY '})
  $events=@($output|Where-Object {$_ -match '^M01_DIAG_EVENT '})
  $proofs=@($output|Where-Object {$_ -match '^M01_NATIVE_PROOF '})
  $unloads=@($output|Where-Object {$_ -match '^M01_NATIVE_UNLOAD '})
  $candidates=@($output|Where-Object {$_ -match '^M01_LAYER_CANDIDATE '}|ForEach-Object {$_.Substring('M01_LAYER_CANDIDATE '.Length)|ConvertFrom-Json})
  Require ($summary.Count -eq 1 -and $psummary.Count -eq 1 -and $events.Count -eq $proofs.Count -and $events.Count -le 201) 'CONTROL_ROWS'
  $s=$summary[0].Substring('M01_DIAG_SUMMARY '.Length).Split('|')
  $p=$psummary[0].Substring('M01_NATIVE_PROOF_SUMMARY '.Length).Split('|')
  $expectedExit=if($mode -eq 'missing'){'1'}else{'0'}
  $nativeState=@($output|Where-Object {$_ -match '^M01_RUNTIME_NATIVE_STATE '})
  Require ($nativeState.Count -eq 1 -and $nativeState[0] -eq ('M01_RUNTIME_NATIVE_STATE 1|0|'+$expectedExit+'|'+$expectedExit)) 'CONSTRAINED_NATIVE_STATE'
  Require ($s.Count -eq 16 -and $p.Count -eq 3 -and $s[0] -eq '1' -and [int]$s[1] -eq ($events.Count-1) -and $s[4] -eq '0' -and $s[8] -eq $expectedExit -and $s[9] -eq '1' -and $s[10] -eq '1' -and $s[15] -eq '0' -and $p[1] -eq '1' -and $p[2] -eq '1') 'BASE_CONTROL'
  $op=@($output|Where-Object {$_ -match '^M01_RUNTIME_OPERATION '}|ForEach-Object {$_.Substring('M01_RUNTIME_OPERATION '.Length)|ConvertFrom-Json})
  Require ($op.Count -eq 1 -and $op[0].mode -eq $mode -and $op[0].expectedOutput -and $op[0].pidSettled -and $op[0].listenerBefore -eq 0 -and $op[0].listenerAfter -eq 0 -and $op[0].sha256 -eq $expectedSha -and $op[0].inheritedHandles -eq 3) 'OPERATION_IDENTITY_SETTLEMENT'
  $verified=0;$aliases=0;$nt=$false;$k32=$false;$ver=$false;$versionUnload=$false;$exeCount=0
  for($i=0;$i -lt $events.Count;$i++){
    $e=$events[$i].Substring('M01_DIAG_EVENT '.Length).Split('|')
    $v=$proofs[$i].Substring('M01_NATIVE_PROOF '.Length).Split('|')
    Require ($e.Count -eq 18 -and $v.Count -eq 10 -and $e[1] -eq $v[0] -and $e[11] -eq '0') 'EVENT_PAIR'
    if($e[0] -eq 'exe'){$exeCount++;Require ($e[10] -eq '1' -and $v[1] -eq '1') 'EXE_IDENTITY';continue}
    Require ($e[0] -eq 'dll') 'EVENT_KIND'
    $name=$e[13]
    if($e[9] -eq '1' -and $e[10] -eq '1' -and $v[1] -eq '1'){
      $cc=@($candidates|Where-Object {$_.name -ieq $name})
      Require ($cc.Count -eq 1 -and $cc[0].sha256 -match '^[a-f0-9]{64}$' -and $cc[0].bytes -gt 0) 'DIRECT_MODULE_HASH'
      $verified++
    }
    else{
      Require ($name -match '^[a-zA-Z0-9_.-]+\.dll$' -and $v[7] -match ('(?i)\\System32\\'+[regex]::Escape($name)+'$')) 'ALIAS_NAME'
      $cc=@($candidates|Where-Object {$_.name -ieq $name})
      Require ($cc.Count -eq 1 -and $cc[0].sha256 -match '^[a-f0-9]{64}$' -and $cc[0].bytes -gt 0) 'ALIAS_CONTAINER_HASH'
      Require (VerifyLayer $v[7] $cc[0].sha256 $cc[0].bytes) 'ALIAS_LAYER_IDENTITY'
      # A real matching observed path must reject both wrong bytes and a nonmember layer.
      $layerMatch=[regex]::Match($v[7],'(?i)\\windowsfilter\\([a-f0-9]{64})\\Files\\')
      Require $layerMatch.Success 'NEGATIVE_LAYER_PARSE'
      $foreign=$v[7].Replace($layerMatch.Groups[1].Value,('0'*64))
      Require ($foreign -ne $v[7] -and $foreign -match '(?i)\\windowsfilter\\0{64}\\Files\\') 'NEGATIVE_LAYER_SHAPE'
      Require (!(VerifyLayer $foreign $cc[0].sha256 $cc[0].bytes)) 'FOREIGN_LAYER_NEGATIVE'
      Require (!(VerifyLayer $v[7] ('0'*64) $cc[0].bytes)) 'WRONG_HASH_NEGATIVE'
      $verified++;$aliases++
    }
    if($name -ieq 'ntdll.dll'){$nt=$true}
    if($name -ieq 'kernel32.dll'){$k32=$true}
    if($name -ieq 'version.dll'){$ver=$true;if($unloads -contains ('M01_NATIVE_UNLOAD '+$e[1])){$versionUnload=$true}}
  }
  Require ($exeCount -eq 1 -and $verified -eq [int]$s[1] -and $nt -and $k32 -and ($mode -ne 'control' -or ($ver -and $versionUnload))) 'COMPLETE_LAYER_CONTROL'
  Emit 'M01_RUNTIME_MODULE_PASS' @{mode=$mode;dllEvents=$verified;aliases=$aliases;exe=$true;knownUnload=$versionUnload;wrongCandidateRefused=$true;wrongHashRefused=($aliases -gt 0);foreignLayerRefused=($aliases -gt 0);operationSha=$expectedSha;exit=[int]$expectedExit;settled=$true}
  }


  $expectedArchives=ConvertFrom-Json -InputObject '[{"relative":"common/libllama-common-base.a","memberCount":1,"members":["build-info.cpp.obj"],"sha256":null},{"relative":"common/libllama-common.a","memberCount":55,"members":["arg.cpp.obj","caps.cpp.obj","chat.cpp.obj","chat-auto-parser-generator.cpp.obj","chat-auto-parser-helpers.cpp.obj","chat-diff-analyzer.cpp.obj","chat-peg-parser.cpp.obj","chat-tts-norm.cpp.obj","cohere2moe.cpp.obj","common.cpp.obj","deepseek.cpp.obj","download.cpp.obj","file-lock.cpp.obj","fit.cpp.obj","functionary-v3-2.cpp.obj","gemma4.cpp.obj","gigachat-v3.cpp.obj","gpt-oss.cpp.obj","harmony-xml.cpp.obj","hf-cache.cpp.obj","inkling.cpp.obj","json.cpp.obj","json-schema.cpp.obj","json-schema-to-grammar.cpp.obj","k2-horizon.cpp.obj","kimi-k2.cpp.obj","kimi-k3.cpp.obj","lexer.cpp.obj","lfm2.cpp.obj","ling3.cpp.obj","llm-jp-harmony.cpp.obj","log.cpp.obj","minicpm5.cpp.obj","minimax-m3.cpp.obj","ministral3.cpp.obj","muse-glimmer.cpp.obj","muse-spark.cpp.obj","ngram-cache.cpp.obj","ngram-map.cpp.obj","ngram-mod.cpp.obj","parser.cpp.obj","parsers.cpp.obj","peg-parser.cpp.obj","preset.cpp.obj","qwen3-coder.cpp.obj","reasoning-budget.cpp.obj","runtime.cpp.obj","sampling.cpp.obj","speculative.cpp.obj","string.cpp.obj","subproc.cpp.obj","translate-gemma.cpp.obj","trie.cpp.obj","unicode.cpp.obj","value.cpp.obj"],"sha256":null},{"relative":"ggml/src/ggml-base.a","memberCount":8,"members":["ggml.c.obj","ggml-alloc.c.obj","ggml-backend.cpp.obj","ggml-backend-meta.cpp.obj","ggml-opt.cpp.obj","ggml-quants.c.obj","ggml-threading.cpp.obj","gguf.cpp.obj"],"sha256":null},{"relative":"ggml/src/ggml-cpu.a","memberCount":10,"members":["binary-ops.cpp.obj","ggml-cpu.c.obj","ggml-cpu.cpp.obj","ops.cpp.obj","quants.c.obj","repack.cpp.obj","tiled.cpp.obj","traits.cpp.obj","unary-ops.cpp.obj","vec.cpp.obj"],"sha256":null},{"relative":"ggml/src/ggml.a","memberCount":1,"members":["ggml-backend-reg.cpp.obj"],"sha256":null},{"relative":"lib/clang/23/lib/windows/libclang_rt.builtins-x86_64.a","memberCount":3,"members":["chkstk.S.obj","divti3.c.obj","udivmodti4.c.obj"],"sha256":"a946bd374ce40a8d9602199fa00902f9cf657e03569538866e83597bd5952297"},{"relative":"src/libllama.a","memberCount":43,"members":["llama.cpp.obj","llama-adapter.cpp.obj","llama-arch.cpp.obj","llama-batch.cpp.obj","llama-chat.cpp.obj","llama-context.cpp.obj","llama-grammar.cpp.obj","llama-graph.cpp.obj","llama-hparams.cpp.obj","llama-impl.cpp.obj","llama-io.cpp.obj","llama-kv-cache.cpp.obj","llama-kv-cache-dsa.cpp.obj","llama-kv-cache-dsa-iswa.cpp.obj","llama-kv-cache-dsv4.cpp.obj","llama-kv-cache-iswa.cpp.obj","llama-kv-cache-msa.cpp.obj","llama-memory.cpp.obj","llama-memory-hybrid.cpp.obj","llama-memory-hybrid-idx.cpp.obj","llama-memory-hybrid-iswa.cpp.obj","llama-memory-recurrent.cpp.obj","llama-mmap.cpp.obj","llama-model.cpp.obj","llama-model-loader.cpp.obj","llama-model-saver.cpp.obj","llama-moe-cache.cpp.obj","llama-sampler.cpp.obj","llama-vocab.cpp.obj","unicode.cpp.obj","unicode-data.cpp.obj","unity_0_cxx.cxx.obj","unity_1_cxx.cxx.obj","unity_10_cxx.cxx.obj","unity_11_cxx.cxx.obj","unity_2_cxx.cxx.obj","unity_3_cxx.cxx.obj","unity_4_cxx.cxx.obj","unity_5_cxx.cxx.obj","unity_6_cxx.cxx.obj","unity_7_cxx.cxx.obj","unity_8_cxx.cxx.obj","unity_9_cxx.cxx.obj"],"sha256":null},{"relative":"tools/mtmd/libmtmd.a","memberCount":13,"members":["mtmd.cpp.obj","mtmd-audio.cpp.obj","mtmd-graph.cpp.obj","mtmd-helper.cpp.obj","mtmd-helper-gen.cpp.obj","mtmd-image.cpp.obj","mtmd-model.cpp.obj","mtmd-subcontext.cpp.obj","unity_0_cxx.cxx.obj","unity_1_cxx.cxx.obj","unity_2_cxx.cxx.obj","unity_3_cxx.cxx.obj","unity_4_cxx.cxx.obj"],"sha256":null},{"relative":"tools/server/libllama-server-impl.a","memberCount":5,"members":["server.cpp.obj","server-connect.cpp.obj","server-http.cpp.obj","server-models.cpp.obj","server-models-sched.cpp.obj"],"sha256":null},{"relative":"tools/server/libserver-context.a","memberCount":12,"members":["server-chat.cpp.obj","server-common.cpp.obj","server-context.cpp.obj","server-decision.cpp.obj","server-mcp.cpp.obj","server-queue.cpp.obj","server-realtime.cpp.obj","server-schema.cpp.obj","server-slot-sched.cpp.obj","server-stream.cpp.obj","server-task.cpp.obj","server-tools.cpp.obj"],"sha256":null},{"relative":"ui/apps/chat/libllama-ui.a","memberCount":1,"members":["ui.cpp.obj"],"sha256":null},{"relative":"vendor/cpp-httplib/libcpp-httplib.a","memberCount":1,"members":["httplib.cpp.obj"],"sha256":null},{"relative":"vendor/hash/libvendor-hash.a","memberCount":2,"members":["hash.cpp.obj","sha256.c.obj"],"sha256":null},{"relative":"x86_64-w64-mingw32/lib/libc++.a","memberCount":47,"members":["abort_message.cpp.obj","algorithm.cpp.obj","call_once.cpp.obj","chrono.cpp.obj","condition_variable.cpp.obj","cxa_default_handlers.cpp.obj","cxa_demangle.cpp.obj","cxa_exception.cpp.obj","cxa_exception_storage.cpp.obj","cxa_guard.cpp.obj","cxa_handlers.cpp.obj","cxa_personality.cpp.obj","cxa_virtual.cpp.obj","directory_iterator.cpp.obj","error_category.cpp.obj","exception.cpp.obj","fallback_malloc.cpp.obj","filesystem_error.cpp.obj","functional.cpp.obj","future.cpp.obj","hash.cpp.obj","ios.cpp.obj","ios.instantiations.cpp.obj","iostream.cpp.obj","locale.cpp.obj","locale_win32.cpp.obj","memory.cpp.obj","mutex.cpp.obj","new_helpers.cpp.obj","operations.cpp.obj","optional.cpp.obj","path.cpp.obj","private_typeinfo.cpp.obj","random.cpp.obj","regex.cpp.obj","shared_mutex.cpp.obj","stdexcept.cpp.obj","stdlib_exception.cpp.obj","stdlib_new_delete.cpp.obj","stdlib_stdexcept.cpp.obj","stdlib_typeinfo.cpp.obj","string.cpp.obj","support.cpp.obj","system_error.cpp.obj","thread.cpp.obj","thread_win32.cpp.obj","variant.cpp.obj"],"sha256":"91726e083ddecb616d141af751efd801b0488bf24501532b765f002335ffa53d"},{"relative":"x86_64-w64-mingw32/lib/libmingw32.a","memberCount":16,"members":["lib64_libmingw32_a-_newmode.o","lib64_libmingw32_a-cinitexe.o","lib64_libmingw32_a-cxa_thread_atexit.o","lib64_libmingw32_a-dllargv.o","lib64_libmingw32_a-gccmain.o","lib64_libmingw32_a-merr.o","lib64_libmingw32_a-pseudo-reloc.o","lib64_libmingw32_a-pseudo-reloc-list.o","lib64_libmingw32_a-tls_atexit.o","lib64_libmingw32_a-tls_atexit_register.o","lib64_libmingw32_a-tls_exe_atexit_callback.o","lib64_libmingw32_a-tlssup.o","lib64_libmingw32_a-wildcard.o","lib64_libmingw32_a-xncommod.o","lib64_libmingw32_a-xthdloc.o","lib64_libmingw32_a-xtxtmode.o"],"sha256":"b95a640ea930ad17f87656f7dd6654f9280ba6060e18ef6cfbf8396cf42efc6a"},{"relative":"x86_64-w64-mingw32/lib/libmingwex.a","memberCount":38,"members":["lib64_libmingwex_a-__mingw_setusermatherr.o","lib64_libmingwex_a-btowc.o","lib64_libmingwex_a-CRT_fp10.o","lib64_libmingwex_a-dmisc.o","lib64_libmingwex_a-frexpf.o","lib64_libmingwex_a-g__fmt.o","lib64_libmingwex_a-gdtoa.o","lib64_libmingwex_a-gethex.o","lib64_libmingwex_a-gmisc.o","lib64_libmingwex_a-guard_dispatch.o","lib64_libmingwex_a-hd_init.o","lib64_libmingwex_a-hexnan.o","lib64_libmingwex_a-ldexp.o","lib64_libmingwex_a-ldexpf.o","lib64_libmingwex_a-loadcfg.o","lib64_libmingwex_a-mingw_cfguard_support.o","lib64_libmingwex_a-mingw_fprintf.o","lib64_libmingwex_a-mingw_pformat.o","lib64_libmingwex_a-mingw_printf.o","lib64_libmingwex_a-mingw_sformat.o","lib64_libmingwex_a-mingw_snprintf.o","lib64_libmingwex_a-mingw_sscanf.o","lib64_libmingwex_a-mingw_swprintf.o","lib64_libmingwex_a-mingw_vfprintf.o","lib64_libmingwex_a-mingw_vsnprintf.o","lib64_libmingwex_a-mingw_vsscanf.o","lib64_libmingwex_a-mingw_vswprintf.o","lib64_libmingwex_a-mingw_wcstold.o","lib64_libmingwex_a-mingw_wpformat.o","lib64_libmingwex_a-misc.o","lib64_libmingwex_a-smisc.o","lib64_libmingwex_a-strtodg.o","lib64_libmingwex_a-strtodnrp.o","lib64_libmingwex_a-strtof.o","lib64_libmingwex_a-strtopx.o","lib64_libmingwex_a-sum.o","lib64_libmingwex_a-wcstold.o","lib64_libmingwex_a-wctob.o"],"sha256":"fc7d9eb78f85de709118a6c3774380a2e3c2b3a0fcbdf901a7985461188ae36c"},{"relative":"x86_64-w64-mingw32/lib/libmsvcrt.a","memberCount":16,"members":["api-ms-win-crt-math-l1-1-0.dll","api-ms-win-crt-runtime-l1-1-0.dll","api-ms-win-crt-string-l1-1-0.dll","lib64_libucrt_extra_a-__initenv.o","lib64_libucrt_extra_a-__p___initenv.o","lib64_libucrt_extra_a-ucrt___local_stdio_printf_options.o","lib64_libucrt_extra_a-ucrt___local_stdio_scanf_options.o","lib64_libucrt_extra_a-ucrt__getmainargs.o","lib64_libucrt_extra_a-ucrt_amsg_exit.o","lib64_libucrt_extra_a-ucrt_fprintf.o","lib64_libucrt_extra_a-ucrt_ms_fwprintf.o","lib64_libucrt_extra_a-ucrt_printf.o","lib64_libucrt_extra_a-ucrt_snprintf.o","lib64_libucrt_extra_a-ucrt_sscanf.o","lib64_libucrt_extra_a-ucrt_vfprintf.o","lib64_libucrt_extra_a-ucrt_vsnprintf.o"],"sha256":"78b0319b9f2374ef7b65a5cbb6f1d5555b369f0668b2c9e356ad35224e8e1161"},{"relative":"x86_64-w64-mingw32/lib/libunwind.a","memberCount":4,"members":["libunwind.cpp.obj","UnwindLevel1.c.obj","UnwindRegistersSave.S.obj","Unwind-seh.cpp.obj"],"sha256":"96079437239f82fe1e50c5e3b4ca65fc2f520a8271b8842155eb0e48ce698590"}]'
  $actualArchives=@($output|Where-Object {$_ -match '^M01_B4_LINK_ARCHIVE '}|ForEach-Object {$_.Substring('M01_B4_LINK_ARCHIVE '.Length)|ConvertFrom-Json})
  Require ($actualArchives.Count -eq 18) 'FRESH_ARCHIVE_COUNT'
  foreach($ea in $expectedArchives){
    $aa=@($actualArchives|Where-Object {$_.relative -ceq $ea.relative})
    Require ($aa.Count -eq 1 -and $aa[0].reason -eq 'verified_members' -and $aa[0].memberCount -eq $ea.memberCount -and $aa[0].sha256 -match '^[a-f0-9]{64}$') 'FRESH_ARCHIVE_IDENTITY'
    Require (($aa[0].members -join '|') -ceq ($ea.members -join '|')) 'FRESH_ARCHIVE_MEMBERS'
    if($null -ne $ea.sha256){Require ($aa[0].sha256 -ceq $ea.sha256) 'FRESH_TOOL_ARCHIVE_HASH'}
  }
  Emit 'M01_RUNTIME_RIGHTS_CONTINUITY' @{archiveFamilies=18;exactMemberLists=$true;toolArchiveHashes=$true}

  $stage='backing_layer_reconciliation'
  $block=@{};$current=$null
  foreach($line in $output){
    if($line -match '^M01_RUNTIME_OBS_BEGIN (control|version|missing)$'){Require ($null -eq $current -and !$block.ContainsKey($Matches[1])) 'OBS_BLOCK_BEGIN';$current=$Matches[1];$block[$current]=[Collections.Generic.List[string]]::new();continue}
    if($line -match '^M01_RUNTIME_OBS_END (control|version|missing)$'){Require ($current -eq $Matches[1]) 'OBS_BLOCK_END';$current=$null;continue}
    if($null -ne $current){$block[$current].Add([string]$line)}
  }
  Require ($null -eq $current -and $block.Count -eq 3) 'OBS_BLOCK_COUNT'
  $serverSha=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()
  $childSha=(Get-FileHash -LiteralPath (Join-Path $root 'module-control\module-child.exe') -Algorithm SHA256).Hash.ToLowerInvariant()
  ReconcileObserved 'control' ($block['control'].ToArray()) $childSha
  ReconcileObserved 'version' ($block['version'].ToArray()) $serverSha
  ReconcileObserved 'missing' ($block['missing'].ToArray()) $serverSha
  Emit 'M01_RUNTIME_QUALIFICATION' @{sha256=$serverSha;inertControl=$true;version=$true;missingModelRefused=$true;allModuleEventsReconciled=$true;noModel=$true;normalTrustUnchanged=$true;noRetainedBinary=$false;scope='hosted disposable no-model lifecycle, same-job assembly handoff'}

  # Fresh independent host identity and current-job custody; never reuse historical output digests.
  $handoff=@{schema=1;scope='STATIC_RUNTIME_NO_MODEL_SAME_JOB';source='2924a0e26b10f75e3f970443d5fca204cea4cae1';relative='build/bin/llama-server.exe';bytes=(Get-Item -LiteralPath $exe).Length;sha256=$serverSha;privateDlls=@();sourceNotices=10;toolNotices=$toolNotices.Count}
  [IO.File]::WriteAllText((Join-Path $root 'assembly-runtime-receipt.json'),($handoff|ConvertTo-Json -Depth 4),[Text.UTF8Encoding]::new($false))
  $handoffReady=$true
}finally{
  $stage='settlement'
  if($owned -match '^[0-9a-f]{64}$'){$null=Dock @('container','rm','-f',$owned)}
  $remainingIds=@((Dock @('container','ls','-aq','--no-trunc')) -split '\r?\n'|Where-Object {$_ -eq $owned -and $_ -match '^[0-9a-f]{64}$'})
  Require ($remainingIds.Count -eq 0) 'OWNED_CONTAINER_REMAINS'
  if($handoffReady){
    Require ((Test-Path -LiteralPath $exe -PathType Leaf) -and (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant() -ceq $serverSha) 'HANDOFF_IDENTITY'
    Emit 'M01_SETTLEMENT' @{remaining=$remainingIds.Count;ownedScratchRemoved=$false;retainedForSameJobConsumer=$true;noPull=$true;noArtifactUpload=$true}
  }else{
    if(Test-Path -LiteralPath $root){Remove-Item -LiteralPath $root -Recurse -Force}
    Require (!(Test-Path -LiteralPath $root)) 'SCRATCH_REMAINS'
    Emit 'M01_SETTLEMENT' @{remaining=$remainingIds.Count;ownedScratchRemoved=$true;noPull=$true;noArtifactUpload=$true}
  }
}
Write-Host 'M01_RUNTIME_SAME_JOB_HANDOFF_READY'
exit 0
