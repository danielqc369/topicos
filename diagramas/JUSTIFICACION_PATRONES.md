# Justificación de Patrones Agénticos — Aloja-Te (`parcial2.pdf`)

El agente de Aloja-Te (`agente/`) implementa **4 patrones agénticos** de la tabla del documento `parcial2.pdf` (§3), integrando el clasificador supervisado de reseñas del primer parcial junto con la operación real sobre microservicios.

## 1. Patrón 7 · Router y especialistas (`agente/app/router_ramas.py`)
- **Dónde interviene:** Es la puerta de entrada de cada mensaje. Clasifica la intención en 7 ramas (`ANALISIS_RESENAS`, `GESTION_ALOJAMIENTOS`, `GESTION_USUARIOS`, `RESERVAS_OPERACION`, `MODERACION_RESENAS_HITL`, `REPORTES_PDF`, `FUERA_DE_ALCANCE`) respetando el rol (`CLIENTE`, `ANFITRION`, `ADMINISTRADOR`).
- **Por qué se eligió:** Evita enviar las 42 herramientas de golpe al modelo (lo que saturaría la ventana de contexto y causaría errores de selección). Carga solo el `System Prompt` y las herramientas iniciales de la especialidad correspondiente, y corta de raíz consultas fuera de alcance sin gastar llamadas al LLM.

## 2. Patrón 1 · Tool use (`agente/app/tool_registry.py` y `tools_executor.py`)
- **Dónde interviene:** Todas las consultas y operaciones reales pasan por herramientas tipadas con JSON Schema (42 herramientas operativas organizadas en árbol: `READ_ONLY`, `HITL`, `EXPORTACION`, `IMPORTACION`). Incluye `clasificar_resena` y `analizar_resenas_alojamiento` conectadas al clasificador supervisado de Tópicos del primer parcial, así como llamadas reales al Gateway (`:8080`) y MS-04 (`:3004`).
- **Por qué se eligió:** Garantiza que el modelo nunca invente sentimientos, precios, reservas ni UUIDs; toda respuesta se apoya en datos reales devueltos por las herramientas.

## 3. Patrón 3 · ReAct (`agente/app/harness.py`)
- **Dónde interviene:** El bucle principal del Harness ejecuta hasta **6 paradas** (`MAX_ITERACIONES = 6`), alternando razonamiento del LLM y ejecución/observación de herramientas. Si falta una rama del árbol, el modelo invoca `solicitar_mas_tools(tipoTool, categoria)` para desbloquearla; si falta un dato del usuario (`falta_info=True`) o falla un servicio externo, observa el resultado y pide el dato o informa el error con claridad.
- **Por qué se eligió:** Permite resolver flujos encadenados o ambiguos (por ejemplo, buscar propiedades/habitaciones primero, pedir más herramientas si hace falta y luego preparar una acción o reporte) con límite acotado de iteraciones y trazabilidad en `agente/logs/trazas.jsonl`.

## 4. Patrón 9 · Human in the loop (`HITL` / `/api/copiloto/confirmar`)
- **Dónde interviene:** Toda acción que crea, modifica o elimina datos reales (ajuste de precios en lote, importación CSV de alojamientos/tarifas, cambio de fotos/portada, moderación de reseñas o propiedades) se pausa devolviendo `ConfirmacionPendiente` (`CHECKLIST`, `FORMULARIO_ALOJAMIENTO` o `CONFIRMACION_SIMPLE`).
- **Por qué se eligió:** Protege la integridad de la base de datos: el usuario revisa exactamente qué propiedades o filas se van a afectar, puede desmarcar ítems o cancelar, y solo tras confirmar explícitamente se ejecutan los cambios en los microservicios.
