param([Parameter(Mandatory=$true)][string]$ExpectedHead)
# Consumed O2 A/B; historical issued source at a1698ee2afcb80ea3272cce7e0382fd9773062ea.
$message = 'O2_AB_CONSUMED_DISARMED_NO_REPLAY'
Write-Host $message
$message | Set-Clipboard
