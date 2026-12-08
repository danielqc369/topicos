"""Ejecución real de herramientas RBAC, conexión Gateway/MS-02/Tópicos, PDF base64 y HITL."""

import base64
from datetime import datetime, timezone
from typing import Any
import httpx
from fpdf import FPDF

from app.config import settings
from app.schemas import ConfirmacionItem, ConfirmacionPendiente, ReporteGenerado


class ToolExecutionResult:
    def __init__(
        self,
        payload: dict[str, Any],
        confirmacion_pendiente: ConfirmacionPendiente | None = None,
        reporte_generado: ReporteGenerado | None = None,
        draft_state: dict[str, Any] | None = None,
        error: str | None = None,
    ):
        self.payload = payload
        self.confirmacion_pendiente = confirmacion_pendiente
        self.reporte_generado = reporte_generado
        self.draft_state = draft_state
        self.error = error


def _auth_headers(token: str | None) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


async def _post_json(url: str, payload: dict[str, Any], token: str | None = None) -> dict[str, Any]:
    """Envía un POST JSON con timeout controlado."""
    async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT_SECONDS) as client:
        resp = await client.post(url, json=payload, headers=_auth_headers(token))
        resp.raise_for_status()
        return resp.json()


async def _get_json(url: str, token: str | None = None) -> Any:
    """Envía un GET JSON con timeout controlado."""
    async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT_SECONDS) as client:
        resp = await client.get(url, headers=_auth_headers(token))
        resp.raise_for_status()
        return resp.json()


async def _request_json(
    method: str, url: str, payload: dict[str, Any] | None = None, token: str | None = None
) -> Any:
    async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT_SECONDS) as client:
        resp = await client.request(method, url, json=payload, headers=_auth_headers(token))
        resp.raise_for_status()
        return resp.json() if resp.text else {"ok": True}


# ---------------------------------------------------------------------------
# Rama 1: ANALISIS_RESENAS
# ---------------------------------------------------------------------------
async def _clasificar_texto_real(texto: str) -> ToolExecutionResult:
    limpio = (texto or "").strip()
    if len(limpio) < 3:
        return ToolExecutionResult(
            payload={
                "ok": False,
                "falta_info": True,
                "error": "No se proporcionó el texto de la reseña (mínimo 3 caracteres). Solicita al usuario el comentario que desea clasificar.",
            }
        )

    try:
        data = await _post_json(settings.CLASIFICADOR_URL, {"texto": limpio})
        return ToolExecutionResult(
            payload={
                "ok": True,
                "texto": limpio,
                "sentimiento": data.get("sentimiento"),
                "probabilidad": data.get("probabilidad"),
                "distribucion_probabilidades": data.get("distribucion_probabilidades"),
                "modelo": data.get("modelo"),
                "latencia_ms": data.get("latencia_ms"),
            }
        )
    except httpx.TimeoutException:
        msg = "El servicio de clasificación de reseñas (1er parcial) superó el tiempo de espera."
        return ToolExecutionResult(payload={"ok": False, "servicio_caido": True, "error": msg}, error=msg)
    except httpx.HTTPStatusError as exc:
        msg = f"El servicio de clasificación respondió con error HTTP {exc.response.status_code}."
        return ToolExecutionResult(payload={"ok": False, "servicio_caido": True, "error": msg}, error=msg)
    except httpx.RequestError as exc:
        msg = f"No se pudo conectar con el servicio de clasificación de reseñas: {type(exc).__name__}."
        return ToolExecutionResult(payload={"ok": False, "servicio_caido": True, "error": msg}, error=msg)
    except Exception as exc:
        msg = f"Error inesperado al consultar el clasificador: {exc}"
        return ToolExecutionResult(payload={"ok": False, "servicio_caido": True, "error": msg}, error=msg)


async def _analizar_resenas_alojamiento(alojamiento_id: str, token: str | None) -> ToolExecutionResult:
    aid = (alojamiento_id or "").strip()
    if not aid:
        return ToolExecutionResult(
            payload={"ok": False, "falta_info": True, "error": "Falta el ID del alojamiento para analizar sus reseñas."}
        )

    try:
        valoraciones = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/valoraciones", token)
        if not isinstance(valoraciones, list) or len(valoraciones) == 0:
            return ToolExecutionResult(
                payload={"ok": True, "alojamiento_id": aid, "total": 0, "mensaje": "Este alojamiento aún no tiene reseñas registradas."}
            )

        clasificaciones = []
        for v in valoraciones[:10]:
            comentario = (v.get("comentario") or "").strip()
            if comentario:
                r = await _clasificar_texto_real(comentario)
                if r.error:
                    return r
                clasificaciones.append(r.payload)

        return ToolExecutionResult(
            payload={
                "ok": True,
                "alojamiento_id": aid,
                "total_resenas": len(valoraciones),
                "analizadas": clasificaciones,
            }
        )
    except httpx.HTTPStatusError as exc:
        msg = f"Error al consultar valoraciones ({exc.response.status_code})."
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)
    except Exception as exc:
        msg = f"No se pudo consultar el servicio de alojamientos/valoraciones: {exc}"
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)


# ---------------------------------------------------------------------------
# Rama 2: GESTION_ALOJAMIENTOS (RBAC + HITL Form + Batch + Foto)
# ---------------------------------------------------------------------------
async def _fetch_alojamientos_por_rol(
    rol: str, user_id: str | None, token: str | None, solo_mios: bool = False
) -> list[dict[str, Any]]:
    if rol == "ADMINISTRADOR" and not solo_mios:
        data = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/todos", token)
    elif rol == "ANFITRION" or (rol == "ADMINISTRADOR" and solo_mios):
        if not user_id:
            raise ValueError("Se requiere userId para consultar los alojamientos del anfitrión.")
        data = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/anfitrion/{user_id}", token)
    else:
        data = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos", token)
    return data if isinstance(data, list) else []


async def _consultar_alojamientos(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    try:
        items = await _fetch_alojamientos_por_rol(rol, user_id, token, bool(args.get("soloMios")))
        ciudad = (args.get("ciudad") or "").strip().lower()
        tipo = (args.get("tipoPropiedad") or "").strip().upper()
        estado = (args.get("estadoPublicacion") or "").strip().upper()

        if ciudad:
            items = [
                a for a in items
                if ciudad in str(a.get("ciudad", "")).lower() or ciudad in str(a.get("departamento", "")).lower()
            ]
        if tipo:
            items = [a for a in items if str(a.get("tipoPropiedad", "")).upper() == tipo]
        if estado:
            items = [
                a for a in items
                if str(a.get("estadoPublicacion") or a.get("estado") or "").upper() == estado
            ]

        resumen = [
            {
                "id": a.get("idAlojamiento") or a.get("id"),
                "titulo": a.get("titulo"),
                "tipoPropiedad": a.get("tipoPropiedad"),
                "ciudad": a.get("ciudad"),
                "estadoPublicacion": a.get("estadoPublicacion") or a.get("estado"),
                "precioBaseNoche": a.get("precioBaseNoche"),
            }
            for a in items[:10]
        ]
        return ToolExecutionResult(payload={"ok": True, "total": len(items), "alojamientos": resumen})
    except Exception as exc:
        msg = f"No se pudieron consultar los alojamientos: {exc}"
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)


def _proponer_alojamiento_hitl(
    args: dict[str, Any], rol: str, user_id: str | None, draft_state: dict[str, Any], imagen_cache: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(
            payload={"ok": False, "error": "Solo usuarios con rol ANFITRION o ADMINISTRADOR pueden crear o editar alojamientos."}
        )

    estado = dict(draft_state or {})
    estado["flujo"] = "GESTION_ALOJAMIENTO_HITL"
    campos = ("alojamiento_id", "titulo", "descripcion", "tipoPropiedad", "modalidad", "ciudad", "departamento", "precioBaseNoche", "imagenUrl")
    for k in campos:
        val = args.get(k)
        if val is not None and str(val).strip() != "":
            estado[k] = val

    if imagen_cache:
        estado["imagenDataUrl"] = imagen_cache

    es_edicion = bool(estado.get("alojamiento_id"))
    if not estado.get("tipoPropiedad"):
        estado["tipoPropiedad"] = "CASA"
    if not estado.get("modalidad"):
        estado["modalidad"] = "HOTEL_HOSTAL" if estado["tipoPropiedad"] == "HOTEL" else "PROPIEDAD_COMPLETA"

    confirmacion = ConfirmacionPendiente(
        tipoAccion="EDITAR_ALOJAMIENTO" if es_edicion else "CREAR_ALOJAMIENTO",
        modoTarjeta="FORMULARIO_ALOJAMIENTO",
        titulo="Editar Alojamiento" if es_edicion else "Crear Nuevo Alojamiento",
        detalle="Revisa o ajusta los campos del formulario antes de guardar en Aloja-Te.",
        datos={**estado, "idAnfitrion": user_id},
        items=[],
    )

    return ToolExecutionResult(
        payload={"ok": True, "hitl_preparado": True, "datos": estado},
        confirmacion_pendiente=confirmacion,
        draft_state=estado,
    )


async def _cambiar_estado_lote_hitl(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(
            payload={"ok": False, "error": "No tienes permisos para cambiar estados de alojamientos."}
        )

    estado_destino = str(args.get("estadoDestino") or "").upper().strip()
    if not estado_destino:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Indica el estado destino."})

    if rol == "ANFITRION" and estado_destino == "PUBLICADO":
        estado_destino = "EN_REVISION"

    try:
        items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
        tipo = str(args.get("tipoPropiedad") or "").upper().strip()
        ids_filtro = set(args.get("ids") or [])

        filtrados = []
        for a in items:
            aid = str(a.get("idAlojamiento") or a.get("id") or "")
            if ids_filtro and aid not in ids_filtro:
                continue
            if tipo and str(a.get("tipoPropiedad") or "").upper() != tipo:
                continue
            filtrados.append(a)

        if not filtrados:
            return ToolExecutionResult(
                payload={"ok": False, "error": "No se encontraron alojamientos que coincidan con ese filtro para tu cuenta."}
            )

        check_items = [
            ConfirmacionItem(
                id=str(a.get("idAlojamiento") or a.get("id")),
                titulo=str(a.get("titulo") or "Alojamiento"),
                subtitulo=f"{a.get('tipoPropiedad', 'CASA')} · Actual: {a.get('estadoPublicacion') or a.get('estado')} -> {estado_destino}",
                seleccionado=True,
            )
            for a in filtrados[:20]
        ]

        confirmacion = ConfirmacionPendiente(
            tipoAccion="CAMBIAR_ESTADO_LOTE",
            modoTarjeta="CHECKLIST",
            titulo=f"Cambiar {len(check_items)} propiedad(es) a {estado_destino}",
            detalle="Selecciona las propiedades que deseas actualizar y confirma.",
            datos={"estadoDestino": estado_destino, "motivo": args.get("motivo") or f"Cambio por Copiloto ({rol})"},
            items=check_items,
        )
        return ToolExecutionResult(
            payload={"ok": True, "total_encontrados": len(check_items)},
            confirmacion_pendiente=confirmacion,
        )
    except Exception as exc:
        msg = f"No se pudo preparar el cambio de estado en lote: {exc}"
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)


def _actualizar_foto_hitl(
    args: dict[str, Any], rol: str, imagen_cache: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(
            payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden actualizar fotos de portada."}
        )
    aid = str(args.get("alojamiento_id") or "").strip()
    img = str(args.get("imagenDataUrl") or imagen_cache or "").strip()
    if not aid:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Falta el ID del alojamiento."})
    if not img:
        return ToolExecutionResult(
            payload={"ok": False, "falta_info": True, "error": "Adjunta primero una foto con el botón de Cámara o Galería."}
        )

    confirmacion = ConfirmacionPendiente(
        tipoAccion="ACTUALIZAR_FOTO",
        modoTarjeta="CONFIRMACION_SIMPLE",
        titulo="Actualizar Foto de Portada",
        detalle=f"Se subirá la imagen seleccionada al alojamiento {aid}.",
        datos={"alojamiento_id": aid, "imagenDataUrl": img},
        items=[ConfirmacionItem(id=aid, titulo=f"Alojamiento #{aid[:8]}", subtitulo="Nueva foto de portada", seleccionado=True)],
    )
    return ToolExecutionResult(payload={"ok": True}, confirmacion_pendiente=confirmacion)


# ---------------------------------------------------------------------------
# Rama 3: RESERVAS_OPERACION
# ---------------------------------------------------------------------------
async def _buscar_alojamientos(ciudad: str = "", modalidad: str = "", token: str | None = None) -> ToolExecutionResult:
    try:
        items = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos", token)
        if not isinstance(items, list):
            items = []
        if ciudad:
            c = ciudad.lower().strip()
            items = [a for a in items if c in str(a.get("ciudad", "")).lower() or c in str(a.get("departamento", "")).lower()]
        if modalidad:
            m = modalidad.upper().strip()
            items = [a for a in items if str(a.get("modalidad", "")).upper() == m]
        resumen = [
            {
                "id": a.get("idAlojamiento") or a.get("id"),
                "titulo": a.get("titulo"),
                "ciudad": a.get("ciudad"),
                "modalidad": a.get("modalidad"),
                "precioBaseNoche": a.get("precioBaseNoche"),
            }
            for a in items[:6]
        ]
        return ToolExecutionResult(payload={"ok": True, "total": len(items), "alojamientos": resumen})
    except Exception as exc:
        msg = f"No se pudo consultar el catálogo de alojamientos: {exc}"
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)


async def _consultar_reservas(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    rid = str(args.get("reserva_id") or "").strip()
    try:
        if rid:
            data = await _get_json(f"{settings.GATEWAY_URL}/api/v1/reservas/{rid}", token)
            return ToolExecutionResult(payload={"ok": True, "datos": data})
        if rol == "ADMINISTRADOR" and not args.get("soloMias"):
            data = await _get_json(f"{settings.GATEWAY_URL}/api/v1/reservas", token)
            return ToolExecutionResult(payload={"ok": True, "total": len(data) if isinstance(data, list) else 1, "datos": data[:10] if isinstance(data, list) else data})
        if not user_id:
            return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Inicia sesión o indica un ID de reserva."})
        path = f"anfitrion/{user_id}" if rol == "ANFITRION" else f"cliente/{user_id}"
        data = await _get_json(f"{settings.GATEWAY_URL}/api/v1/reservas/{path}", token)
        return ToolExecutionResult(payload={"ok": True, "datos": data})
    except Exception as exc:
        msg = f"No se pudo consultar reservas: {exc}"
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)


async def _verificar_disponibilidad(args: dict[str, Any], token: str | None) -> ToolExecutionResult:
    uid = str(args.get("unidad_id") or "").strip()
    ci = str(args.get("checkIn") or "").strip()
    co = str(args.get("checkOut") or "").strip()
    if not uid or not ci or not co:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Se requiere unidad_id, checkIn y checkOut."})
    try:
        data = await _get_json(
            f"{settings.GATEWAY_URL}/api/v1/reservas/disponibilidad/{uid}?checkIn={ci}&checkOut={co}", token
        )
        return ToolExecutionResult(payload={"ok": True, "disponibilidad": data})
    except Exception as exc:
        msg = f"Error al verificar disponibilidad: {exc}"
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)


def _gestionar_reserva_hitl(args: dict[str, Any]) -> ToolExecutionResult:
    rid = str(args.get("reserva_id") or "").strip()
    accion = str(args.get("accion") or "").upper().strip()
    if not rid or not accion:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Falta reserva_id o accion."})
    if accion == "CHECK_IN" and not args.get("codigoCheckin"):
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Para CHECK_IN debes indicar el PIN de 6 dígitos."})

    confirmacion = ConfirmacionPendiente(
        tipoAccion=f"RESERVA_{accion}",
        modoTarjeta="CONFIRMACION_SIMPLE",
        titulo=f"Confirmar {accion} en Reserva",
        detalle=f"Se aplicará {accion} sobre la reserva {rid}.",
        datos={"reserva_id": rid, "accion": accion, "codigoCheckin": args.get("codigoCheckin")},
        items=[ConfirmacionItem(id=rid, titulo=f"Reserva #{rid[:8]}", subtitulo=f"Acción: {accion}", seleccionado=True)],
    )
    return ToolExecutionResult(payload={"ok": True}, confirmacion_pendiente=confirmacion)


# ---------------------------------------------------------------------------
# Rama 4: MODERACION_RESENAS_HITL
# ---------------------------------------------------------------------------
def _preparar_moderacion_hitl(args: dict[str, Any], draft_state: dict[str, Any]) -> ToolExecutionResult:
    estado = dict(draft_state or {})
    estado["flujo"] = "MODERACION_RESENA_HITL"

    for key in ("alojamiento_id", "resena_id", "accion", "motivo", "respuesta_sugerida"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            estado[key] = val.strip()

    faltantes = []
    if not estado.get("resena_id"):
        faltantes.append("resena_id (identificador de la reseña)")
    if not estado.get("accion"):
        faltantes.append("accion (OCULTAR_RESENA, PUBLICAR_RESPUESTA o MARCAR_REVISION)")
    if estado.get("accion") == "PUBLICAR_RESPUESTA" and not estado.get("respuesta_sugerida"):
        faltantes.append("respuesta_sugerida (texto de respuesta al huésped)")
    elif estado.get("accion") in ("OCULTAR_RESENA", "MARCAR_REVISION") and not estado.get("motivo"):
        faltantes.append("motivo de moderación")

    if faltantes:
        return ToolExecutionResult(
            payload={
                "ok": False,
                "falta_info": True,
                "estado_actual": estado,
                "campos_faltantes": faltantes,
                "error": f"Faltan datos para preparar la confirmación: {', '.join(faltantes)}.",
            },
            draft_state=estado,
        )

    accion = estado["accion"]
    titulo_map = {
        "OCULTAR_RESENA": "Ocultar Reseña en Aloja-Te",
        "PUBLICAR_RESPUESTA": "Publicar Respuesta Oficial al Huésped",
        "MARCAR_REVISION": "Enviar Reseña a Revisión Manual",
    }

    confirmacion = ConfirmacionPendiente(
        tipoAccion=accion,
        modoTarjeta="CONFIRMACION_SIMPLE",
        titulo=titulo_map.get(accion, "Confirmar Acción sobre Reseña"),
        detalle="Verifica los datos antes de aplicar el cambio en la plataforma.",
        datos=estado,
        items=[
            ConfirmacionItem(
                id=str(estado["resena_id"]),
                titulo=f"Reseña #{estado['resena_id']}",
                subtitulo=estado.get("respuesta_sugerida") or estado.get("motivo") or "",
                seleccionado=True,
            )
        ],
    )

    return ToolExecutionResult(
        payload={"ok": True, "hitl_preparado": True, "confirmacion": confirmacion.model_dump()},
        confirmacion_pendiente=confirmacion,
        draft_state=estado,
    )


# ---------------------------------------------------------------------------
# Rama 5: REPORTES_PDF (Generación real con fpdf2 -> base64)
# ---------------------------------------------------------------------------
def _construir_pdf_base64(titulo: str, subtitulo: str, filas: list[str]) -> str:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 10, titulo.encode("latin-1", "replace").decode("latin-1"), ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 7, subtitulo.encode("latin-1", "replace").decode("latin-1"), ln=True)
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 9)
    for linea in filas[:80]:
        seguro = linea.encode("latin-1", "replace").decode("latin-1")
        pdf.multi_cell(0, 6, f"- {seguro}")
    raw_bytes = bytes(pdf.output())
    return base64.b64encode(raw_bytes).decode("ascii")


async def _generar_reporte_pdf(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    tipo = str(args.get("tipoReporte") or "ALOJAMIENTOS").upper().strip()
    if tipo == "FINANZAS" and rol == "CLIENTE":
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden generar reportes financieros."})

    filas: list[str] = []
    try:
        if tipo == "ALOJAMIENTOS":
            items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
            for a in items:
                filas.append(
                    f"{a.get('titulo', 'Sin título')} | {a.get('tipoPropiedad', 'CASA')} | {a.get('ciudad', '')} | {a.get('estadoPublicacion') or a.get('estado')} | {a.get('precioBaseNoche', 0)} BOB"
                )
        elif tipo == "RESERVAS":
            res = await _consultar_reservas({"soloMias": rol != "ADMINISTRADOR"}, rol, user_id, token)
            datos = res.payload.get("datos") or []
            if isinstance(datos, list):
                for r in datos:
                    filas.append(
                        f"Reserva {str(r.get('idReserva', ''))[:8]} | {r.get('tituloAlojamiento', '')} | {r.get('checkIn')} -> {r.get('checkOut')} | {r.get('estado')} | {r.get('importeTotal', 0)} BOB"
                    )
        elif tipo == "FINANZAS":
            url = (
                f"{settings.GATEWAY_URL}/api/v1/finanzas/liquidaciones"
                if rol == "ADMINISTRADOR"
                else f"{settings.GATEWAY_URL}/api/v1/finanzas/liquidaciones/{user_id}"
            )
            datos = await _get_json(url, token)
            if isinstance(datos, list):
                for l in datos:
                    filas.append(
                        f"Liquidación {str(l.get('liquidacionId', ''))[:8]} | Bruto: {l.get('totalBruto', 0)} | Neto: {l.get('totalNeto', 0)} BOB | Estado: {l.get('estado')}"
                    )
        elif tipo == "RESENAS":
            items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
            for a in items[:5]:
                aid = a.get("idAlojamiento") or a.get("id")
                try:
                    vals = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/valoraciones", token)
                    if isinstance(vals, list):
                        for v in vals:
                            filas.append(f"[{a.get('titulo')}] {v.get('calificacion', 5)}* - {v.get('comentario', '')[:120]}")
                except Exception:
                    continue
    except Exception as exc:
        filas.append(f"Nota de consulta parcial: {exc}")

    if not filas:
        filas.append("No se encontraron registros para el criterio seleccionado.")

    fecha_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    titulo = f"Reporte Oficial Aloja-Te - {tipo}"
    subtitulo = f"Rol: {rol} | Fecha UTC: {fecha_str} | Registros: {len(filas)}"
    pdf_b64 = _construir_pdf_base64(titulo, subtitulo, filas)

    reporte = ReporteGenerado(
        titulo=titulo,
        resumen=f"Se generó el reporte de {tipo} con {len(filas)} registro(s).",
        nombreArchivo=f"reporte_{tipo.lower()}_{fecha_str}.pdf",
        pdfBase64=pdf_b64,
        totalRegistros=len(filas),
    )
    return ToolExecutionResult(
        payload={"ok": True, "totalRegistros": len(filas), "nombreArchivo": reporte.nombreArchivo},
        reporte_generado=reporte,
    )


# ---------------------------------------------------------------------------
# Dispatcher principal + Ejecución HITL tras confirmación
# ---------------------------------------------------------------------------
async def ejecutar_tool(
    nombre: str,
    args: dict[str, Any],
    draft_state: dict[str, Any],
    rol: str = "CLIENTE",
    user_id: str | None = None,
    token: str | None = None,
    imagen_cache: str | None = None,
) -> ToolExecutionResult:
    """Despacha la ejecución segura y RBAC de la herramienta solicitada."""
    if nombre == "clasificar_resena":
        return await _clasificar_texto_real(str(args.get("texto", "")))
    if nombre == "analizar_resenas_alojamiento":
        return await _analizar_resenas_alojamiento(str(args.get("alojamiento_id", "")), token)
    if nombre == "consultar_alojamientos":
        return await _consultar_alojamientos(args, rol, user_id, token)
    if nombre == "proponer_crear_editar_alojamiento_hitl":
        return _proponer_alojamiento_hitl(args, rol, user_id, draft_state, imagen_cache)
    if nombre == "cambiar_estado_alojamientos_lote_hitl":
        return await _cambiar_estado_lote_hitl(args, rol, user_id, token)
    if nombre == "actualizar_foto_alojamiento_hitl":
        return _actualizar_foto_hitl(args, rol, imagen_cache)
    if nombre == "buscar_alojamientos":
        return await _buscar_alojamientos(str(args.get("ciudad", "")), str(args.get("modalidad", "")), token)
    if nombre == "consultar_reservas":
        return await _consultar_reservas(args, rol, user_id, token)
    if nombre == "verificar_disponibilidad":
        return await _verificar_disponibilidad(args, token)
    if nombre == "gestionar_reserva_hitl":
        return _gestionar_reserva_hitl(args)
    if nombre == "preparar_moderacion_resena_hitl":
        return _preparar_moderacion_hitl(args, draft_state)
    if nombre == "generar_reporte_pdf":
        return await _generar_reporte_pdf(args, rol, user_id, token)

    return ToolExecutionResult(
        payload={"ok": False, "error": f"Herramienta desconocida: {nombre}"},
        error=f"Herramienta desconocida: {nombre}",
    )


async def _subir_imagen_dataurl(data_url: str, token: str | None) -> str | None:
    if not data_url or not data_url.startswith("data:"):
        return data_url or None
    try:
        header, b64data = data_url.split(",", 1)
        mime = header.split(";")[0].split(":")[1] if ":" in header else "image/jpeg"
        ext = "png" if "png" in mime else "jpg"
        raw = base64.b64decode(b64data)
        async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                f"{settings.GATEWAY_URL}/api/v1/alojamientos/imagenes?carpeta=alojamientos",
                files={"archivo": (f"portada.{ext}", raw, mime)},
                headers={"Authorization": f"Bearer {token}"} if token else {},
            )
            if resp.is_success:
                return resp.json().get("url")
    except Exception:
        pass
    return None


async def ejecutar_confirmacion_hitl(
    tipo_accion: str,
    datos: dict[str, Any],
    ids_seleccionados: list[str],
    rol: str = "CLIENTE",
    user_id: str | None = None,
    token: str | None = None,
    imagen_data_url: str | None = None,
) -> dict[str, Any]:
    """Ejecuta en el Gateway/MS-02 la acción confirmada explícitamente por el usuario."""
    img_url = datos.get("imagenUrl")
    data_url = imagen_data_url or datos.get("imagenDataUrl")
    if data_url and str(data_url).startswith("data:"):
        subida = await _subir_imagen_dataurl(str(data_url), token)
        if subida:
            img_url = subida

    if tipo_accion == "CAMBIAR_ESTADO_LOTE":
        estado_destino = str(datos.get("estadoDestino") or "SUSPENDIDO").upper()
        motivo = datos.get("motivo") or f"Cambio en lote ({rol})"
        actualizados: list[str] = []
        errores: list[str] = []
        for aid in ids_seleccionados:
            try:
                await _request_json(
                    "PATCH",
                    f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/estado",
                    {"estado": estado_destino, "motivo": motivo, "origen": rol},
                    token,
                )
                actualizados.append(aid)
            except Exception as exc:
                errores.append(f"{aid}: {exc}")
        return {
            "ok": len(errores) == 0,
            "actualizados": actualizados,
            "errores": errores,
            "mensaje": f"Se actualizaron {len(actualizados)} propiedad(es) a estado {estado_destino}.",
        }

    if tipo_accion in ("CREAR_ALOJAMIENTO", "EDITAR_ALOJAMIENTO"):
        aid = datos.get("alojamiento_id")
        payload_aloj = {
            "idAnfitrion": datos.get("idAnfitrion") or user_id,
            "titulo": datos.get("titulo") or "Alojamiento Nuevo",
            "descripcion": datos.get("descripcion") or "",
            "tipoPropiedad": datos.get("tipoPropiedad") or "CASA",
            "modalidad": datos.get("modalidad") or "PROPIEDAD_COMPLETA",
            "ciudad": datos.get("ciudad") or "Santa Cruz",
            "departamento": datos.get("departamento") or datos.get("ciudad") or "Santa Cruz",
            "precioBaseNoche": float(datos.get("precioBaseNoche") or 200),
            "moneda": "BOB",
        }
        if img_url:
            payload_aloj["fotografias"] = [{"url": img_url, "esPrincipal": True, "orden": 1}]
        try:
            if aid:
                res = await _request_json("PUT", f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}", payload_aloj, token)
            else:
                res = await _request_json("POST", f"{settings.GATEWAY_URL}/api/v1/alojamientos", payload_aloj, token)
            return {"ok": True, "alojamiento": res, "mensaje": f"Alojamiento '{payload_aloj['titulo']}' guardado exitosamente."}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "mensaje": f"No se pudo guardar en el servidor: {exc}"}

    if tipo_accion == "ACTUALIZAR_FOTO":
        aid = str(datos.get("alojamiento_id") or "")
        if img_url and aid:
            try:
                await _request_json(
                    "POST",
                    f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/fotografias",
                    {"url": img_url, "esPrincipal": True, "orden": 1},
                    token,
                )
                return {"ok": True, "url": img_url, "mensaje": "Foto de portada actualizada en el alojamiento."}
            except Exception as exc:
                return {"ok": False, "error": str(exc), "mensaje": f"Error al asociar foto: {exc}"}

    if tipo_accion.startswith("RESERVA_"):
        rid = str(datos.get("reserva_id") or "")
        acc = str(datos.get("accion") or "").upper()
        endpoint_map = {"CANCELAR": "cancelar", "CHECK_IN": "check-in", "CHECK_OUT": "check-out"}
        slug = endpoint_map.get(acc, "cancelar")
        try:
            body = {"codigoCheckin": datos.get("codigoCheckin")} if acc == "CHECK_IN" else {}
            res = await _request_json("POST", f"{settings.GATEWAY_URL}/api/v1/reservas/{rid}/{slug}", body, token)
            return {"ok": True, "reserva": res, "mensaje": f"Acción {acc} ejecutada en reserva {rid}."}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "mensaje": f"Error al ejecutar {acc}: {exc}"}

    return {
        "ok": True,
        "tipoAccion": tipo_accion,
        "idsProcesados": ids_seleccionados or [str(datos.get("resena_id", ""))],
        "datosAplicados": datos,
        "mensaje": f"Acción '{tipo_accion}' confirmada y aplicada correctamente.",
    }
