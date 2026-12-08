# Agente IA Copiloto — Aloja-Te Bolivia (2do Parcial Tópicos)

Implementación del Agente IA con **Arquitectura Harness**, **Groq Cloud API**, conexión en tiempo real al **Clasificador Supervisado de Reseñas del 1er Parcial (`clasificador-resenas`)**, **Router por Ramas**, **Estado Persistente Multi-Turno (`ESTADO_ACTIVO`)**, **Human-in-the-Loop (HITL)** y **Registro Estructurado de Trazas**.

## 1. Configuración rápida

1. Copia `.env.example` a `.env` dentro de `agente/`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Coloca tu `GROQ_API_KEY` real en `agente/.env`.
3. Asegúrate de que el clasificador del 1er parcial (`topicos` o `ms-ia-copiloto`) esté corriendo en la URL configurada en `CLASIFICADOR_URL` (por defecto `http://localhost:8000/api/predict`).

## 2. Cómo ejecutar el Agente

Desde la carpeta `agente/` (usando su entorno virtual `.venv` ya instalado):

```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8010 --reload
```

## 3. Endpoints disponibles

- `GET  /api/health` — Verifica estado del agente, modelo Groq y URL del clasificador.
- `POST /api/copiloto/chat` — Turno conversacional del agente (Router + ReAct + Tools + HITL).
- `POST /api/copiloto/confirmar` — Ejecuta o cancela una acción confirmada en tarjeta HITL.
- `GET  /api/copiloto/trazas` — Devuelve las últimas trazas JSON registradas en `logs/trazas.jsonl`.

## 4. Ejecutar pruebas reproducibles (5 casos de `parcial2.pdf`)

```powershell
.\.venv\Scripts\pytest.exe tests\test_5_casos.py -v
```
