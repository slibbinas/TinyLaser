# Puts the engraver on the home Wi-Fi over USB: asks for the network name and password
# (the password is typed hidden and is not printed), saves them in the engraver and restarts it.
#
#   .\wifi.ps1 -Port COM10
param(
    [Parameter(Mandatory = $true)][string]$Port,
    [int]$Baud = 115200
)

$ssid = Read-Host 'Namu Wi-Fi tinklo vardas'
$secure = Read-Host 'Slaptazodis' -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $password = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
}

$sp = New-Object System.IO.Ports.SerialPort $Port, $Baud, 'None', 8, 'One'
$sp.NewLine = "`n"
$sp.DtrEnable = $false
$sp.RtsEnable = $false
$sp.Open()
try {
    Start-Sleep -Milliseconds 200
    [void]$sp.ReadExisting()
    foreach ($line in @("`$Sta/SSID=$ssid", "`$Sta/Password=$password", '$WiFi/Mode=STA>AP')) {
        $sp.Write($line + "`n")
        Start-Sleep -Milliseconds 600
        $answer = $sp.ReadExisting()
        $shown = if ($line.StartsWith('$Sta/Password')) { '$Sta/Password=********' } else { $line }
        if ($answer -match 'error') { Write-Output "$shown -> KLAIDA: $($answer.Trim())" } else { Write-Output "$shown -> ok" }
    }
    $sp.Write("`$Bye`n")
    Write-Output 'Graveris persikrauna ir jungiasi prie namu tinklo.'
} finally {
    $sp.Close()
    $password = $null
}
