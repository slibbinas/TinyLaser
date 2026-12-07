# Streams a G-code file to the engraver line by line (waits for ok after each line)
# and prints every message the engraver sends, with time stamps, until the job ends.
# Opens the port without toggling DTR/RTS, so the board is not reset.
#
#   .\darbas.ps1 -Port COM10 -File ..\..\..\HanboostT1Pro\testai\13-a6-remelis.nc -HomeFirst
param(
    [Parameter(Mandatory = $true)][string]$Port,
    [Parameter(Mandatory = $true)][string]$File,
    [switch]$HomeFirst,
    [int]$Baud = 115200,
    [int]$MaxSeconds = 600
)

$lines = Get-Content $File | ForEach-Object { ($_ -replace ';.*$', '').Trim() } | Where-Object { $_ }
if ($HomeFirst) { $lines = @('$H') + $lines }

$sp = New-Object System.IO.Ports.SerialPort $Port, $Baud, 'None', 8, 'One'
$sp.DtrEnable = $false
$sp.RtsEnable = $false
$sp.Open()
$t0 = Get-Date
$buf = ''
$script:stop = $false

function Read-Lines {
    $script:buf += $sp.ReadExisting()
    $out = @()
    while ($script:buf -match "^(.*?)\r?\n") {
        $out += $Matches[1].TrimEnd()
        $script:buf = $script:buf.Substring($Matches[0].Length)
    }
    return $out
}

function Write-Stamped([string]$text) {
    Write-Output ('{0,6:N1}s  {1}' -f ((Get-Date) - $t0).TotalSeconds, $text)
}

try {
    Start-Sleep -Milliseconds 200
    [void]$sp.ReadExisting()
    foreach ($line in $lines) {
        Write-Stamped ">>> $line"
        $sp.Write($line + "`n")
        $answered = $false
        while (-not $answered) {
            if (((Get-Date) - $t0).TotalSeconds -gt $MaxSeconds) { throw "timeout" }
            Start-Sleep -Milliseconds 20
            foreach ($r in Read-Lines) {
                if ($r -eq 'ok') { $answered = $true }
                elseif ($r -match '^error:') { Write-Stamped $r; $answered = $true }
                elseif ($r) { Write-Stamped $r; if ($r -match '^ALARM:') { $script:stop = $true; $answered = $true } }
            }
        }
        if ($script:stop) { Write-Stamped 'stopped: alarm'; break }
    }
    # wait until the planner is empty
    while (((Get-Date) - $t0).TotalSeconds -lt $MaxSeconds) {
        $sp.Write('?')
        Start-Sleep -Milliseconds 300
        $state = ''
        foreach ($r in Read-Lines) {
            if ($r -match '^<([A-Za-z]+)') { $state = $Matches[1]; $last = $r }
            elseif ($r -and $r -ne 'ok') { Write-Stamped $r }
        }
        if ($state -in 'Idle', 'Alarm') { Write-Stamped $last; break }
    }
} finally {
    $sp.Close()
}
