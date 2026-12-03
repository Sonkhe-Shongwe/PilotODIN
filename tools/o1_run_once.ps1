param([Parameter(Mandatory=$true)][string]$ExpectedHead)
# Disarmed O1 launcher. Historical exact launcher at 6fc3fe4f84c532bf040ad44b64a4f23baffc7be0.
$message = 'O1_PREFLIGHT_STOP_DISARMED_NO_REPLAY'
Write-Host $message
$message | Set-Clipboard
