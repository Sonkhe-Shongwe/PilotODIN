param([Parameter(Mandatory=$true)][int]$ExpectedServerPid,[Parameter(Mandatory=$true)][string]$RuntimeSha)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$bridge='C:\m01\p03-bridge'
$utf8=[Text.UTF8Encoding]::new($false,$true);$sha=[Security.Cryptography.SHA256]::Create()
function Need([bool]$ok,[string]$why){if(!$ok){throw $why}}
function Hash([byte[]]$b){return ([BitConverter]::ToString($sha.ComputeHash($b))).Replace('-','').ToLowerInvariant()}
function WriteAtomic([string]$name,$v){
 $p=Join-Path $bridge $name;$tmp=$p+'.tmp'
 Need (!(Test-Path -LiteralPath $p) -and !(Test-Path -LiteralPath $tmp)) 'BRIDGE_REPLAY'
 [IO.File]::WriteAllText($tmp,($v|ConvertTo-Json -Compress -Depth 8),$utf8);[IO.File]::Move($tmp,$p)
}
function Owned {
 $rows=@(& 'C:\Windows\System32\netstat.exe' '-ano' '-p' 'tcp')
 Need ($LASTEXITCODE -eq 0) 'NETSTAT_EXIT'
 $listeners=@($rows|Where-Object {$_ -match '^\s*TCP\s+\S+:17831\s+\S+\s+LISTENING\s+\d+\s*$'})
 Need ($listeners.Count -eq 1 -and $listeners[0] -match ('^\s*TCP\s+127\.0\.0\.1:17831\s+\S+\s+LISTENING\s+'+$ExpectedServerPid+'\s*$')) 'BRIDGE_LISTENER_SCOPE'
 $p=Get-Process -Id $ExpectedServerPid -ErrorAction Stop
 Need ($p.Path -ieq 'C:\m01\runtime-only\llama-server.exe') 'BRIDGE_PROCESS_IDENTITY';return $p
}
Add-Type -AssemblyName System.Net.Http
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class P03Memory {
 [StructLayout(LayoutKind.Sequential)]
 struct MEM { public uint length, load; public ulong total, available, totalPage, availablePage, totalVirtual, availableVirtual, extended; }
 [DllImport("kernel32.dll", SetLastError=true)] static extern bool GlobalMemoryStatusEx(ref MEM m);
 public static ulong Available() { MEM m=new MEM(); m.length=(uint)Marshal.SizeOf(typeof(MEM)); if(!GlobalMemoryStatusEx(ref m)) throw new InvalidOperationException("MEMORY_UNOBSERVED"); return m.available; }
}
'@
$h=[Net.Http.HttpClientHandler]::new();$h.AllowAutoRedirect=$false;$h.UseProxy=$false;$h.UseCookies=$false
$client=[Net.Http.HttpClient]::new($h);$client.Timeout=[TimeSpan]::FromSeconds(60);$client.MaxResponseContentBufferSize=262144
$monitor=[Net.Http.HttpClient]::new($h,$false);$monitor.Timeout=[TimeSpan]::FromMilliseconds(1200);$monitor.MaxResponseContentBufferSize=262144
function SampleSlot([int]$call,[string]$when,[long]$elapsed){
 $p=Get-Process -Id $ExpectedServerPid -ErrorAction Stop
 $row=@{call=$call;when=$when;elapsedMs=$elapsed;cpuSeconds=$p.CPU;workingSet=$p.WorkingSet64;privateBytes=$p.PrivateMemorySize64;availablePhysicalBytes=[P03Memory]::Available();slotObserved=$false}
 $res=$null
 try{
  $res=$monitor.GetAsync('http://127.0.0.1:17831/slots').GetAwaiter().GetResult()
  $row.http=[int]$res.StatusCode
  if($row.http -eq 200){
   $data=@($utf8.GetString($res.Content.ReadAsByteArrayAsync().GetAwaiter().GetResult())|ConvertFrom-Json)
   if($data.Count -eq 1 -and $data[0].id -eq 0 -and $data[0].n_ctx -eq 2048){
    $s=$data[0];$row.slotObserved=$true;$row.processing=[bool]$s.is_processing
    foreach($k in @('id_task','n_prompt_tokens','n_prompt_tokens_processed','n_prompt_tokens_cache')){if($null -ne $s.PSObject.Properties[$k]){$row[$k]=[int]$s.$k}}
    if($null -ne $s.PSObject.Properties['next_token']){$nt=@($s.next_token);if($nt.Count -eq 1 -and $null -ne $nt[0].PSObject.Properties['n_decoded']){$row.decoded=[int]$nt[0].n_decoded}}
   }
  }
 }catch{$row.errorType=$_.Exception.GetType().Name}
 finally{if($null -ne $res){$res.Dispose()}}
 Write-Host ('M01_P03_VECTOR_SLOT '+($row|ConvertTo-Json -Compress))
 return ($row.slotObserved -and !$row.processing)
}
$seq=0;$gen=0;$clock=[Diagnostics.Stopwatch]::StartNew();$idle=[Diagnostics.Stopwatch]::StartNew()
try{
 $null=Owned
 WriteAtomic 'ready.json' @{runtimeSha=$RuntimeSha;context=2048;slots=1;pid=$ExpectedServerPid}
 while($clock.Elapsed.TotalSeconds -lt 1220){
  $done=Join-Path $bridge 'done.json'
  if(Test-Path -LiteralPath $done -PathType Leaf){
   $v=Get-Content -LiteralPath $done -Raw|ConvertFrom-Json
   Need ($v.seq -eq $seq -and $v.generationCalls -eq $gen) 'BRIDGE_FINAL_ACCOUNTING'
   Write-Host ('M01_P03_BRIDGE_COMPLETE '+(@{calls=$seq;generationCalls=$gen;hostComplete=$v.complete;grammarValid=$v.grammarValid}|ConvertTo-Json -Compress))
   if(!$v.complete){exit 1};exit 0
  }
  $next=$seq+1;$p=Join-Path $bridge ('req-{0:D3}.json' -f $next)
  if(!(Test-Path -LiteralPath $p -PathType Leaf)){Need ($idle.Elapsed.TotalSeconds -lt 100) 'BRIDGE_HOST_IDLE';Start-Sleep -Milliseconds 50;continue}
  Need ($next -le 5 -and (Get-Item -LiteralPath $p).Length -le 100000) 'BRIDGE_REQUEST_BOUND'
  $v=Get-Content -LiteralPath $p -Raw|ConvertFrom-Json
  Need ($v.seq -eq $next -and $v.route -cin @('/apply-template','/tokenize','/v1/chat/completions/input_tokens','/v1/chat/completions')) 'BRIDGE_ROUTE'
  [byte[]]$body=[Convert]::FromBase64String($v.body)
  Need ($body.Length -gt 0 -and $body.Length -le 65536 -and (Hash $body) -ceq $v.sha) 'BRIDGE_REQUEST_HASH'
  if($v.route -ceq '/v1/chat/completions'){
   $obj=$utf8.GetString($body)|ConvertFrom-Json
   Need ($gen -lt 1 -and $obj.model -ceq 'pilotodin-qwen3-1.7b' -and $obj.stream -eq $false -and $obj.temperature -eq 0 -and $obj.max_tokens -eq 128 -and $clock.Elapsed.TotalSeconds+90 -lt 1220) 'BRIDGE_GENERATION_LIMIT'
   Need ([P03Memory]::Available() -ge 2147483648) 'BRIDGE_MEMORY_FLOOR'
   $gen++
  }
  $null=Owned;$seq=$next;$status=0;$raw=[byte[]]::new(0);$sw=[Diagnostics.Stopwatch]::StartNew();$phase='buffered_response';$idleAfter=$false;$isGen=$v.route -ceq '/v1/chat/completions'
  $content=[Net.Http.ByteArrayContent]::new($body);$content.Headers.ContentType=[Net.Http.Headers.MediaTypeHeaderValue]::new('application/json')
  $response=$null
  try{
   if($isGen){
    Need (SampleSlot $gen 'before' 0) 'BRIDGE_SLOT_NOT_IDLE'
    $sw.Restart()
    Write-Host ('M01_P03_VECTOR_START '+(@{call=$gen;sha=$v.sha;timeoutSeconds=60;stream=$false}|ConvertTo-Json -Compress))
   }
   $pending=$client.PostAsync(('http://127.0.0.1:17831'+$v.route),$content)
   if($isGen){
    $nextSample=5000
    while(!$pending.IsCompleted -and $sw.ElapsedMilliseconds -lt 60000){
     if($sw.ElapsedMilliseconds -ge $nextSample){$null=SampleSlot $gen 'during' $sw.ElapsedMilliseconds;$nextSample+=5000}
     Start-Sleep -Milliseconds 100
    }
   }
   $response=$pending.GetAwaiter().GetResult()
   $phase='read_buffer'
   $status=[int]$response.StatusCode;$raw=$response.Content.ReadAsByteArrayAsync().GetAwaiter().GetResult()
   Need ($raw.Length -le 262144) 'BRIDGE_RESPONSE_BOUND'
  }catch [System.Threading.Tasks.TaskCanceledException]{$status=0;$phase='canceled_'+$phase}
  finally{if($null -ne $response){$response.Dispose()};$content.Dispose()}
  $callSeconds=$sw.Elapsed.TotalSeconds
  if($isGen){$idleAfter=SampleSlot $gen 'after' $sw.ElapsedMilliseconds}
  $proc=Owned
  $available=[P03Memory]::Available()
  WriteAtomic ('res-{0:D3}.json' -f $seq) @{seq=$seq;sha=$v.sha;status=$status;body=[Convert]::ToBase64String($raw);responseSha=(Hash $raw);seconds=$callSeconds;phase=$phase;idleAfter=$idleAfter;memory=@{workingSet=$proc.WorkingSet64;privateBytes=$proc.PrivateMemorySize64;peakWorkingSet=$proc.PeakWorkingSet64;cpuSeconds=$proc.CPU;availablePhysicalBytes=$available}}
  $idle.Restart()
 }
 throw 'BRIDGE_DEADLINE'
}finally{$monitor.Dispose();$client.Dispose();$h.Dispose();$sha.Dispose()}
