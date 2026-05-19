# MiraiCP Start Script

$root   = "\\wsl.localhost\Ubuntu\home\yusuke\game-company\miraicp_sasakisensei"
$server = "$root\server.py"

Write-Host "== MiraiCP Starting ==" -ForegroundColor Cyan

# Stop existing processes on port 8765 and 8080
Write-Host "Stopping old servers..." -ForegroundColor Yellow
Get-NetTCPConnection -LocalPort 8765 -ErrorAction SilentlyContinue |
    ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
Get-NetTCPConnection -LocalPort 8080 -ErrorAction SilentlyContinue |
    ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 1

# Start WebSocket server (cursor control)
Write-Host "Starting WebSocket server (port 8765)..." -ForegroundColor Green
Start-Process python -ArgumentList $server -WindowStyle Normal

# Start HTTP server (serve HTML files)
Write-Host "Starting HTTP server (port 8080)..." -ForegroundColor Green
Start-Process python -ArgumentList "-m", "http.server", "8080", "--directory", $root -WindowStyle Minimized

# Open browser
Start-Sleep -Seconds 2
Write-Host "Opening browser..." -ForegroundColor Cyan
Start-Process "http://localhost:8080/html/step1_face.html"

Write-Host ""
Write-Host "Done! Check the black console window for tracker logs." -ForegroundColor Green
Write-Host "If cursor is moving, you will see: [track] moveRel px=... py=..."
