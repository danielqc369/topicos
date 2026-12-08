Write-Host "Iniciando Clasificador 1er Parcial (:8000) y Agente IA Harness (:8010)..." -ForegroundColor Cyan

if (!(Test-Path "agente\.env")) {
    Copy-Item "agente\.env.example" "agente\.env"
    Write-Host "[AVISO] Se creo agente\.env desde .env.example. Agrega tu GROQ_API_KEY antes de usar el chat." -ForegroundColor Yellow
}

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PWD'; python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PWD\agente'; .\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8010 --reload"

Write-Host "Frontend con burbuja Copiloto disponible en: http://localhost:8000" -ForegroundColor Green
Write-Host "API del Agente IA y trazas en: http://localhost:8010/api/copiloto/trazas" -ForegroundColor Green
