"""Servidor FastAPI del Agente IA (Aloja-Te Bolivia)."""

import json
import uuid
import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import settings
from app.gap_tracker import agrupar_gaps_no_supervisado, leer_gaps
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


@app.get("/api/copiloto/gaps")
def obtener_gaps(limit: int = 100):
    """Devuelve brechas de tools registradas y su agrupación no supervisada TF-IDF."""
    gaps = leer_gaps(limit)
    clusters = agrupar_gaps_no_supervisado(limit)
    return {
        "totalGaps": len(gaps),
        "totalClusters": len(clusters),
        "clusters": clusters,
        "recientes": gaps[-20:],
    }


class ModerarFotoRequest(BaseModel):
    url: str
    titulo: str | None = None
    idAlojamiento: str | None = None


class ReporteGenerativoRequest(BaseModel):
    query: str
    schema_text: str
    role: str = "ANFITRION"
    muestra: dict[str, list[dict]] | None = None


@app.post("/api/copiloto/reporte-generativo")
async def generar_sql_reporte_harness(req: ReporteGenerativoRequest):
    """Traduce consultas en lenguaje natural a SQL exacto sobre el esquema de Host o Admin usando Groq."""
    muestra_txt = json.dumps(req.muestra or {}, ensure_ascii=False)[:1500]
    prompt = (
        f"Eres el motor SQL analítico del Harness Aloja-Te (ROL={req.role}).\n"
        f"ESQUEMA DISPONIBLE:\n{req.schema_text}\n\n"
        f"MUESTRA DE FILAS REALES:\n{muestra_txt}\n\n"
        "REGLAS ESTRICTAS:\n"
        "1. Selecciona SOLO las columnas exactas que pidió el usuario y en el orden pedido (si pide 'solo nombre, departamento, cantidad de habitaciones y precio por noche', usa esas columnas exactas del esquema, ej. `titulo, departamento, cantidadHabitaciones, precioBaseNoche`).\n"
        "2. Si pide propiedades de tipo hotel o casa, filtra con `WHERE tipoPropiedad = 'HOTEL'` o `'CASA'` en la tabla `alojamientos`.\n"
        "3. Usa SOLO nombres de tablas y columnas presentes en ESQUEMA DISPONIBLE.\n"
        "4. Responde ÚNICAMENTE JSON válido: {\"sql\": \"SELECT ... FROM ...\"}"
    )
    if settings.GROQ_API_KEY and not settings.GROQ_API_KEY.startswith("gsk_tu_"):
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(
                    settings.GROQ_API_URL,
                    headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}", "Content-Type": "application/json"},
                    json={
                        "model": settings.GROQ_MODEL,
                        "messages": [
                            {"role": "system", "content": prompt},
                            {"role": "user", "content": req.query},
                        ],
                        "temperature": 0.0,
                        "max_tokens": 250,
                    },
                )
                if resp.is_success:
                    raw = resp.json()["choices"][0]["message"]["content"]
                    ini, fin = raw.find("{"), raw.rfind("}")
                    if ini != -1 and fin != -1:
                        parsed = json.loads(raw[ini : fin + 1])
                        sql = str(parsed.get("sql") or "").strip()
                        if sql.upper().startswith("SELECT"):
                            return {"status": "ok", "action": "QUERY", "sql": sql, "provider": "Agente Harness (Groq)"}
        except Exception:
            pass

    return {"status": "fallback", "action": "QUERY", "sql": "", "provider": "Harness Fallback"}


@app.post("/api/copiloto/moderar-foto")
async def moderar_foto_unica(req: ModerarFotoRequest):
    """Evalúa ÚNICAMENTE la fotografía nueva usando Groq Vision en 1-2 segundos."""
    if not settings.GROQ_API_KEY or settings.GROQ_API_KEY.startswith("gsk_tu_"):
        return {"ok": True, "aprobada": True, "motivo": "Aprobado (GROQ_API_KEY no configurada)."}

    prompt = (
        "Eres un moderador de fotografías para una plataforma de alojamientos turísticos (Aloja-Te). "
        "Evalúa ÚNICAMENTE esta imagen nueva. Rechaza SOLO si contiene desnudos/contenido sexual explícito, "
        "violencia grave, armas o contenido ilegal. Responde SOLO JSON válido: "
        '{"aprobada": true|false, "motivo": "breve explicación en español"}.'
    )
    body = {
        "model": "meta-llama/llama-4-scout-17b-16e-instruct",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": req.url}},
                ],
            }
        ],
        "temperature": 0.0,
        "max_tokens": 120,
    }
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                settings.GROQ_API_URL,
                headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}", "Content-Type": "application/json"},
                json=body,
            )
            if not resp.is_success:
                return {"ok": True, "aprobada": True, "motivo": f"Aprobado por fallback ({resp.status_code})."}
            raw = resp.json()["choices"][0]["message"]["content"]
            inicio, fin = raw.find("{"), raw.rfind("}")
            parsed = json.loads(raw[inicio : fin + 1]) if inicio != -1 and fin != -1 else {"aprobada": True, "motivo": raw[:120]}
            return {
                "ok": True,
                "aprobada": bool(parsed.get("aprobada", True)),
                "motivo": str(parsed.get("motivo") or "Revisado por IA de Visión (Groq)."),
            }
    except Exception as exc:
        return {"ok": True, "aprobada": True, "motivo": f"Aprobado por fallback ({type(exc).__name__})."}
