"""Servidor FastAPI del Agente IA (Aloja-Te Bolivia)."""

import uuid
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.harness import ejecutar_turno_agente
from app.schemas import ChatRequest, ChatResponse, ConfirmarRequest, ConfirmarResponse
from app.tools_executor import ejecutar_confirmacion_hitl
from app.trace_logger import leer_trazas, registrar_traza

app = FastAPI(
    title="Agente IA Copiloto — Aloja-Te Bolivia",
    description="Agente con Arquitectura Harness, Groq Cloud API, Tools del 1er Parcial (Tópicos) y HITL.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "servicio": "Aloja-Te Agente IA Harness",
        "modelo": settings.GROQ_MODEL,
        "groq_configurada": bool(settings.GROQ_API_KEY and not settings.GROQ_API_KEY.startswith("gsk_tu_")),
        "clasificador_url": settings.CLASIFICADOR_URL,
    }


@app.post("/api/copiloto/chat", response_model=ChatResponse)
async def copiloto_chat(req: ChatRequest):
    return await ejecutar_turno_agente(req)


@app.post("/api/copiloto/confirmar", response_model=ConfirmarResponse)
async def copiloto_confirmar(req: ConfirmarRequest):
    request_id = uuid.uuid4().hex[:12]
    if not req.confirmado:
        msg = "Acción cancelada por el usuario. No se realizó ningún cambio."
        registrar_traza(
            request_id=request_id,
            mensaje_usuario=f"CANCELAR HITL {req.tipoAccion}",
            rol="HITL",
            ruta_seleccionada="MODERACION_RESENAS_HITL",
            tools_ejecutadas=["confirmar_hitl"],
            argumentos=[req.model_dump()],
            resultados_tool=[{"ok": True, "cancelado": True}],
            error=None,
            respuesta_final=msg,
        )
        return ConfirmarResponse(requestId=request_id, ok=True, mensaje=msg, resultado={"cancelado": True})

    resultado = await ejecutar_confirmacion_hitl(
        req.tipoAccion,
        req.datos,
        req.idsSeleccionados,
        rol=req.rol,
        user_id=req.userId,
        token=req.token,
        imagen_data_url=req.imagenDataUrl,
    )
    registrar_traza(
        request_id=request_id,
        mensaje_usuario=f"CONFIRMAR HITL {req.tipoAccion}",
        rol="HITL",
        ruta_seleccionada="MODERACION_RESENAS_HITL",
        tools_ejecutadas=["confirmar_hitl"],
        argumentos=[req.model_dump()],
        resultados_tool=[resultado],
        error=None,
        respuesta_final=resultado["mensaje"],
    )
    return ConfirmarResponse(
        requestId=request_id,
        ok=True,
        mensaje=resultado["mensaje"],
        resultado=resultado,
    )


@app.get("/api/copiloto/trazas")
def obtener_trazas(limit: int = 50):
    return {"total": len(leer_trazas(limit)), "trazas": leer_trazas(limit)}
