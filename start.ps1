Write-Host "Starting WardropBridge Backend Server..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit -Command `"uvicorn main:app --host 0.0.0.0 --port 8000`""

Write-Host "Starting WardropBridge Python Client..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit -Command `"python client.py`""

Write-Host "Starting WardropBridge React PWA..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit -Command `"cd wardrop-pwa; npm run dev -- --host`""

Write-Host "All services launched in separate windows!" -ForegroundColor Cyan
