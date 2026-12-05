# Sends lines to the engraver over USB serial and prints everything it answers.
# Opens the port without toggling DTR/RTS, so the board is not reset.
#
#   .\siusti.ps1 -Port COM5 -Lines '$I','$Tilt/Show','?'
#   .\siusti.ps1 -Port COM5 -Listen 8          # only read (e.g. boot log after flashing)
param(
    [Parameter(Mandatory = $true)][string]$Port,
    [string[]]$Lines = @(),
    [int]$Listen = 0,
    [int]$Baud = 115200,
    [double]$Quiet = 0.7,
    [int]$MaxWait = 30
)

$sp = New-Object System.IO.Ports.SerialPort $Port, $Baud, 'None', 8, 'One'
$sp.NewLine = "`n"
$sp.DtrEnable = $false
$sp.RtsEnable = $false
$sp.Open()
try {
    if ($Listen -gt 0) {
        $end = (Get-Date).AddSeconds($Listen)
        while ((Get-Date) -lt $end) {
            Start-Sleep -Milliseconds 100
            $chunk = $sp.ReadExisting()
            if ($chunk) { Write-Output $chunk }
        }
    }
    Start-Sleep -Milliseconds 200
    [void]$sp.ReadExisting()
    foreach ($line in $Lines) {
        if ($line -eq '^X') { $sp.Write([string][char]0x18) } else { $sp.Write($line + "`n") }
        $deadline = (Get-Date).AddSeconds($Quiet)
        $limit = (Get-Date).AddSeconds($MaxWait)
        $buf = ''
        while ((Get-Date) -lt $deadline -and (Get-Date) -lt $limit) {
            Start-Sleep -Milliseconds 50
            $chunk = $sp.ReadExisting()
            if ($chunk) {
                $buf += $chunk
                if ($buf -match '(?m)^(ok|error:\d+)\s*$') { break }
                $deadline = (Get-Date).AddSeconds($Quiet)
            }
        }
        Write-Output ">>> $line"
        Write-Output $buf.TrimEnd()
    }
} finally {
    $sp.Close()
}
