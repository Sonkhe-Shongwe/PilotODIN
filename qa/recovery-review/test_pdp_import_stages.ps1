param([Parameter(Mandatory=$true)][string]$SmokePath)
$ErrorActionPreference='Stop'
if($env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:GITHUB_REPOSITORY -cne 'Sonkhe-Shongwe/PilotODIN' -or $env:GITHUB_REF -cne 'refs/heads/qa/standing-hosted-engineering' -or $env:GITHUB_RUN_ATTEMPT -cne '1'){throw 'PDP_TEST_SCOPE'}
$tokens=$null;$errors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile($SmokePath,[ref]$tokens,[ref]$errors)
if($errors.Count){throw 'PDP_TEST_SMOKE_PARSE'}
foreach($name in @('Invoke-PdpImportStages','Get-PdpDiagnosticRow')){
 $defs=@($ast.FindAll({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -ceq $name},$true))
 if($defs.Count -ne 1){throw 'PDP_TEST_AST_FUNCTION'}
 . ([scriptblock]::Create($defs[0].Extent.Text))
}
function Test-PdpDialogDismissed([IntPtr]$DialogHandle){if($DialogHandle.ToInt64() -ne 7){throw 'MOCK_HANDLE'};return ($script:failure -cne 'dialog')}
function Wait-For([scriptblock]$Check,[int]$Seconds,[string]$Why){
 $script:seen.Add('dialog')
 if($Seconds -ne 35 -or $Why -cne 'PDP_IMPORT_DIALOG_NOT_DISMISSED'){throw 'MOCK_DIALOG_CONTRACT'}
 if(!(& $Check)){throw $Why}
 return $true
}
function Await-Control([string]$Name,[string]$Type,[int]$Seconds,[string]$Why){
 if($Name -ceq 'Analyse dataset'){
   $script:seen.Add('available')
   if($Type -cne 'ControlType.Button' -or $Seconds -ne 35 -or $Why -cne 'PDP_ANALYSE_ENABLED_NOT_OBSERVED'){throw 'MOCK_AVAILABLE_CONTRACT'}
   if($script:failure -ceq 'available'){throw $Why}
 }elseif($Name -ceq 'ACTIVE PROJECT'){
   $script:seen.Add('active')
   if($Type -cne '' -or $Seconds -ne 90 -or $Why -cne 'PDP_ACTIVE_PROJECT_NOT_OBSERVED'){throw 'MOCK_ACTIVE_CONTRACT'}
   if($script:failure -ceq 'active'){throw $Why}
 }elseif($Name -ceq 'rapid_synthetic_revenue.csv'){
   $script:seen.Add('filename')
   if($Type -cne '' -or $Seconds -ne 35 -or $Why -cne 'PDP_IMPORT_FILENAME_NOT_OBSERVED'){throw 'MOCK_FILENAME_CONTRACT'}
   if($script:failure -ceq 'filename'){throw $Why}
 }else{throw 'MOCK_UNEXPECTED_TARGET'}
 return $true
}
function Click-Ordinary([string]$Name){
 $script:seen.Add('click')
 if($Name -cne 'Analyse dataset'){throw 'MOCK_CLICK_CONTRACT'}
 if($script:failure -ceq 'click'){throw 'MOCK_CLICK_FAILED'}
}
$cases=@(
 @{fail='dialog';stage='import-dialog-dismissal';error='PDP_IMPORT_DIALOG_NOT_DISMISSED';seen='dialog'},
 @{fail='available';stage='analyse-available';error='PDP_ANALYSE_ENABLED_NOT_OBSERVED';seen='dialog,available'},
 @{fail='click';stage='analyse-click';error='MOCK_CLICK_FAILED';seen='dialog,available,click'},
 @{fail='active';stage='import-active-project';error='PDP_ACTIVE_PROJECT_NOT_OBSERVED';seen='dialog,available,click,active'},
 @{fail='filename';stage='import-filename';error='PDP_IMPORT_FILENAME_NOT_OBSERVED';seen='dialog,available,click,active,filename'},
 @{fail='none';stage='import-filename';error='';seen='dialog,available,click,active,filename'}
)
foreach($case in $cases){
 $script:failure=$case.fail;$script:seen=[Collections.Generic.List[string]]::new();$script:stage='unset';$actual=''
 try{Invoke-PdpImportStages ([IntPtr]7)}catch{$actual=$_.Exception.Message}
 if($actual -cne $case.error -or $script:stage -cne $case.stage -or ($script:seen -join ',') -cne $case.seen){throw ('PDP_TEST_STAGE_'+$case.fail)}
 Write-Output ('PDP_IMPORT_STAGE_CONTROL_PASS '+$case.fail)
}
$owned=@{7=$true}
function Mock-Current([string]$Name,[int]$ProcessId=7,[bool]$Enabled=$true,[bool]$Offscreen=$false,[string]$Type='ControlType.Text'){
 [pscustomobject]@{Name=$Name;ProcessId=$ProcessId;IsEnabled=$Enabled;IsOffscreen=$Offscreen;ControlType=[pscustomobject]@{ProgrammaticName=$Type};AutomationId='SENSITIVE';ClassName='SENSITIVE'}
}
$row=Get-PdpDiagnosticRow (Mock-Current '24 records · 4 fields · rapid_synthetic_revenue.csv') $owned
if(!$row -or $row.Count -ne 4 -or $row.name -cne '24 records · 4 fields · rapid_synthetic_revenue.csv'){throw 'PDP_TEST_PROFILE_ALLOWLIST'}
$row=Get-PdpDiagnosticRow (Mock-Current 'Analyse dataset' 7 $false $true 'ControlType.Button') $owned
if(!$row -or $row.enabled -or !$row.offscreen -or $row.type -cne 'ControlType.Button'){throw 'PDP_TEST_STATE'}
if((Get-PdpDiagnosticRow (Mock-Current 'Analyse dataset' 8) $owned) -or (Get-PdpDiagnosticRow (Mock-Current 'private text') $owned) -or (Get-PdpDiagnosticRow (Mock-Current '3 records · 2 fields · rapid_synthetic_revenue.csv') $owned)){throw 'PDP_TEST_REFUSAL'}
$row=Get-PdpDiagnosticRow (Mock-Current 'Analyse dataset' 7 $true $false 'private type') $owned
if($row.type -cne 'OTHER' -or ($row|ConvertTo-Json -Compress) -match 'SENSITIVE|private'){throw 'PDP_TEST_TYPE_REDACTION'}
# Assert actual source orders independent endpoint capture before profile and Quality.
$body=$ast.Extent.Text
$ordered=@('Invoke-PdpImportStages $dialogHandle',('$pair=Capture-Endpoint '+[char]39+'--endpoint-pair'+[char]39),'RAPID_SMOKE_PDP_NATIVE_IMPORT_ENDPOINTS_PASS rows=24 columns=4','PDP_IMPORT_PROFILE_NOT_OBSERVED',('$stage='+[char]39+'quality-v0'+[char]39))
$last=-1
foreach($fragment in $ordered){
  $pos=$body.IndexOf($fragment,[StringComparison]::Ordinal)
  if($pos -le $last){throw 'PDP_TEST_INDEPENDENT_ENDPOINT_ORDER'}
  $last=$pos
}
Write-Output 'PDP_IMPORT_ENDPOINT_ORDER_CONTROL_PASS'
Write-Output 'PDP_IMPORT_AFFECTED_CONTROLS_PASS'
