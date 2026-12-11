param([Parameter(Mandatory=$true)][string]$Smoke)
$ErrorActionPreference='Stop'
if($env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:GITHUB_REPOSITORY -cne 'Sonkhe-Shongwe/PilotODIN' -or $env:GITHUB_REF -cne 'refs/heads/qa/standing-hosted-engineering' -or $env:GITHUB_RUN_ID -cnotmatch '^[0-9]+$'){throw 'POSITIVE_GATE_HOST'}
$tokens=$null;$errors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile($Smoke,[ref]$tokens,[ref]$errors)
if($errors.Count -ne 0){throw 'POSITIVE_GATE_SMOKE_SYNTAX'}
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$AE=[System.Windows.Automation.AutomationElement]
$Scope=[System.Windows.Automation.TreeScope]::Descendants
$Root=$AE::RootElement
$native=@($ast.FindAll({param($n) $n -is [System.Management.Automation.Language.CommandAst] -and $n.Extent.Text.StartsWith('Add-Type -TypeDefinition @')},$true))
if($native.Count -ne 1){throw 'POSITIVE_GATE_INTEROP_IDENTITY'}
& ([scriptblock]::Create($native[0].Extent.Text))
foreach($name in @('Wait-For','Find-OwnedDialog','Get-OwnedNativeHandle','Find-NativeButton','Invoke-NativeButton','Click-SaveControl','Submit-PositiveSave')){
 $fn=@($ast.FindAll({param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -ceq $name},$true))
 if($fn.Count -ne 1){throw 'POSITIVE_GATE_HELPER_IDENTITY'}
 . ([scriptblock]::Create($fn[0].Extent.Text))
}
$scratch=Join-Path $env:RUNNER_TEMP ('rapid-positive-save-'+$env:GITHUB_RUN_ID)
if(Test-Path -LiteralPath $scratch){throw 'POSITIVE_GATE_SCRATCH_EXISTS'}
New-Item -ItemType Directory -Path $scratch|Out-Null
$hostScript=Join-Path $scratch 'fixture.ps1'
$childSource=@'
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$dir=$PSScriptRoot
$destination=Join-Path $dir 'rapid_positive.csv'
$utf8=[Text.UTF8Encoding]::new($false)
[Windows.Forms.Application]::EnableVisualStyles()
$form=New-Object Windows.Forms.Form
$form.Text='PilotODIN synthetic Save fixture'
$form.Width=600
$form.Height=360
$form.StartPosition='CenterScreen'
$form.Add_Shown({
 try{
  [IO.File]::WriteAllText((Join-Path $dir 'window.txt'),$form.Handle.ToInt64().ToString(),$utf8)
  $save=New-Object Windows.Forms.SaveFileDialog
  try{
   $save.Title='Save PilotODIN cleaned dataset (new file only)'
   $save.InitialDirectory=$dir
   $save.FileName='rapid_default.csv'
   $save.Filter='CSV dataset (*.csv)|*.csv'
   $save.AutoUpgradeEnabled=$true
   $save.OverwritePrompt=$true
   $result=$save.ShowDialog($form)
   if($result -ne [Windows.Forms.DialogResult]::OK){
    [IO.File]::WriteAllText((Join-Path $dir 'result.txt'),'CANCELLED',$utf8)
    return
   }
   $returned=[IO.Path]::GetFullPath($save.FileName)
   $comparison=[StringComparison]::OrdinalIgnoreCase
   $kind='OTHER_PATH'
   if([string]::Equals($returned,$destination,$comparison)){$kind='EXPECTED_PATH'}
   elseif([string]::Equals($returned,(Join-Path $dir 'rapid_default.csv'),$comparison)){$kind='UNCHANGED_DEFAULT'}
   elseif([string]::Equals([IO.Path]::GetFileName($returned),'rapid_positive.csv',$comparison)){$kind='EXPECTED_NAME_OTHER_DIRECTORY'}
   elseif([string]::Equals([IO.Path]::GetFileName($returned),'rapid_default.csv',$comparison)){$kind='DEFAULT_NAME_OTHER_DIRECTORY'}
   elseif([string]::Equals([IO.Path]::GetDirectoryName($returned),$dir,$comparison)){$kind='OTHER_NAME_SAME_DIRECTORY'}
   [IO.File]::WriteAllText((Join-Path $dir 'returned-class.txt'),$kind,$utf8)
   if($kind -cne 'EXPECTED_PATH'){
    [IO.File]::WriteAllText((Join-Path $dir 'result.txt'),'RETURNED_PATH_MISMATCH',$utf8)
    return
   }
   [IO.File]::WriteAllText((Join-Path $dir 'result.txt'),'ACCEPTED_EXPECTED_PATH',$utf8)
   $payload=[Text.Encoding]::ASCII.GetBytes(('Region,Revenue'+[char]10+'North,20'+[char]10))
   $stream=[IO.File]::Open($destination,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
   try{$stream.Write($payload,0,$payload.Length);$stream.Flush($true)}finally{$stream.Dispose()}
   [IO.File]::WriteAllText((Join-Path $dir 'published.txt'),'PUBLISHED',$utf8)
  }finally{$save.Dispose()}
 }catch{
  [IO.File]::WriteAllText((Join-Path $dir 'host-failure.txt'),'FIXTURE_HOST_FAILURE',$utf8)
 }finally{$form.Close()}
})
try{[Windows.Forms.Application]::Run($form)}finally{$form.Dispose()}
'@
[IO.File]::WriteAllText($hostScript,$childSource,[Text.UTF8Encoding]::new($false))
$ps=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
if(!(Test-Path -LiteralPath $ps -PathType Leaf)){throw 'POSITIVE_GATE_POWERSHELL'}
$child=$null;$window=$null;$stage='launch';$title='Save PilotODIN cleaned dataset (new file only)'
try{
 $child=Start-Process -FilePath $ps -ArgumentList ('-NoProfile -STA -File "'+$hostScript+'"') -WorkingDirectory $scratch -PassThru
 $handle=Wait-For {
  $child.Refresh()
  if($child.HasExited){throw 'POSITIVE_GATE_EARLY_EXIT'}
  $f=Join-Path $scratch 'window.txt'
  if(Test-Path -LiteralPath $f){
   $raw=[IO.File]::ReadAllText($f)
   if($raw -match '^[0-9]+$'){
    $h=[IntPtr]([long]$raw)
    if([RapidNative]::IsWindow($h) -and [RapidNative]::Pid($h) -eq $child.Id -and [RapidNative]::GetAncestor($h,2) -eq $h -and [RapidNative]::IsWindowVisible($h)){$h}
   }
  }
 } 20 'POSITIVE_GATE_WINDOW'
 $window=$AE::FromHandle($handle)
 $stage='owned_dialog'
 $dialog=Wait-For {Find-OwnedDialog $window $child $title} 20 'POSITIVE_GATE_DIALOG'
 $stage='input'
 $dest=Join-Path $scratch 'rapid_positive.csv'
 Submit-PositiveSave $dialog $child $dest
 $stage='return'
 if(!$child.WaitForExit(20000) -or $child.ExitCode -ne 0){throw 'POSITIVE_GATE_CLOSE'}
 $result=[IO.File]::ReadAllText((Join-Path $scratch 'result.txt'))
 $kind=if(Test-Path -LiteralPath (Join-Path $scratch 'returned-class.txt')){[IO.File]::ReadAllText((Join-Path $scratch 'returned-class.txt'))}else{'UNOBSERVED'}
 if($kind -cin @('EXPECTED_PATH','UNCHANGED_DEFAULT','EXPECTED_NAME_OTHER_DIRECTORY','DEFAULT_NAME_OTHER_DIRECTORY','OTHER_NAME_SAME_DIRECTORY','OTHER_PATH','UNOBSERVED')){Write-Output ('RAPID_POSITIVE_GATE_RETURN '+$kind)}
 if($result -cne 'ACCEPTED_EXPECTED_PATH' -or $kind -cne 'EXPECTED_PATH'){throw 'POSITIVE_GATE_PATH'}
 $stage='bytes'
 $expected=[Text.Encoding]::ASCII.GetBytes(('Region,Revenue'+[char]10+'North,20'+[char]10))
 if(!(Test-Path -LiteralPath $dest -PathType Leaf) -or (Test-Path -LiteralPath (Join-Path $scratch 'rapid_default.csv'))){throw 'POSITIVE_GATE_DESTINATION'}
 if([Convert]::ToBase64String([IO.File]::ReadAllBytes($dest)) -cne [Convert]::ToBase64String($expected)){throw 'POSITIVE_GATE_BYTES'}
 Write-Output 'RAPID_POSITIVE_SAVE_GATE_PASS exact_product_helpers=true exact_return=true independent_bytes=true child_exited=true'
}catch{
 $codes=@('POSITIVE_GATE_EARLY_EXIT','POSITIVE_GATE_WINDOW','POSITIVE_GATE_DIALOG','POSITIVE_GATE_CLOSE','POSITIVE_GATE_PATH','POSITIVE_GATE_DESTINATION','POSITIVE_GATE_BYTES','SAVE_DIALOG_SCOPE','SAVE_CONTROL_INVISIBLE','SAVE_DIALOG_FOREGROUND','SAVE_CONTROL_HIT','SAVE_CURSOR','SAVE_FILENAME_NOT_UNIQUE','EXPORT_DESTINATION_EXISTS','SAVE_KEYBOARD_FOCUS_OR_INPUT','SAVE_FILENAME_READBACK','NATIVE_CONTROL_OWNERSHIP','NATIVE_BUTTON_NOT_UNIQUE','AMBIGUOUS_OWNED_DIALOG','AMBIGUOUS_TOPLEVEL_DIALOG')
 $reason=if($_.Exception.Message -cin $codes){$_.Exception.Message}else{'UNCLASSIFIED'}
 Write-Output ('RAPID_POSITIVE_SAVE_GATE_FAIL stage='+$stage+' reason='+$reason+' type='+$_.Exception.GetType().Name)
 throw 'POSITIVE_SAVE_GATE_FAILED'
}finally{
 if($child -and !$child.HasExited -and $window){
  try{$pending=Find-OwnedDialog $window $child $title;if($pending){Invoke-NativeButton $pending $child 'Cancel'};[void]$child.WaitForExit(10000)}catch{}
 }
}
