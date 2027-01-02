# Dormant Package 03 read-only parity client; invoke only in an admitted
# isolated operation with an independently admitted and observed server.
# No generation, server launch/stop, tool calls, product or owner data.
param([Parameter(Mandatory=$true)][string]$ReferencePath,
      [Parameter(Mandatory=$true)][ValidateRange(1,2147483647)][int]$ExpectedServerPid)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$utf8=[Text.UTF8Encoding]::new($false,$true)
$ascii=[Text.Encoding]::ASCII
$sha=[Security.Cryptography.SHA256]::Create()
$sha1=[Security.Cryptography.SHA1]::Create()
$calls=0
$stage='reference'
function Need([bool]$ok,[string]$why){if(!$ok){throw $why}}
function Hex([byte[]]$b){return ([BitConverter]::ToString($b)).Replace('-','').ToLowerInvariant()}
function Hash([byte[]]$b){return (Hex ($sha.ComputeHash($b)))}
function Emit([string]$label,$value){Write-Host ($label+' '+($value|ConvertTo-Json -Compress -Depth 6))}
function IdHash([object[]]$ids){
    Need ($ids.Count -gt 0 -and $ids.Count -le 8192) 'TOKEN_ARRAY_BOUND'
    foreach($id in $ids){Need (($id -is [int] -or $id -is [long]) -and $id -ge 0 -and $id -lt 151936) 'TOKEN_ID'}
    return (Hash ($ascii.GetBytes('['+($ids -join ',')+']')))
}
function Post([string]$route,[byte[]]$body){
    Need ($route -in @('/apply-template','/tokenize','/v1/chat/completions/input_tokens')) 'ROUTE'
    Need ($body.Length -gt 0 -and $body.Length -le 65536) 'BODY_BOUND'
    $rows=@(& 'C:\Windows\System32\netstat.exe' '-ano' '-p' 'tcp')
    Need ($LASTEXITCODE -eq 0) 'NETSTAT_EXIT'
    $listeners=@($rows|Where-Object {$_ -match '^\s*TCP\s+\S+:17831\s+\S+\s+LISTENING\s+\d+\s*$'})
    Need ($listeners.Count -eq 1 -and $listeners[0] -match ('^\s*TCP\s+127\.0\.0\.1:17831\s+\S+\s+LISTENING\s+'+$ExpectedServerPid+'\s*$')) 'LISTENER_SCOPE'
    $req=[Net.HttpWebRequest]::Create('http://127.0.0.1:17831'+$route)
    $req.Method='POST';$req.ContentType='application/json; charset=utf-8'
    $req.Proxy=$null;$req.AllowAutoRedirect=$false;$req.KeepAlive=$false
    $req.Timeout=15000;$req.ReadWriteTimeout=15000;$req.ContentLength=$body.Length
    $script:calls++
    $res=$null;$src=$null;$sink=$null
    try{
        $stream=$req.GetRequestStream()
        try{$stream.Write($body,0,$body.Length)}finally{$stream.Dispose()}
        $res=$req.GetResponse()
        Need ([int]$res.StatusCode -eq 200) 'HTTP_STATUS'
        $src=$res.GetResponseStream();$sink=[IO.MemoryStream]::new();$buf=[byte[]]::new(4096)
        while(($n=$src.Read($buf,0,$buf.Length)) -gt 0){
            Need ($sink.Length+$n -le 65536) 'RESPONSE_BOUND'
            $sink.Write($buf,0,$n)
        }
        return ($utf8.GetString($sink.ToArray())|ConvertFrom-Json)
    }finally{
        if($null -ne $sink){$sink.Dispose()}
        if($null -ne $src){$src.Dispose()}
        if($null -ne $res){$res.Dispose()}
        $req.Abort()
    }
}
function Tokens([string]$content,[bool]$add,[bool]$parse){
    $body=$utf8.GetBytes((ConvertTo-Json -InputObject @{content=$content;add_special=$add;parse_special=$parse;with_pieces=$false} -Compress))
    $r=Post '/tokenize' $body
    $ids=@($r.tokens);$null=IdHash $ids
    return ,$ids
}
try{
    $raw=[IO.File]::ReadAllBytes($ReferencePath)
    Need ($raw.Length -gt 0 -and $raw.Length -le 65536) 'REFERENCE_SIZE'
    Need ((Hex ($sha1.ComputeHash([byte[]]($ascii.GetBytes('blob '+$raw.Length+[char]0)+$raw)))) -ceq 'a371ebe35689bb07eb618c6e754cd57add39d292') 'REFERENCE_BLOB'
    $f=$utf8.GetString($raw)|ConvertFrom-Json
    Need ($f.reference_run -eq 48067199520 -and $f.reference_job -eq 147480221772) 'REFERENCE_RUN'
    Need ($f.manifest.manifest_sha256 -ceq '555564284a87ec10e0537610910f60545e582cfa3717d593c3d7444dfc9b7687') 'MANIFEST'
    $expected=@('P03-S1-01','P03-S1-02','P03-S1-03','P03-S1-04','P03-S1-05','P03-S1-06','P03-S1-07','P03-BYTES-4096','P03-BYTES-4097')
    Need ((@($f.cases|ForEach-Object {$_.id}) -join '|') -ceq ($expected -join '|')) 'CASE_IDS'
    $bodies=@{}
    foreach($c in $f.cases){
        $b=[Convert]::FromBase64String($c.request_b64)
        Need ($b.Length -eq $c.request_bytes -and (Hash $b) -ceq $c.request_sha256) 'REQUEST_IDENTITY'
        $r=$utf8.GetString($b)|ConvertFrom-Json
        Need ($r.model -ceq 'pilotodin-qwen3-1.7b' -and $r.max_tokens -eq 128 -and $r.stream -eq $false -and $r.temperature -eq 0 -and $r.response_format.type -ceq 'json_schema') 'REQUEST_OPTIONS'
        Need (@($r.messages).Count -eq 2 -and $r.messages[0].role -ceq 'system' -and $r.messages[1].role -ceq 'user') 'MESSAGES'
        Need ($r.messages[1].content.Contains('<|im_start|>') -eq ($c.id -ceq 'P03-S1-05')) 'LITERAL_CASE'
        $bodies[$c.id]=$b
    }
    Need ($bodies['P03-BYTES-4096'].Length -eq 4096 -and $bodies['P03-BYTES-4097'].Length -eq 4097) 'REFERENCE_BOUNDARY'
    Need ((Hash ($utf8.GetBytes($f.special.text))) -ceq $f.special.utf8_sha256 -and (IdHash @($f.special.ids)) -ceq $f.special.ordered_ids_sha256) 'SPECIAL_REFERENCE'
    Emit 'M01_P03_REFERENCE_RECHECK' @{cases=9;hashes=$true;special=$true}
    $passed=0;$refused=0
    foreach($c in $f.cases){
        $stage=$c.id
        [byte[]]$body=$bodies[$c.id]
        $before=$calls
        if($body.Length -gt 4096){
            Need ($c.expected_disposition -ceq 'REQUEST_BYTE_LIMIT' -and $calls -eq $before) 'BOUNDARY_REFUSAL'
            Emit 'M01_P03_CASE' @{id=$c.id;requestSha=$c.request_sha256;disposition='QA_CLIENT_REQUEST_BYTE_LIMIT';httpCalls=0;inference=$false}
            $refused++;continue
        }
        $r=Post '/apply-template' $body
        Need ($r.prompt -is [string]) 'PROMPT_TYPE'
        $rendered=$utf8.GetBytes($r.prompt);$rh=Hash $rendered
        Need ($rendered.Length -eq $c.rendered_bytes -and $rh -ceq $c.rendered_sha256) 'RENDER_BYTES_DIVERGE'
        $ids=Tokens $r.prompt $false $true;$ih=IdHash $ids
        Need ($ids.Count -eq $c.prompt_tokens -and $ih -ceq $c.ordered_ids_sha256) 'ORDERED_IDS_DIVERGE'
        # Actual b12864 count route uses true,true, unlike reference false,true.
        $effective=Tokens $r.prompt $true $true;$eh=IdHash $effective
        $count=Post '/v1/chat/completions/input_tokens' $body
        Need (($count.input_tokens -is [int] -or $count.input_tokens -is [long]) -and $eh -ceq $ih -and $effective.Count -eq $ids.Count -and $count.input_tokens -eq $ids.Count) 'EFFECTIVE_TOKEN_PATH_DIVERGES'
        Need ($ids.Count -le 1920 -and $ids.Count+128 -le 2048) 'CONTEXT_BOUND'
        Emit 'M01_P03_CASE' @{id=$c.id;requestSha=$c.request_sha256;renderedBytes=$rendered.Length;renderedSha=$rh;orderedIdsSha=$ih;effectiveIdsSha=$eh;promptTokens=$ids.Count;inputTokenRoute=$count.input_tokens;httpCalls=($calls-$before);literalMarkerRenderOnly=($c.id -ceq 'P03-S1-05');inference=$false}
        $passed++
    }
    $stage='special_literal'
    $ids=Tokens $f.special.text $false $true
    Need ((IdHash $ids) -ceq $f.special.ordered_ids_sha256 -and $ids.Count -eq $f.special.tokens) 'SPECIAL_IDS_DIVERGE'
    $plain=Tokens $f.special.text $false $false
    Need (($plain -notcontains 151644) -and ($plain -notcontains 151645) -and ($ids -contains 151644) -and ($ids -contains 151645)) 'SPECIAL_LITERAL_NEGATIVE'
    Emit 'M01_P03_SPECIAL' @{parsedIdsSha=(IdHash $ids);plainIdsSha=(IdHash $plain);parsedTokens=$ids.Count;plainTokens=$plain.Count;noGeneration=$true}
    Need ($passed -eq 8 -and $refused -eq 1 -and $calls -eq 34) 'CASE_ACCOUNTING'
    Emit 'M01_P03_RENDER_PROBE_PASS' @{rendered=8;byteRefused=1;httpCalls=$calls;generation=$false;contextBoundary1920Verified=$false;productControllerRefusalVerified=$false;runtimeLifecycleOrRightsQualified=$false}
}catch{
    Emit 'M01_P03_RENDER_PROBE_FAIL' @{stage=$stage;httpCalls=$calls;errorType=$_.Exception.GetType().Name}
    throw
}finally{$sha.Dispose();$sha1.Dispose()}
