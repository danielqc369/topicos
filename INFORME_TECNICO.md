# Informe Técnico — Agente IA Aloja-Te Bolivia (2do Parcial Tópicos)

## 1. Arquitectura Harness y Patrones Agénticos Implementados

El proyecto reutiliza el **clasificador supervisado de reseñas del 1er parcial** (`api/main.py`, TF-IDF + Naive Bayes Multinomial / Regresión Logística en `/api/predict`) exponiéndolo como herramienta tipada en tiempo real dentro de `agente/`, aplicando los siguientes patrones:

1. **Patrón 7 — Router y especialistas (`agente/app/router_ramas.py`):**
   Clasifica la intención del usuario en **6 ramas** acotadas antes de invocar al LLM (`ANALISIS_RESENAS`, `GESTION_ALOJAMIENTOS`, `RESERVAS_OPERACION`, `MODERACION_RESENAS_HITL`, `REPORTES_PDF`, `FUERA_DE_ALCANCE`), reduciendo el catálogo de herramientas por turno a 1–4 tools.
2. **Patrón 1 — Tool Use & Patrón 3 — ReAct (`agente/app/harness.py`, `tool_registry.py`, `tools_executor.py`):**
   - Loop acotado (`MAX_ITERACIONES = 4`) con `tool_choice = "required"` en iteración 0 ante verbos de acción/consulta.
   - Deduplicación de llamadas idénticas (`llamadas_previas`).
   - Conectores HTTP hacia el clasificador del 1er parcial (`CLASIFICADOR_URL`) y hacia el API Gateway de Aloja-Te (`GATEWAY_URL`) con JWT (`Authorization: Bearer <token>`) y control RBAC (`ADMINISTRADOR`, `ANFITRION`, `CLIENTE`).
   - Generación de reportes PDF reales en base64 (`fpdf2`).
3. **Patrón 9 — Human-in-the-Loop (`HITL`):**
   Ante acciones de impacto (crear/editar alojamiento, cambio de estado en lote, moderar reseña, cancelar/check-in reserva), el harness ejecuta **short-circuit** de 1 línea y devuelve `confirmacionPendiente` para confirmación explícita del usuario en la burbuja web (`frontend/index.html`).

## 2. Registro Estructurado de Trazas y Pruebas Reproducibles

- **Trazas:** Cada turno queda registrado en `agente/logs/trazas.jsonl` y es consultable vía `GET /api/copiloto/trazas` con `requestId`, `timestamp`, `mensajeUsuario`, `rol`, `rutaSeleccionada`, `toolsEjecutadas`, `argumentos`, `resultadoTool`, `error` y `respuestaFinal`.
- **Suite de pruebas (`agente/tests/test_5_casos.py`):** Cubre los 5 casos obligatorios de `parcial2.pdf` (clasificador 1er parcial, flujo HITL multi-turno, solicitud incompleta, fuera de alcance, fallo del servicio de predicción) más 3 casos de operación Aloja-Te (cambio en lote, reporte PDF y formulario editable).
