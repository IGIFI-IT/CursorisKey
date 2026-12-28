# Ask Windows Defender to scan the built executable, and say what it found.
#
# Prints one JSON object: {defender, scan_exit, threats, note}.

$ErrorActionPreference = "Continue"

$result = [ordered]@{
    defender  = $false
    scan_exit = $null
    threats   = @()
    note      = ""
}

$exe = $args[0]
$mp = Join-Path $env:ProgramFiles "Windows Defender\MpCmdRun.exe"
if (-not (Test-Path $mp)) {
    $result.note = "MpCmdRun.exe is not on this machine"
    $result | ConvertTo-Json -Compress
    exit 0
}
$result.defender = $true

# A quick look at what Defender already knows about, then a scan of this file.
try {
    $prefs = Get-MpPreference -ErrorAction Stop
    $result.note = "real-time monitoring: $(-not $prefs.DisableRealtimeMonitoring)"
} catch {
    $result.note = "could not read Defender preferences: $($_.Exception.Message)"
}

$out = & $mp -Scan -ScanType 3 -File $exe -DisableRemediation 2>&1 | Out-String
$result.scan_exit = $LASTEXITCODE

try {
    $detections = Get-MpThreatDetection -ErrorAction Stop |
        Where-Object { $_.Resources -match [regex]::Escape((Split-Path $exe -Leaf)) }
    foreach ($d in $detections) { $result.threats += $d.ThreatID }
} catch {
    # No detection history at all is the normal, clean answer.
}

$result | Add-Member -NotePropertyName scan_output -NotePropertyValue ($out.Trim() -split "`n" | Select-Object -Last 6)
$result | ConvertTo-Json -Compress
