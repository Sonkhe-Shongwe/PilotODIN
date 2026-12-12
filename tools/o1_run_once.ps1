param([Parameter(Mandatory=$true)][string]$ExpectedHead)
# Completed replacement disarmed; issued source at ef49933eda040b6834f96836938736b82a630b3c.
$message = 'O1_COMPLETED_DISARMED_NO_REPLAY'
Write-Host $message
$message | Set-Clipboard
