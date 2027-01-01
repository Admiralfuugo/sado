# SADO 365: backend (8010) va panelni (3000) fonda yoqadi. Yoniq bo'lsa, tegmaydi.
# -Build: panel kodi o'zgargandan keyin uni qayta yig'adi.
param([switch]$Build)
$root = $PSScriptRoot
$py = "$root\backend\.venv\Scripts\python.exe"
$data = "$root\backend\data"

function Test-Port($port) { [bool](Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) }

if ($Build -or -not (Test-Path "$root\web\out\index.html")) {
    $env:Path = "C:\Program Files\nodejs;$env:Path"
    $env:NEXT_PUBLIC_API_BASE = "http://localhost:8010"
    Push-Location "$root\web"
    & npm.cmd run build
    $ok = $LASTEXITCODE -eq 0
    Pop-Location
    if (-not $ok) { Write-Host "Panel yig'ilmadi"; exit 1 }
}
if (-not (Test-Port 8010)) {
    Start-Process $py -ArgumentList "-m uvicorn app.main:app --port 8010" -WorkingDirectory "$root\backend" -WindowStyle Hidden `
        -RedirectStandardOutput "$data\out.log" -RedirectStandardError "$data\err.log"
}
if (-not (Test-Port 3000)) {
    Start-Process $py -ArgumentList "-m http.server 3000 --bind 127.0.0.1 --directory `"$root\web\out`"" -WorkingDirectory $data -WindowStyle Hidden `
        -RedirectStandardOutput "$data\panel_out.log" -RedirectStandardError "$data\panel_err.log"
}
foreach ($i in 1..20) { if ((Test-Port 8010) -and (Test-Port 3000)) { break }; Start-Sleep 1 }
Write-Host "Backend: $(Test-Port 8010)  Panel: $(Test-Port 3000)  ->  http://localhost:3000"
