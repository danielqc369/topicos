"""Motor Harness (5 pilares + 6 ramas + RBAC + Short-circuit HITL y PDF)."""

import json
import re
import uuid
from typing import Any
import httpx

from app.config import settings
from app.router_ramas import clasificar_rama, requiere_tool_forzada
from app.schemas import ChatRequest, ChatResponse, ConfirmacionPendiente, ReporteGenerado
from app.tool_registry import construir_system_prompt, obtener_tools_por_rama
from app.tools_executor import ejecutar_tool
from app.trace_logger import registrar_traza


def _limpiar_think(texto: str) -> str:
    return re.sub(r"<think>.*?</think>", "", texto or "", flags=re.DOTALL).strip()


async def _llamar_groq(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    tool_choice: str = "auto",
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": settings.GROQ_MODEL,
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": 900,
    }
    if tools:
        body["tools"] = tools
        body["tool_choice"] = tool_choice

    headers = {
        "Authorization": f"Bearer {settings.GROQ_API_KEY}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=25.0) as client:
        resp = await client.post(settings.GROQ_API_URL, headers=headers, json=body)
        if not resp.is_success:
            raise RuntimeError(f"Groq API error {resp.status_code}: {resp.text[:300]}")
        return resp.json()


async def ejecutar_turno_agente(req: ChatRequest) -> ChatResponse:
    """Orquesta un turno completo del Agente IA aplicando los 5 pilares del Harness."""
    request_id = uuid.uuid4().hex[:12]
    rama = clasificar_rama(req.mensaje, req.draftState)
    user_id = req.userId or req.usuarioId
    draft_state = dict(req.draftState or {})

    tools_ejecutadas: list[str] = []
    argumentos_log: list[dict[str, Any]] = []
    resultados_log: list[Any] = []
    error_registrado: str | None = None
    confirmacion_pendiente: ConfirmacionPendiente | None = None
    reporte_generado: ReporteGenerado | None = None
    accion_final: str = "RESPUESTA"
    respuesta_final: str = ""

    # 1. Ruta FUERA_DE_ALCANCE -> respuesta clara sin inventar datos ni gastar tokens
    if rama == "FUERA_DE_ALCANCE":
        respuesta_final = (
            "Esa consulta está fuera de mi alcance en Aloja-Te. "
            "Puedo ayudarte a: 1) clasificar reseñas con el modelo supervisado de Tópicos, "
            "2) consultar o gestionar alojamientos y reservas según tu rol, "
            "3) preparar moderación o cambios en lote con tu confirmación, y "
            "4) generar reportes PDF descargables."
        )
        accion_final = "FUERA_DE_ALCANCE"
        registrar_traza(
            request_id=request_id,
            mensaje_usuario=req.mensaje,
            rol=req.rol,
            ruta_seleccionada=rama,
            tools_ejecutadas=[],
            argumentos=[],
            resultados_tool=[],
            error=None,
            respuesta_final=respuesta_final,
        )
        return ChatResponse(
            requestId=request_id,
            mensaje=respuesta_final,
            accion=accion_final,
            rutaSeleccionada=rama,
            toolsEjecutadas=[],
            draftState=draft_state,
        )

    if not settings.GROQ_API_KEY or settings.GROQ_API_KEY.startswith("gsk_tu_"):
        error_registrado = "Falta configurar GROQ_API_KEY válida en agente/.env."
        respuesta_final = "No se encontró una GROQ_API_KEY configurada en el archivo .env del agente."
        registrar_traza(
            request_id=request_id,
            mensaje_usuario=req.mensaje,
            rol=req.rol,
            ruta_seleccionada=rama,
            tools_ejecutadas=[],
            argumentos=[],
            resultados_tool=[],
            error=error_registrado,
            respuesta_final=respuesta_final,
        )
        return ChatResponse(
            requestId=request_id,
            mensaje=respuesta_final,
            accion="ERROR",
            rutaSeleccionada=rama,
            toolsEjecutadas=[],
            draftState=draft_state,
        )

    # 2. Construcción de System Prompt acotado + memoria de los últimos 6 turnos
    system_prompt = construir_system_prompt(rama, req.rol, user_id, req.rutaActual, draft_state)
    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    for h in req.historial[-6:]:
        messages.append(
            {
                "role": "user" if h.remitente == "USUARIO" else "assistant",
                "content": h.texto,
            }
        )
    messages.append({"role": "user", "content": req.mensaje})

    tools_rama = obtener_tools_por_rama(rama)
    llamadas_previas: set[str] = set()
    hubo_falta_info = False
    hubo_servicio_caido = False

    try:
        for iteracion in range(settings.MAX_ITERACIONES):
            choice_mode = (
                "required"
                if (iteracion == 0 and tools_rama and requiere_tool_forzada(req.mensaje, rama))
                else "auto"
            )

            groq_resp = await _llamar_groq(messages, tools_rama, tool_choice=choice_mode)
            choice = groq_resp["choices"][0]["message"]
            tool_calls = choice.get("tool_calls") or []

            if not tool_calls:
                respuesta_final = _limpiar_think(choice.get("content") or "")
                break

            messages.append(
                {
                    "role": "assistant",
                    "content": choice.get("content") or "",
                    "tool_calls": tool_calls,
                }
            )

            for tc in tool_calls:
                fn_name = tc["function"]["name"]
                args_raw = tc["function"].get("arguments") or "{}"
                try:
                    args_dict = json.loads(args_raw) if isinstance(args_raw, str) else dict(args_raw)
                except json.JSONDecodeError:
                    args_dict = {}

                firma = f"{fn_name}::{json.dumps(args_dict, sort_keys=True, ensure_ascii=False)}"
                if firma in llamadas_previas:
                    tool_payload = {
                        "ok": False,
                        "info": "Ya se ejecutó en este turno; usa los datos ya obtenidos.",
                    }
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc["id"],
                            "content": json.dumps(tool_payload, ensure_ascii=False),
                        }
                    )
                    continue

                llamadas_previas.add(firma)
                res_exec = await ejecutar_tool(
                    fn_name,
                    args_dict,
                    draft_state,
                    rol=req.rol,
                    user_id=user_id,
                    token=req.token,
                    imagen_cache=req.imagenDataUrl,
                )

                tools_ejecutadas.append(fn_name)
                argumentos_log.append({"tool": fn_name, "args": args_dict})
                resultados_log.append(res_exec.payload)

                if res_exec.error:
                    error_registrado = res_exec.error
                if res_exec.draft_state is not None:
                    draft_state = res_exec.draft_state
                if res_exec.payload.get("falta_info"):
                    hubo_falta_info = True
                if res_exec.payload.get("servicio_caido"):
                    hubo_servicio_caido = True

                # Short-circuit HITL o Reporte PDF: cortar sin segunda llamada al LLM
                if res_exec.confirmacion_pendiente is not None:
                    confirmacion_pendiente = res_exec.confirmacion_pendiente
                    accion_final = "CONFIRMAR"
                    respuesta_final = (
                        "He rellenado los datos del alojamiento."
                        if confirmacion_pendiente.modoTarjeta == "FORMULARIO_ALOJAMIENTO"
                        else "Revisa y confirma los cambios abajo."
                    )
                    registrar_traza(
                        request_id=request_id,
                        mensaje_usuario=req.mensaje,
                        rol=req.rol,
                        ruta_seleccionada=rama,
                        tools_ejecutadas=tools_ejecutadas,
                        argumentos=argumentos_log,
                        resultados_tool=resultados_log,
                        error=error_registrado,
                        respuesta_final=respuesta_final,
                    )
                    return ChatResponse(
                        requestId=request_id,
                        mensaje=respuesta_final,
                        accion=accion_final,
                        rutaSeleccionada=rama,
                        toolsEjecutadas=tools_ejecutadas,
                        confirmacionPendiente=confirmacion_pendiente,
                        draftState=draft_state,
                    )

                if res_exec.reporte_generado is not None:
                    reporte_generado = res_exec.reporte_generado
                    accion_final = "REPORTE_PDF"
                    respuesta_final = f"Reporte PDF listo: {reporte_generado.titulo}."
                    registrar_traza(
                        request_id=request_id,
                        mensaje_usuario=req.mensaje,
                        rol=req.rol,
                        ruta_seleccionada=rama,
                        tools_ejecutadas=tools_ejecutadas,
                        argumentos=argumentos_log,
                        resultados_tool=resultados_log,
                        error=error_registrado,
                        respuesta_final=respuesta_final,
                    )
                    return ChatResponse(
                        requestId=request_id,
                        mensaje=respuesta_final,
                        accion=accion_final,
                        rutaSeleccionada=rama,
                        toolsEjecutadas=tools_ejecutadas,
                        reporteGenerado=reporte_generado,
                        draftState=draft_state,
                    )

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": json.dumps(res_exec.payload, ensure_ascii=False),
                    }
                )

        if not respuesta_final:
            respuesta_final = "No pude completar la respuesta en las iteraciones permitidas. Intenta precisar tu solicitud."

        if hubo_servicio_caido:
            accion_final = "ERROR"
        elif hubo_falta_info:
            accion_final = "SOLICITAR_DATOS"

    except Exception as exc:
        error_registrado = str(exc)
        accion_final = "ERROR"
        respuesta_final = (
            "Ocurrió un inconveniente al procesar tu solicitud con el servicio de IA. "
            "Por favor intenta nuevamente en unos segundos."
        )

    registrar_traza(
        request_id=request_id,
        mensaje_usuario=req.mensaje,
        rol=req.rol,
        ruta_seleccionada=rama,
        tools_ejecutadas=tools_ejecutadas,
        argumentos=argumentos_log,
        resultados_tool=resultados_log,
        error=error_registrado,
        respuesta_final=respuesta_final,
    )

    return ChatResponse(
        requestId=request_id,
        mensaje=respuesta_final,
        accion=accion_final,  # type: ignore[arg-type]
        rutaSeleccionada=rama,
        toolsEjecutadas=tools_ejecutadas,
        confirmacionPendiente=confirmacion_pendiente,
        reporteGenerado=reporte_generado,
        draftState=draft_state,
    )
