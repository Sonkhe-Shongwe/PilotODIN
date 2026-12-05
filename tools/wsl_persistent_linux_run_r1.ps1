param([Parameter(Mandatory=$true)][string]$ExpectedHead)
# Consumed R1 invocation. Historical exact wrapper retained at e86dec4f0f6b52103dea71651467130fe266089d.
$message = 'R1_CONSUMED_NO_REPLAY'
Write-Host $message
$message | Set-Clipboard
