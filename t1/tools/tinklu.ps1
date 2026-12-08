# Sends lines to the engraver over Wi-Fi (FluidNC telnet, port 23) and prints everything it answers.
# The same as siusti.ps1, but without the USB cable.
#
#   .\tinklu.ps1 -Lines '$I','?'
#   .\tinklu.ps1 -Listen 10                       # only read messages
#   .\tinklu.ps1 -Address 192.168.1.146 -Lines '$SD/List'
param(
    [string]$Address = 'tinylaser.local',
    [int]$Port = 23,
    [string[]]$Lines = @(),
    [int]$Listen = 0,
    [double]$Quiet = 0.7,
    [int]$MaxWait = 30
)

$client = New-Object System.Net.Sockets.TcpClient
$client.Connect($Address, $Port)
$stream = $client.GetStream()
$enc = [Text.Encoding]::ASCII
$buffer = New-Object byte[] 4096

function Read-Available {
    $text = ''
    while ($stream.DataAvailable) {
        $n = $stream.Read($buffer, 0, $buffer.Length)
        $text += $enc.GetString($buffer, 0, $n)
    }
    return $text
}

try {
    if ($Listen -gt 0) {
        $end = (Get-Date).AddSeconds($Listen)
        while ((Get-Date) -lt $end) {
            Start-Sleep -Milliseconds 100
            $chunk = Read-Available
            if ($chunk) { Write-Output $chunk }
        }
    }
    Start-Sleep -Milliseconds 200
    [void](Read-Available)
    foreach ($line in $Lines) {
        $bytes = if ($line -eq '^X') { [byte[]](0x18) } else { $enc.GetBytes($line + "`n") }
        $stream.Write($bytes, 0, $bytes.Length)
        $deadline = (Get-Date).AddSeconds($Quiet)
        $limit = (Get-Date).AddSeconds($MaxWait)
        $buf = ''
        while ((Get-Date) -lt $deadline -and (Get-Date) -lt $limit) {
            Start-Sleep -Milliseconds 50
            $chunk = Read-Available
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
    $client.Close()
}
