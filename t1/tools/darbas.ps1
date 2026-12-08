# Streams a G-code file to the engraver line by line (waits for ok after each line)
# and prints every message the engraver sends, with time stamps, until the job ends.
# Over USB (-Port, without toggling DTR/RTS, so the board is not reset) or over Wi-Fi (-Address, telnet 23).
#
#   .\darbas.ps1 -Port COM10 -File ..\..\..\HanboostT1Pro\testai\13-a6-remelis.nc -HomeFirst
#   .\darbas.ps1 -Address tinylaser.local -File ...
param(
    [string]$Port,
    [string]$Address,
    [Parameter(Mandatory = $true)][string]$File,
    [switch]$HomeFirst,
    [int]$Baud = 115200,
    [int]$MaxSeconds = 600
)

$lines = Get-Content $File | ForEach-Object { ($_ -replace ';.*$', '').Trim() } | Where-Object { $_ }
if ($HomeFirst) { $lines = @('$H') + $lines }

if (-not $Port -and -not $Address) { throw 'Give -Port (USB) or -Address (Wi-Fi)' }
$enc = [Text.Encoding]::ASCII
if ($Address) {
    $client = New-Object System.Net.Sockets.TcpClient
    $client.Connect($Address, 23)
    $net = $client.GetStream()
    $rx = New-Object byte[] 4096
} else {
    $sp = New-Object System.IO.Ports.SerialPort $Port, $Baud, 'None', 8, 'One'
    $sp.DtrEnable = $false
    $sp.RtsEnable = $false
    $sp.Open()
}

function Read-Raw {
    if ($Address) {
        $text = ''
        while ($net.DataAvailable) { $n = $net.Read($rx, 0, $rx.Length); $text += $enc.GetString($rx, 0, $n) }
        return $text
    }
    return $sp.ReadExisting()
}

function Write-Raw([string]$text) {
    if ($Address) { $b = $enc.GetBytes($text); $net.Write($b, 0, $b.Length) } else { $sp.Write($text) }
}
$t0 = Get-Date
$buf = ''
$script:stop = $false

function Read-Lines {
    $script:buf += Read-Raw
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
    [void](Read-Raw)
    foreach ($line in $lines) {
        Write-Stamped ">>> $line"
        Write-Raw ($line + "`n")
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
        Write-Raw '?'
        Start-Sleep -Milliseconds 300
        $state = ''
        foreach ($r in Read-Lines) {
            if ($r -match '^<([A-Za-z]+)') { $state = $Matches[1]; $last = $r }
            elseif ($r -and $r -ne 'ok') { Write-Stamped $r }
        }
        if ($state -in 'Idle', 'Alarm') { Write-Stamped $last; break }
    }
} finally {
    if ($Address) { $client.Close() } else { $sp.Close() }
}
