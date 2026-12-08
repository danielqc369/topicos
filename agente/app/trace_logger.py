"""Registro estructurado reproducible de trazas en formato JSONL."""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import settings
from app.schemas import TraceEntry

logger = logging.getLogger("agente.trazas")


def registrar_traza(
    request_id: str,
    mensaje_usuario: str,
    rol: str,
    ruta_seleccionada: str,
    tools_ejecutadas: list[str],
    argumentos: list[dict[str, Any]],
    resultados_tool: list[Any],
    error: Optional[str],
    respuesta_final: str,
    log_path: Optional[Path] = None,
) -> TraceEntry:
    """Guarda una traza estructurada por cada petición en archivo JSONL y en logger."""
    target_path = log_path or settings.LOG_TRACES_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)

    entry = TraceEntry(
        requestId=request_id,
        timestamp=datetime.now(timezone.utc).isoformat(),
        mensajeUsuario=mensaje_usuario,
        rol=rol,
        rutaSeleccionada=ruta_seleccionada,
        toolsEjecutadas=tools_ejecutadas,
        argumentos=argumentos,
        resultadoTool=resultados_tool,
        error=error,
        respuestaFinal=respuesta_final,
    )

    line = entry.model_dump_json()
    with open(target_path, "a", encoding="utf-8") as f:
        f.write(line + "\n")

    logger.info(
        "[TRAZA %s] ruta=%s tools=%s error=%s",
        request_id,
        ruta_seleccionada,
        tools_ejecutadas,
        error,
    )
    return entry


def leer_trazas(limit: int = 50, log_path: Optional[Path] = None) -> list[dict[str, Any]]:
    """Lee las últimas trazas registradas para auditoría y pruebas reproducibles."""
    target_path = log_path or settings.LOG_TRACES_PATH
    if not target_path.exists():
        return []

    lines = target_path.read_text(encoding="utf-8").splitlines()
    ultimas = lines[-limit:]
    resultados: list[dict[str, Any]] = []
    for ln in reversed(ultimas):
        if ln.strip():
            try:
                resultados.append(json.loads(ln))
            except json.JSONDecodeError:
                continue
    return resultados
