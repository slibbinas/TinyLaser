# TinyLaser page tests (after TinyMakerWiFi tests/e2e/run.ps1). One suite, three targets (-Lygis):
#   stendas   (default) the page of this checkout + a pretend engraver on this PC
#   gyvas     the real engraver's page (-Graveris), read-only; stops if the engraver is working
#   telefonas the real engraver's page in the phone's own Chrome (ADB + Chrome remote debugging)
#
#   powershell -File t1\tests\e2e\run.ps1                     # stand, whole suite
#   powershell -File t1\tests\e2e\run.ps1 -Tik rysys          # cases whose name or file contains "rysys"
#   powershell -File t1\tests\e2e\run.ps1 -Lygis gyvas
#   powershell -File t1\tests\e2e\run.ps1 -Web <folder>       # stand: another version of index.html
#   -Headed shows the browser, -NoOpen does not open the report.
#
# telefonas: ADB is switched on through ADBToggle and switched off again afterwards - unless the phone
# was already connected before the run, then it is left as it was.
param(
    [ValidateSet('stendas', 'gyvas', 'telefonas')][string]$Lygis = 'stendas',
    [string]$Tik = '',
    [string]$Graveris = '192.168.1.146',
    [string]$Web = '',
    [int]$Cdp = 9334,
    [string]$AdbToggle = "$env:USERPROFILE\Documents\TinyOwl\Android\ADBToggle\tools\api.sh",
    [switch]$Headed,
    [switch]$NoOpen
)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:PYTHONUTF8 = '1'
python -c "import pytest, playwright, PIL, aiohttp" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Missing Python packages. Install once:' -ForegroundColor Yellow
    Write-Host '  python -m pip install pytest playwright pillow aiohttp'
    exit 2
}
$a = @("$here", '-p', 'no:cacheprovider', '-W', 'ignore', '-q', '--tb=short', '--lygis', $Lygis, '--graveris', $Graveris, '--cdp', "$Cdp")
if ($Tik) { $a += @('-k', $Tik) }
if ($Web) { $a += @('--web', $Web) }
if ($Headed) { $a += '--headed' }

$serial = $null
$turnOff = $false
$adb = 'adb'
$who = 'Claude, TinyLaser e2e'
if ($Lygis -eq 'telefonas') {
    $local = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
    if (Test-Path $local) { $adb = $local }
    $bash = 'C:\Program Files\Git\bin\bash.exe'
    # Started outside this script's output pipe, or the caller waits for the adb server for ever.
    $srv = Start-Process -FilePath $adb -ArgumentList 'start-server' -WindowStyle Hidden -PassThru
    $srv.WaitForExit(20000) | Out-Null
    $before = (& $adb devices) | Where-Object { $_ -match "`tdevice$" }
    if (-not $before) {
        if (-not (Test-Path $AdbToggle)) { Write-Host "No phone on ADB and no ADBToggle script at $AdbToggle" -ForegroundColor Red; exit 2 }
        Write-Host 'Switching phone ADB on (ADBToggle)...'
        & $bash $AdbToggle telefonas on $who | Out-Host
        $turnOff = $true
        $info = (& $bash $AdbToggle info $who) | Out-String
        $m = [regex]::Match($info, 'phone ip=(\S+).*?adb_port=(\d+)')
        if ($m.Success) { & $adb connect "$($m.Groups[1].Value):$($m.Groups[2].Value)" | Out-Null }
        Start-Sleep -Seconds 2
    }
    $dev = (& $adb devices) | Where-Object { $_ -match "`tdevice$" } | Select-Object -First 1
    if (-not $dev) {
        Write-Host 'Phone not reachable over ADB.' -ForegroundColor Red
        if ($turnOff) { & $bash $AdbToggle telefonas off $who | Out-Null }
        exit 2
    }
    $serial = ($dev -split "`t")[0]
    & $adb -s $serial shell am start -a android.intent.action.VIEW -d "http://$Graveris/" com.android.chrome | Out-Null
    Start-Sleep -Seconds 3
    & $adb -s $serial forward "tcp:$Cdp" localabstract:chrome_devtools_remote | Out-Null
}
try {
    python -m pytest @a
    $code = $LASTEXITCODE
}
finally {
    if ($serial) {
        & $adb -s $serial forward --remove "tcp:$Cdp" | Out-Null
        if ($turnOff) {
            Write-Host 'Switching phone ADB off again...'
            & $bash $AdbToggle telefonas off $who | Out-Null
        }
    }
}
$name = if ($Lygis -eq 'stendas') { 'index.html' } else { "$Lygis.html" }
$report = Join-Path $here "ataskaita\$name"
if ((Test-Path $report) -and -not $NoOpen) { explorer $report }
exit $code
