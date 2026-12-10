# Start both FastAPI backend (port 8000) and Vite React frontend (port 5173)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting AEGIS Swarm Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

Write-Host "Starting AEGIS Swarm Frontend on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev"

Write-Host "Open http://127.0.0.1:5173 in your browser." -ForegroundColor Green
