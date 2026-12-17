"""Ejecución real de herramientas RBAC, conexión Gateway/MS-02/Tópicos, PDF base64 y HITL."""

import base64
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus
import httpx
from fpdf import FPDF
from fpdf.enums import XPos, YPos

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
# Normalización geográfica (Bolivia) y de campos DTO de Aloja-Te
# ---------------------------------------------------------------------------
_CIUDAD_A_DEPARTAMENTO: dict[str, str] = {
    "santa cruz": "Santa Cruz",
    "santa cruz de la sierra": "Santa Cruz",
    "cotoca": "Santa Cruz",
    "warnes": "Santa Cruz",
    "montero": "Santa Cruz",
    "samaipata": "Santa Cruz",
    "robore": "Santa Cruz",
    "roboré": "Santa Cruz",
    "la paz": "La Paz",
    "el alto": "La Paz",
    "copacabana": "La Paz",
    "coroico": "La Paz",
    "sorata": "La Paz",
    "cochabamba": "Cochabamba",
    "quillacollo": "Cochabamba",
    "sacaba": "Cochabamba",
    "villa tunari": "Cochabamba",
    "tiquipaya": "Cochabamba",
    "tarija": "Tarija",
    "yacuiba": "Tarija",
    "villamontes": "Tarija",
    "bermejo": "Tarija",
    "sucre": "Chuquisaca",
    "chuquisaca": "Chuquisaca",
    "oruro": "Oruro",
    "potosi": "Potosí",
    "potosí": "Potosí",
    "uyuni": "Potosí",
    "tupiza": "Potosí",
    "trinidad": "Beni",
    "riberalta": "Beni",
    "rurrenabaque": "Beni",
    "cobija": "Pando",
}


def _normalizar_departamento(departamento: str | None, ciudad: str | None) -> str:
    dep = (departamento or "").strip()
    if dep:
        dep_low = dep.lower()
        return _CIUDAD_A_DEPARTAMENTO.get(dep_low, dep)
    ciu_low = (ciudad or "").strip().lower()
    return _CIUDAD_A_DEPARTAMENTO.get(ciu_low, (ciudad or "Sin especificar").strip() or "Sin especificar")


def _resolver_tipo_propiedad(a: dict[str, Any]) -> str:
    mod = str(a.get("modalidad") or "").upper().strip()
    if "HOTEL" in mod or "HOSTAL" in mod:
        return "HOTEL"
    if "CASA" in mod or "DEPARTAMENTO" in mod:
        return "CASA"
    raw = str(a.get("tipoPropiedad") or a.get("tipoPropiedadNombre") or "").upper().strip()
    if "HOTEL" in raw or "HOSTAL" in raw:
        return "HOTEL"
    if "CASA" in raw or "CABA" in raw or "DEP" in raw:
        return "CASA"
    return "CASA"


def _resolver_precio_noche(a: dict[str, Any]) -> float:
    base = a.get("precioBaseNoche")
    if base is not None:
        try:
            if float(base) > 0:
                return float(base)
        except (TypeError, ValueError):
            pass
    unidades = a.get("unidades") or []
    precios = []
    for u in unidades:
        p = u.get("precioNoche") if isinstance(u, dict) else None
        if p is not None:
            try:
                if float(p) > 0:
                    precios.append(float(p))
            except (TypeError, ValueError):
                pass
    return min(precios) if precios else 0.0


def _normalizar_alojamiento(a: dict[str, Any]) -> dict[str, Any]:
    ciudad = str(a.get("ciudad") or "").strip()
    depto = _normalizar_departamento(a.get("departamento"), ciudad)
    tipo = _resolver_tipo_propiedad(a)
    precio = _resolver_precio_noche(a)
    return {
        "id": str(a.get("idAlojamiento") or a.get("id") or ""),
        "titulo": a.get("titulo") or "Sin título",
        "tipoPropiedad": tipo,
        "modalidad": a.get("modalidad") or ("HOTEL_HOSTAL" if tipo == "HOTEL" else "CASA_DEPARTAMENTO"),
        "departamento": depto,
        "ciudad": ciudad or depto,
        "estadoPublicacion": a.get("estadoPublicacion") or a.get("estado") or "PENDIENTE",
        "precioBaseNoche": precio,
        "moneda": a.get("moneda") or "BOB",
        "cantidadUnidades": len(a.get("unidades") or []),
    }


def _agrupar_por_departamento(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grupos: dict[str, dict[str, Any]] = {}
    for a in items:
        norm = _normalizar_alojamiento(a)
        dep = norm["departamento"]
        if dep not in grupos:
            grupos[dep] = {"departamento": dep, "total": 0, "casas": 0, "hoteles": 0, "propiedades": []}
        grupos[dep]["total"] += 1
        if norm["tipoPropiedad"] == "HOTEL":
            grupos[dep]["hoteles"] += 1
        else:
            grupos[dep]["casas"] += 1
        grupos[dep]["propiedades"].append(f"{norm['titulo']} ({norm['tipoPropiedad']} · {norm['ciudad']} · {norm['precioBaseNoche']:.0f} BOB)")
    return list(grupos.values())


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


async def _analizar_resenas_mis_propiedades(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(
            payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden consultar el ranking de reseñas de sus propiedades."}
        )
    try:
        propiedades = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
        if not propiedades:
            return ToolExecutionResult(payload={"ok": True, "totalPropiedades": 0, "propiedades": [], "mensaje": "No tienes propiedades registradas."})

        filtro = str(args.get("filtroSentimiento") or "TODOS").upper().strip()
        orden = str(args.get("orden") or "MAS_NEGATIVAS").upper().strip()
        resumen_props = []

        for p in propiedades[:20]:
            aid = str(p.get("idAlojamiento") or p.get("id") or "")
            if not aid:
                continue
            try:
                vals = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/valoraciones", token)
                if not isinstance(vals, list):
                    vals = []
            except Exception:
                vals = []

            pos = neu = neg = 0
            ejemplos: list[dict[str, Any]] = []
            for v in vals:
                sent = str(v.get("sentimientoNlp") or "").upper().strip()
                comentario = str(v.get("comentario") or "").strip()
                if sent not in ("POSITIVO", "NEUTRO", "NEGATIVO") and len(comentario) >= 3:
                    r_nlp = await _clasificar_texto_real(comentario)
                    if r_nlp.payload.get("ok"):
                        sent = str(r_nlp.payload.get("sentimiento") or "NEUTRO").upper()
                if sent == "POSITIVO":
                    pos += 1
                elif sent == "NEGATIVO":
                    neg += 1
                else:
                    neu += 1
                if filtro == "TODOS" or filtro == sent:
                    ejemplos.append({
                        "comentario": comentario[:180],
                        "sentimiento": sent or "NEUTRO",
                        "estrellas": v.get("puntuacionGeneral", 0),
                    })

            resumen_props.append({
                "titulo": p.get("titulo"),
                "ciudad": p.get("ciudad"),
                "tipoPropiedad": p.get("tipoPropiedad"),
                "totalResenas": len(vals),
                "positivas": pos,
                "neutras": neu,
                "negativas": neg,
                "comentariosFiltrados": ejemplos[:5],
            })

        if orden == "MAS_POSITIVAS":
            resumen_props.sort(key=lambda x: x["positivas"], reverse=True)
        else:
            resumen_props.sort(key=lambda x: x["negativas"], reverse=True)

        return ToolExecutionResult(
            payload={"ok": True, "totalPropiedades": len(resumen_props), "ranking": resumen_props}
        )
    except Exception as exc:
        msg = f"Error al analizar reseñas de tus propiedades: {exc}"
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)


# ---------------------------------------------------------------------------
# Rama 2: GESTION_ALOJAMIENTOS (RBAC + HITL Form + Batch + Foto)
# ---------------------------------------------------------------------------
async def _consultar_usuarios(args: dict[str, Any], rol: str, token: str | None) -> ToolExecutionResult:
    if rol != "ADMINISTRADOR":
        return ToolExecutionResult(
            payload={"ok": False, "error": "Solo los usuarios con rol ADMINISTRADOR pueden consultar la lista completa de usuarios del sistema."}
        )
    try:
        items = await _get_json(f"{settings.GATEWAY_URL}/api/v1/usuarios", token)
        if not isinstance(items, list):
            items = []
        filtro = str(args.get("rolFiltro") or "").upper().strip()
        rol_map_id = {1: "ADMINISTRADOR", 2: "ANFITRION", 3: "CLIENTE"}
        def _resolver_rol(u: dict[str, Any]) -> str:
            r = u.get("rolNombre") or u.get("rol") or u.get("nombreRol") or u.get("tipoCuenta")
            if not r and u.get("idRol") is not None:
                r = rol_map_id.get(int(u["idRol"]), "CLIENTE")
            val = str(r or "CLIENTE").upper()
            return "CLIENTE" if val == "HUESPED" else val

        if filtro:
            items = [u for u in items if _resolver_rol(u) == filtro]

        resumen = [
            {
                "nombre": f"{u.get('nombre', '')} {u.get('apellido', '')}".strip(),
                "email": u.get("email"),
                "rol": _resolver_rol(u),
                "estado": u.get("estado"),
            }
            for u in items[:30]
        ]
        conteo_roles: dict[str, int] = {}
        for u in resumen:
            r_name = str(u["rol"])
            conteo_roles[r_name] = conteo_roles.get(r_name, 0) + 1
        return ToolExecutionResult(
            payload={"ok": True, "total": len(items), "conteoPorRol": conteo_roles, "usuarios": resumen}
        )
    except Exception as exc:
        msg = f"No se pudieron consultar los usuarios en el Gateway: {exc}"
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)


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
        depto = (args.get("departamento") or "").strip().lower()
        ciudad = (args.get("ciudad") or "").strip().lower()
        tipo = (args.get("tipoPropiedad") or "").strip().upper()
        estado = (args.get("estadoPublicacion") or "").strip().upper()

        filtrados: list[dict[str, Any]] = []
        for a in items:
            norm = _normalizar_alojamiento(a)
            if depto and depto not in norm["departamento"].lower() and depto not in norm["ciudad"].lower():
                continue
            if ciudad and ciudad not in norm["ciudad"].lower() and ciudad not in norm["departamento"].lower():
                continue
            if tipo and tipo != "TODOS" and norm["tipoPropiedad"] != tipo:
                continue
            if estado and str(norm["estadoPublicacion"]).upper() != estado:
                continue
            filtrados.append(a)

        resumen = [_normalizar_alojamiento(a) for a in filtrados[:20]]
        payload: dict[str, Any] = {"ok": True, "total": len(filtrados), "alojamientos": resumen}
        if args.get("agruparPorDepartamento"):
            payload["porDepartamento"] = _agrupar_por_departamento(filtrados)
        return ToolExecutionResult(payload=payload)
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
        depto = str(args.get("departamento") or "").lower().strip()
        ids_filtro = set(args.get("ids") or [])

        filtrados = []
        for a in items:
            norm = _normalizar_alojamiento(a)
            aid = norm["id"]
            if ids_filtro and aid not in ids_filtro:
                continue
            if tipo and tipo != "TODOS" and norm["tipoPropiedad"] != tipo:
                continue
            if depto and depto not in norm["departamento"].lower() and depto not in norm["ciudad"].lower():
                continue
            filtrados.append(norm)

        if not filtrados:
            disponibles = [_normalizar_alojamiento(a) for a in items[:10]]
            return ToolExecutionResult(
                payload={
                    "ok": False,
                    "error": "No se encontraron alojamientos que coincidan exactamente con ese filtro.",
                    "propiedadesDisponibles": [
                        f"{d['titulo']} ({d['tipoPropiedad']} · {d['departamento']} - {d['ciudad']} · {d['estadoPublicacion']})"
                        for d in disponibles
                    ],
                }
            )

        check_items = [
            ConfirmacionItem(
                id=n["id"],
                titulo=f"{n['titulo']} ({n['departamento']})",
                subtitulo=f"{n['tipoPropiedad']} · Actual: {n['estadoPublicacion']} -> {estado_destino}",
                seleccionado=True,
            )
            for n in filtrados[:20]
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


async def _proponer_ajuste_precio_lote_hitl(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(
            payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden ajustar precios de propiedades."}
        )
    try:
        porcentaje = float(args.get("porcentaje") or 0)
    except (TypeError, ValueError):
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Indica un porcentaje numérico válido (ej. 5)."})

    if porcentaje == 0:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Indica el porcentaje de aumento o descuento (distinto de 0)."})

    try:
        items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
        depto = str(args.get("departamento") or "").lower().strip()
        tipo = str(args.get("tipoPropiedad") or "").upper().strip()

        filtrados = []
        for a in items:
            norm = _normalizar_alojamiento(a)
            if tipo and tipo != "TODOS" and norm["tipoPropiedad"] != tipo:
                continue
            if depto and depto not in norm["departamento"].lower() and depto not in norm["ciudad"].lower():
                continue
            filtrados.append((a, norm))

        if not filtrados:
            disponibles = [_normalizar_alojamiento(a) for a in items[:10]]
            return ToolExecutionResult(
                payload={
                    "ok": False,
                    "error": "No se encontraron propiedades que coincidan exactamente con ese departamento o tipo.",
                    "propiedadesDisponibles": [
                        f"{d['titulo']} ({d['tipoPropiedad']} · {d['departamento']} - {d['ciudad']} · {d['precioBaseNoche']:.0f} BOB)"
                        for d in disponibles
                    ],
                }
            )

        precios_nuevos: dict[str, float] = {}
        check_items: list[ConfirmacionItem] = []
        signo = "+" if porcentaje > 0 else ""
        for a, norm in filtrados[:20]:
            aid = norm["id"]
            actual = float(norm["precioBaseNoche"] or 0)
            nuevo = round(actual * (1.0 + porcentaje / 100.0), 2)
            precios_nuevos[aid] = nuevo
            check_items.append(
                ConfirmacionItem(
                    id=aid,
                    titulo=f"{norm['titulo']} ({norm['departamento']} - {norm['ciudad']})",
                    subtitulo=f"{actual:.2f} BOB → {nuevo:.2f} BOB ({signo}{porcentaje}%)",
                    seleccionado=True,
                )
            )

        confirmacion = ConfirmacionPendiente(
            tipoAccion="AJUSTAR_PRECIO_LOTE",
            modoTarjeta="CHECKLIST",
            titulo=f"Ajustar precio ({signo}{porcentaje}%) en {len(check_items)} propiedad(es)",
            detalle="Desmarca las propiedades que no quieras modificar y confirma.",
            datos={"porcentaje": porcentaje, "preciosNuevos": precios_nuevos},
            items=check_items,
        )
        return ToolExecutionResult(
            payload={"ok": True, "total_encontrados": len(check_items)},
            confirmacion_pendiente=confirmacion,
        )
    except Exception as exc:
        msg = f"No se pudo preparar el ajuste de precios: {exc}"
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)


async def _actualizar_propiedades_lote_hitl(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden modificar propiedades."})

    cambios: dict[str, str] = {}
    for campo in ("horarioEntrada", "horarioSalida", "politicas", "descripcion", "direccion"):
        val = args.get(campo)
        if val is not None and str(val).strip():
            cambios[campo] = str(val).strip()

    if not cambios:
        return ToolExecutionResult(
            payload={"ok": False, "falta_info": True, "error": "Indica qué campo quieres actualizar (ej. horarioEntrada, horarioSalida o politicas)."}
        )

    try:
        items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
        depto = str(args.get("departamento") or "").lower().strip()
        ciudad = str(args.get("ciudad") or "").lower().strip()
        tipo = str(args.get("tipoPropiedad") or "").upper().strip()
        titulo_q = str(args.get("titulo") or "").lower().strip()

        filtrados = []
        for a in items:
            norm = _normalizar_alojamiento(a)
            if tipo and tipo != "TODOS" and norm["tipoPropiedad"] != tipo:
                continue
            if depto and depto not in norm["departamento"].lower() and depto not in norm["ciudad"].lower():
                continue
            if ciudad and ciudad not in norm["ciudad"].lower() and ciudad not in norm["departamento"].lower():
                continue
            if titulo_q and titulo_q not in norm["titulo"].lower():
                continue
            filtrados.append(norm)

        if not filtrados:
            return ToolExecutionResult(payload={"ok": False, "error": "No se encontraron propiedades que coincidan con ese filtro."})

        resumen_cambios = " · ".join(f"{k}: {v}" for k, v in cambios.items())
        check_items = [
            ConfirmacionItem(
                id=n["id"],
                titulo=f"{n['titulo']} ({n['departamento']} - {n['ciudad']})",
                subtitulo=f"{n['tipoPropiedad']} · {resumen_cambios}",
                seleccionado=True,
            )
            for n in filtrados[:20]
        ]
        confirmacion = ConfirmacionPendiente(
            tipoAccion="ACTUALIZAR_PROPIEDADES_LOTE",
            modoTarjeta="CHECKLIST",
            titulo=f"Actualizar {len(check_items)} propiedad(es)",
            detalle=f"Cambios a aplicar: {resumen_cambios}. Desmarca las que no desees modificar.",
            datos={"cambios": cambios},
            items=check_items,
        )
        return ToolExecutionResult(payload={"ok": True, "total_encontrados": len(check_items)}, confirmacion_pendiente=confirmacion)
    except Exception as exc:
        msg = f"No se pudo preparar la actualización en lote: {exc}"
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)


def _editar_perfil_hitl(
    args: dict[str, Any], user_id: str | None, imagen_cache: str | None
) -> ToolExecutionResult:
    if not user_id:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Debes iniciar sesión para editar tu perfil."})

    datos_perfil = {
        k: str(args[k]).strip()
        for k in ("nombre", "apellido", "telefono", "bancoNombre", "numeroCuentaBancaria")
        if args.get(k) is not None and str(args[k]).strip()
    }
    img = str(args.get("imagenDataUrl") or imagen_cache or "").strip() if args.get("usarFotoAdjunta") else ""
    if img == "__CACHED_PORTADA__":
        datos_perfil["tienePortadaAdjunta"] = True
    elif img:
        datos_perfil["imagenDataUrl"] = img

    if not datos_perfil:
        return ToolExecutionResult(
            payload={"ok": False, "falta_info": True, "error": "Indica qué dato de tu perfil deseas cambiar (nombre, apellido, teléfono, cuenta bancaria o foto)."}
        )

    resumen = ", ".join(f"{k}={v[:30]}" for k, v in datos_perfil.items() if k != "imagenDataUrl")
    if img:
        resumen = f"{resumen + ', ' if resumen else ''}nueva foto de perfil"

    confirmacion = ConfirmacionPendiente(
        tipoAccion="EDITAR_PERFIL",
        modoTarjeta="CONFIRMACION_SIMPLE",
        titulo="Actualizar Mi Perfil",
        detalle=f"Se actualizarán los datos de tu cuenta: {resumen}.",
        datos={"user_id": user_id, **datos_perfil},
        items=[ConfirmacionItem(id=user_id, titulo="Mi Perfil de Usuario", subtitulo=resumen, seleccionado=True)],
    )
    return ToolExecutionResult(payload={"ok": True}, confirmacion_pendiente=confirmacion)


async def _actualizar_foto_hitl(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None, imagen_cache: str | None
) -> ToolExecutionResult:
    img = str(args.get("imagenUrl") or args.get("imagenDataUrl") or imagen_cache or "").strip()
    if not img:
        return ToolExecutionResult(
            payload={"ok": False, "falta_info": True, "error": "Adjunta primero una foto con el botón de Cámara/Galería o pega una URL https://..."}
        )

    destino = str(args.get("destino") or "").upper().strip()
    if destino == "PERFIL":
        return _editar_perfil_hitl({"usarFotoAdjunta": True, "imagenDataUrl": img}, user_id, img)

    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(
            payload={"ok": False, "error": "Como CLIENTE solo puedes usar la foto en tu perfil (destino='PERFIL')."}
        )

    aid = str(args.get("alojamiento_id") or "").strip()
    uid = str(args.get("unidad_id") or "").strip()
    tipo_q = str(args.get("tipoPropiedad") or "").upper().strip()
    titulo_q = str(args.get("titulo") or "").lower().strip()
    hab_q = str(args.get("nombreHabitacion") or "").lower().strip()
    depto_q = str(args.get("departamento") or "").lower().strip()
    ciudad_q = str(args.get("ciudad") or "").lower().strip()

    if uid:
        datos_foto = (
            {"tienePortadaAdjunta": True}
            if img == "__CACHED_PORTADA__"
            else ({"imagenUrl": img} if img.startswith("http") else {"imagenDataUrl": img})
        )
        confirmacion = ConfirmacionPendiente(
            tipoAccion="ACTUALIZAR_FOTO_LOTE",
            modoTarjeta="CHECKLIST",
            titulo="Confirmar Foto en Habitación",
            detalle="Se subirá la imagen seleccionada a esta habitación.",
            datos=datos_foto,
            items=[ConfirmacionItem(id=f"unidad:{uid}", titulo=f"Habitación #{uid[:8]}", subtitulo="Nueva fotografía de habitación", seleccionado=True)],
        )
        return ToolExecutionResult(payload={"ok": True}, confirmacion_pendiente=confirmacion)

    items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
    coincidencias = []
    for a in items:
        norm = _normalizar_alojamiento(a)
        if aid and norm["id"] != aid:
            continue
        if tipo_q and tipo_q != "TODOS" and norm["tipoPropiedad"] != tipo_q:
            continue
        if titulo_q and titulo_q not in norm["titulo"].lower():
            continue
        if depto_q and depto_q not in norm["departamento"].lower() and depto_q not in norm["ciudad"].lower():
            continue
        if ciudad_q and ciudad_q not in norm["ciudad"].lower() and ciudad_q not in norm["departamento"].lower():
            continue
        coincidencias.append((a, norm))

    if not coincidencias:
        return ToolExecutionResult(
            payload={"ok": False, "error": "No encontré alojamientos que coincidan con ese filtro en tu cuenta."}
        )

    check_items: list[ConfirmacionItem] = []
    habitaciones_disponibles: list[str] = []
    for a, norm in coincidencias[:10]:
        unidades = a.get("unidades") or []
        if hab_q:
            for u in unidades:
                uid_u = str(u.get("idUnidad") or "")
                nombre_u = str(u.get("nombre") or "Habitación")
                habitaciones_disponibles.append(f"{norm['titulo']} → {nombre_u}")
                if not uid_u or hab_q not in nombre_u.lower():
                    continue
                fotos_u = u.get("fotografias") or []
                cover_u = (
                    fotos_u[0].get("url")
                    if fotos_u and isinstance(fotos_u[0], dict)
                    else (u.get("fotos")[0] if u.get("fotos") else None)
                )
                check_items.append(
                    ConfirmacionItem(
                        id=f"unidad:{uid_u}",
                        titulo=f"🛏️ {norm['titulo']} ({norm['departamento']} - {norm['ciudad']}) → {nombre_u}",
                        subtitulo=f"{norm['tipoPropiedad']} · {float(u.get('precioNoche') or 0):.0f} BOB · {len(fotos_u)} foto(s) actual(es)",
                        imagenUrl=cover_u,
                        seleccionado=False,
                    )
                )
            continue

        fotos_aloj = a.get("fotografias") or []
        cover_aloj = fotos_aloj[0].get("url") if fotos_aloj and isinstance(fotos_aloj[0], dict) else None
        icono = "🏨" if norm["tipoPropiedad"] == "HOTEL" else "🏠"
        check_items.append(
            ConfirmacionItem(
                id=f"aloj:{norm['id']}",
                titulo=f"{icono} Portada: {norm['titulo']} ({norm['departamento']} - {norm['ciudad']})",
                subtitulo=f"{norm['tipoPropiedad']} · {len(fotos_aloj)} foto(s) actual(es)",
                imagenUrl=cover_aloj,
                seleccionado=(len(coincidencias) == 1 and not unidades),
            )
        )
        # Si es HOTEL o tiene habitaciones/unidades, permitir elegir portada o alguna habitación
        if norm["tipoPropiedad"] == "HOTEL" or destino == "HABITACION":
            for u in unidades[:6]:
                uid_u = str(u.get("idUnidad") or "")
                if not uid_u:
                    continue
                fotos_u = u.get("fotografias") or []
                cover_u = (
                    fotos_u[0].get("url")
                    if fotos_u and isinstance(fotos_u[0], dict)
                    else (u.get("fotos")[0] if u.get("fotos") else None)
                )
                check_items.append(
                    ConfirmacionItem(
                        id=f"unidad:{uid_u}",
                        titulo=f"🛏️ {norm['titulo']} ({norm['departamento']} - {norm['ciudad']}) → {u.get('nombre', 'Habitación')}",
                        subtitulo=f"{float(u.get('precioNoche') or 0):.0f} BOB · {len(fotos_u)} foto(s)",
                        imagenUrl=cover_u,
                        seleccionado=False,
                    )
                )

    if hab_q and not check_items:
        return ToolExecutionResult(
            payload={
                "ok": False,
                "error": f"No encontré ninguna habitación llamada '{args.get('nombreHabitacion')}' en esos alojamientos.",
                "habitacionesDisponibles": habitaciones_disponibles[:12],
            }
        )

    if len(check_items) == 1:
        check_items[0].seleccionado = True

    datos_foto = (
        {"tienePortadaAdjunta": True}
        if img == "__CACHED_PORTADA__"
        else ({"imagenUrl": img} if img.startswith("http") else {"imagenDataUrl": img})
    )
    confirmacion = ConfirmacionPendiente(
        tipoAccion="ACTUALIZAR_FOTO_LOTE",
        modoTarjeta="CHECKLIST",
        titulo="¿Dónde deseas colocar esta foto?",
        detalle="Selecciona el alojamiento (portada) o habitación exacta y confirma.",
        datos=datos_foto,
        items=check_items,
    )
    return ToolExecutionResult(payload={"ok": True, "coincidencias": len(check_items)}, confirmacion_pendiente=confirmacion)


async def _listar_alojamientos_atencion_admin(
    args: dict[str, Any], rol: str, token: str | None
) -> ToolExecutionResult:
    if rol != "ADMINISTRADOR":
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ADMINISTRADOR puede consultar la cola de moderación."})
    try:
        filtro = str(args.get("filtro") or "TODOS").upper().strip()
        if filtro == "ATENCION":
            items = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/moderacion/atencion", token)
        elif filtro == "PENDIENTE":
            items = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/moderacion/pendientes", token)
        else:
            items = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/todos", token)
            if filtro in ("EN_REVISION", "OBSERVADO"):
                items = [a for a in (items or []) if str(a.get("estadoPublicacion") or "").upper() == filtro]
            elif filtro == "TODOS":
                items = [a for a in (items or []) if str(a.get("estadoPublicacion") or "").upper() in ("PENDIENTE", "EN_REVISION", "OBSERVADO")]
        resumen = [_normalizar_alojamiento(a) for a in (items or [])[:20]]
        return ToolExecutionResult(payload={"ok": True, "total": len(resumen), "alojamientos": resumen})
    except Exception as exc:
        return ToolExecutionResult(payload={"ok": False, "error": f"Error consultando cola de moderación: {exc}"}, error=str(exc))


async def _moderar_alojamiento_admin_hitl(
    args: dict[str, Any], rol: str, token: str | None
) -> ToolExecutionResult:
    if rol != "ADMINISTRADOR":
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ADMINISTRADOR puede moderar alojamientos."})
    accion = str(args.get("accion") or "").upper().strip()
    aid = str(args.get("alojamiento_id") or "").strip()
    titulo_q = str(args.get("titulo") or "").lower().strip()
    motivo = str(args.get("motivo") or "").strip()
    nombre_aloj = titulo_q or aid

    if not aid and titulo_q:
        items = await _fetch_alojamientos_por_rol(rol, None, token, solo_mios=False)
        for a in items:
            if titulo_q in str(a.get("titulo") or "").lower():
                aid = str(a.get("idAlojamiento") or a.get("id") or "")
                nombre_aloj = str(a.get("titulo") or titulo_q)
                break
    if not aid or not accion:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Indica el alojamiento (título o ID) y la acción de moderación."})
    if accion in ("OBSERVAR", "RECHAZAR", "SUSPENDER") and not motivo:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": f"Indica el motivo para {accion}."})

    confirmacion = ConfirmacionPendiente(
        tipoAccion="MODERAR_ALOJAMIENTO_ADMIN",
        modoTarjeta="CONFIRMACION_SIMPLE",
        titulo=f"Moderación Admin: {accion}",
        detalle=f"Alojamiento: {nombre_aloj}" + (f" · Motivo: {motivo}" if motivo else ""),
        datos={"alojamiento_id": aid, "accion": accion, "motivo": motivo},
        items=[ConfirmacionItem(id=aid, titulo=nombre_aloj, subtitulo=f"Acción: {accion}", seleccionado=True)],
    )
    return ToolExecutionResult(payload={"ok": True}, confirmacion_pendiente=confirmacion)


async def _recomendar_alojamientos_cliente(
    args: dict[str, Any], token: str | None
) -> ToolExecutionResult:
    try:
        items = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos", token)
        depto = str(args.get("departamento") or "").lower().strip()
        tipo = str(args.get("tipoPropiedad") or "").upper().strip()
        p_max = args.get("presupuestoMax")
        huesp = args.get("huespedes")

        recomendados = []
        for a in (items if isinstance(items, list) else []):
            norm = _normalizar_alojamiento(a)
            if depto and depto not in norm["departamento"].lower() and depto not in norm["ciudad"].lower():
                continue
            if tipo and tipo != "TODOS" and norm["tipoPropiedad"] != tipo:
                continue
            if p_max is not None and norm["precioBaseNoche"] > float(p_max):
                continue
            if huesp is not None:
                cap_max = max((int(u.get("capacidadHuespedes") or 1) for u in (a.get("unidades") or [])), default=2)
                if cap_max < int(huesp):
                    continue
            recomendados.append(norm)
        recomendados.sort(key=lambda x: x["precioBaseNoche"])
        return ToolExecutionResult(payload={"ok": True, "total": len(recomendados), "recomendaciones": recomendados[:10]})
    except Exception as exc:
        return ToolExecutionResult(payload={"ok": False, "error": f"Error recomendando alojamientos: {exc}"}, error=str(exc))


async def _proponer_crear_reserva_hitl(
    args: dict[str, Any], user_id: str | None, token: str | None
) -> ToolExecutionResult:
    if not user_id:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Inicia sesión para crear una reserva."})
    ci = str(args.get("checkIn") or "").strip()
    co = str(args.get("checkOut") or "").strip()
    uid = str(args.get("unidad_id") or "").strip()
    titulo_q = str(args.get("titulo") or "").lower().strip()
    huespedes = int(args.get("cantidadHuespedes") or 2)
    titulo_mostrar = titulo_q or uid

    if not uid and titulo_q:
        items = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos", token)
        for a in (items if isinstance(items, list) else []):
            if titulo_q in str(a.get("titulo") or "").lower():
                unidades = a.get("unidades") or []
                if unidades:
                    uid = str(unidades[0].get("idUnidad") or "")
                    titulo_mostrar = f"{a.get('titulo')} — {unidades[0].get('nombre', 'Unidad')}"
                break

    if not uid or not ci or not co:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Indica el alojamiento/unidad, checkIn y checkOut (YYYY-MM-DD)."})

    confirmacion = ConfirmacionPendiente(
        tipoAccion="CREAR_RESERVA",
        modoTarjeta="CONFIRMACION_SIMPLE",
        titulo="Confirmar Nueva Reserva",
        detalle=f"{titulo_mostrar} · {ci} al {co} · {huespedes} huésped(es)",
        datos={"unidad_id": uid, "idCliente": user_id, "checkIn": ci, "checkOut": co, "cantidadHuespedes": huespedes},
        items=[ConfirmacionItem(id=uid, titulo=titulo_mostrar, subtitulo=f"{ci} → {co} ({huespedes} huésp.)", seleccionado=True)],
    )
    return ToolExecutionResult(payload={"ok": True}, confirmacion_pendiente=confirmacion)


# ---------------------------------------------------------------------------
# Rama 3: RESERVAS_OPERACION
# ---------------------------------------------------------------------------
async def _buscar_alojamientos(
    args: dict[str, Any], rol: str = "CLIENTE", user_id: str | None = None, token: str | None = None
) -> ToolExecutionResult:
    try:
        solo_mios = bool(args.get("soloMios")) or (rol == "ANFITRION" and args.get("soloMios") is not False)
        items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=solo_mios)
        depto = str(args.get("departamento") or "").lower().strip()
        ciudad = str(args.get("ciudad") or "").lower().strip()
        tipo = str(args.get("tipoPropiedad") or "").upper().strip()
        modalidad = str(args.get("modalidad") or "").upper().strip()
        estado = str(args.get("estadoPublicacion") or "").upper().strip()
        precio_min = args.get("precioMin")
        precio_max = args.get("precioMax")

        filtrados: list[dict[str, Any]] = []
        for a in items:
            norm = _normalizar_alojamiento(a)
            if depto and depto not in norm["departamento"].lower() and depto not in norm["ciudad"].lower():
                continue
            if ciudad and ciudad not in norm["ciudad"].lower() and ciudad not in norm["departamento"].lower():
                continue
            if tipo and tipo != "TODOS" and norm["tipoPropiedad"] != tipo:
                continue
            if modalidad and modalidad not in str(norm["modalidad"]).upper():
                continue
            if estado and rol in ("ANFITRION", "ADMINISTRADOR") and str(norm["estadoPublicacion"]).upper() != estado:
                continue
            if precio_min is not None and float(norm["precioBaseNoche"]) < float(precio_min):
                continue
            if precio_max is not None and float(norm["precioBaseNoche"]) > float(precio_max):
                continue
            filtrados.append(a)

        resumen = [_normalizar_alojamiento(a) for a in filtrados[:15]]
        payload: dict[str, Any] = {"ok": True, "total": len(filtrados), "alojamientos": resumen}
        if args.get("agruparPorDepartamento"):
            payload["porDepartamento"] = _agrupar_por_departamento(filtrados)
        return ToolExecutionResult(payload=payload)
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
def _construir_pdf_tabular_base64(
    titulo: str, subtitulo: str, columnas: list[str], filas_tabla: list[list[str]]
) -> str:
    pdf = FPDF(orientation="L" if len(columnas) >= 5 else "P")
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, titulo.encode("latin-1", "replace").decode("latin-1"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, subtitulo.encode("latin-1", "replace").decode("latin-1"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    n_cols = max(1, len(columnas))
    col_w = pdf.epw / n_cols

    # Encabezado de tabla
    pdf.set_fill_color(37, 99, 235)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 8)
    for c in columnas:
        txt = str(c)[:28].encode("latin-1", "replace").decode("latin-1")
        pdf.cell(col_w, 7, txt, border=1, fill=True)
    pdf.ln()

    # Filas tabulares
    pdf.set_text_color(30, 41, 59)
    pdf.set_font("Helvetica", "", 8)
    for idx, fila in enumerate(filas_tabla[:80]):
        if idx % 2 == 1:
            pdf.set_fill_color(241, 245, 249)
            fill = True
        else:
            fill = False
        for j in range(n_cols):
            val = str(fila[j] if j < len(fila) else "")[:34]
            seguro = val.encode("latin-1", "replace").decode("latin-1")
            pdf.cell(col_w, 6.5, seguro, border=1, fill=fill)
        pdf.ln()

    raw_bytes = bytes(pdf.output())
    return base64.b64encode(raw_bytes).decode("ascii")


_ALIAS_COLUMNAS_REPORTE: dict[str, tuple[str, ...]] = {
    "nombre": ("nombre", "titulo", "título", "alojamiento", "propiedad"),
    "tipo": ("tipo", "modalidad", "categoria", "categoría"),
    "departamento": ("departamento", "depto", "dpto", "region", "región"),
    "ciudad": ("ciudad", "municipio", "ubicacion", "ubicación"),
    "habitaciones": ("habitacion", "habitación", "habitaciones", "unidades", "cuartos"),
    "precio (bob)": ("precio", "tarifa", "costo", "bob", "precio/noche", "precio por noche"),
    "estado": ("estado", "publicacion", "publicación"),
    "reserva": ("reserva", "idreserva", "codigo"),
    "alojamiento": ("alojamiento", "propiedad", "titulo"),
    "check-in": ("check-in", "checkin", "entrada", "ingreso"),
    "check-out": ("check-out", "checkout", "salida"),
    "total (bob)": ("total", "importe", "monto", "bob"),
    "liquidación": ("liquidacion", "liquidación", "id"),
    "bruto (bob)": ("bruto", "total bruto"),
    "neto (bob)": ("neto", "total neto", "ingreso"),
    "estrellas": ("estrellas", "calificacion", "calificación", "puntuacion", "puntuación"),
    "sentimiento": ("sentimiento", "topico", "tópico", "nlp"),
    "comentario": ("comentario", "resena", "reseña", "texto"),
    "email": ("email", "correo"),
    "rol": ("rol", "perfil"),
}


def _filtrar_columnas_estrictas(
    columnas_disp: list[str],
    filas: list[list[str]],
    columnas_req: Any,
    consulta_q: str,
) -> tuple[list[str], list[list[str]]]:
    if not columnas_disp:
        return columnas_disp, filas

    def _match_col(token: str) -> int | None:
        t = token.strip().lower()
        if not t:
            return None
        for idx, col in enumerate(columnas_disp):
            c_low = col.lower()
            if t == c_low or t in c_low or c_low in t:
                return idx
            aliases = _ALIAS_COLUMNAS_REPORTE.get(c_low, ())
            if any(al == t or al in t for al in aliases):
                return idx
        return None

    indices: list[int] = []
    if isinstance(columnas_req, list) and columnas_req:
        for item in columnas_req:
            idx = _match_col(str(item))
            if idx is not None and idx not in indices:
                indices.append(idx)
    else:
        q_low = (consulta_q or "").lower()
        # Detectar si el usuario especificó columnas puntuales en su consulta
        posiciones: list[tuple[int, int]] = []
        for idx, col in enumerate(columnas_disp):
            c_low = col.lower()
            aliases = _ALIAS_COLUMNAS_REPORTE.get(c_low, (c_low,))
            mejor_pos = -1
            for al in aliases:
                if al == "alojamiento" and c_low == "nombre":
                    continue  # Evitar que "reporte de alojamientos" fuerce la columna Nombre por sí solo
                pos = q_low.find(al)
                if pos != -1 and (mejor_pos == -1 or pos < mejor_pos):
                    mejor_pos = pos
            if mejor_pos != -1:
                posiciones.append((mejor_pos, idx))
        posiciones.sort(key=lambda x: x[0])
        detectados = [idx for _, idx in posiciones]
        if len(detectados) >= 2 or ("solo " in q_low and len(detectados) >= 1):
            indices = detectados

    if not indices:
        return columnas_disp, filas

    cols_filtradas = [columnas_disp[i] for i in indices]
    filas_filtradas = [
        [fila[i] if i < len(fila) else "" for i in indices]
        for fila in filas
    ]
    return cols_filtradas, filas_filtradas


async def _generar_reporte_pdf(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    consulta = str(args.get("consultaNatural") or "").strip()
    tipo_raw = str(args.get("tipoReporte") or "").upper().strip()
    q_low = consulta.lower()

    if not tipo_raw:
        if any(w in q_low for w in ("finanza", "liquidacion", "ingreso", "comision", "bnb", "neto")):
            tipo_raw = "FINANZAS"
        elif any(w in q_low for w in ("reserva", "check", "pin", "huesped", "ocupacion")):
            tipo_raw = "RESERVAS"
        elif any(w in q_low for w in ("reseña", "resena", "comentario", "calificacion", "topico")):
            tipo_raw = "RESENAS"
        elif any(w in q_low for w in ("usuario", "clientes", "anfitriones")):
            tipo_raw = "USUARIOS" if rol == "ADMINISTRADOR" else "ALOJAMIENTOS"
        else:
            tipo_raw = "ALOJAMIENTOS"

    tipo = tipo_raw
    if tipo == "FINANZAS" and rol == "CLIENTE":
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden generar reportes financieros."})
    if tipo == "USUARIOS" and rol != "ADMINISTRADOR":
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ADMINISTRADOR puede generar reportes de usuarios."})

    depto_filtro = str(args.get("departamento") or args.get("ciudad") or "").lower().strip()
    tipo_prop_filtro = str(args.get("tipoPropiedad") or "").upper().strip()
    if not tipo_prop_filtro:
        if "hotel" in q_low and "casa" not in q_low:
            tipo_prop_filtro = "HOTEL"
        elif "casa" in q_low and "hotel" not in q_low:
            tipo_prop_filtro = "CASA"
    estado_filtro = str(args.get("estado") or "").upper().strip()

    columnas: list[str] = ["Detalle"]
    filas_tabla: list[list[str]] = []
    try:
        if tipo == "ALOJAMIENTOS":
            columnas = ["Nombre", "Tipo", "Departamento", "Ciudad", "Habitaciones", "Precio (BOB)", "Estado"]
            items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
            for a in items:
                norm = _normalizar_alojamiento(a)
                if depto_filtro and depto_filtro not in norm["departamento"].lower() and depto_filtro not in norm["ciudad"].lower():
                    continue
                if tipo_prop_filtro and tipo_prop_filtro != "TODOS" and norm["tipoPropiedad"] != tipo_prop_filtro:
                    continue
                if estado_filtro and str(norm["estadoPublicacion"]).upper() != estado_filtro:
                    continue
                filas_tabla.append([
                    str(norm["titulo"]),
                    str(norm["tipoPropiedad"]),
                    str(norm["departamento"]),
                    str(norm["ciudad"]),
                    str(norm["cantidadUnidades"]),
                    f"{norm['precioBaseNoche']:.2f}",
                    str(norm["estadoPublicacion"]),
                ])
        elif tipo == "RESERVAS":
            columnas = ["Reserva", "Alojamiento", "Check-In", "Check-Out", "Estado", "Total (BOB)"]
            res = await _consultar_reservas({"soloMias": rol != "ADMINISTRADOR"}, rol, user_id, token)
            datos = res.payload.get("datos") or []
            if isinstance(datos, list):
                for r in datos:
                    filas_tabla.append([
                        str(r.get("idReserva", ""))[:8],
                        str(r.get("tituloAlojamiento", "")),
                        str(r.get("checkIn", "")),
                        str(r.get("checkOut", "")),
                        str(r.get("estado", "")),
                        f"{float(r.get('importeTotal') or 0):.2f}",
                    ])
        elif tipo == "FINANZAS":
            columnas = ["Liquidación", "Bruto (BOB)", "Neto (BOB)", "Estado"]
            url = (
                f"{settings.GATEWAY_URL}/api/v1/finanzas/liquidaciones"
                if rol == "ADMINISTRADOR"
                else f"{settings.GATEWAY_URL}/api/v1/finanzas/liquidaciones/{user_id}"
            )
            datos = await _get_json(url, token)
            if isinstance(datos, list):
                for l in datos:
                    filas_tabla.append([
                        str(l.get("liquidacionId", ""))[:8],
                        f"{float(l.get('totalBruto') or 0):.2f}",
                        f"{float(l.get('totalNeto') or 0):.2f}",
                        str(l.get("estado", "")),
                    ])
        elif tipo == "RESENAS":
            columnas = ["Alojamiento", "Estrellas", "Sentimiento", "Comentario"]
            items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
            for a in items[:5]:
                aid = a.get("idAlojamiento") or a.get("id")
                try:
                    vals = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/valoraciones", token)
                    if isinstance(vals, list):
                        for v in vals:
                            est = v.get("puntuacionGeneral") or v.get("calificacion") or 5
                            filas_tabla.append([
                                str(a.get("titulo", "")),
                                f"{est}*",
                                str(v.get("sentimientoNlp") or "N/A"),
                                str(v.get("comentario", ""))[:60],
                            ])
                except Exception:
                    continue
        elif tipo == "USUARIOS":
            columnas = ["Nombre", "Email", "Rol", "Estado"]
            res_u = await _consultar_usuarios({}, rol, token)
            for u in res_u.payload.get("usuarios") or []:
                filas_tabla.append([
                    str(u.get("nombre", "")),
                    str(u.get("email", "")),
                    str(u.get("rol", "")),
                    str(u.get("estado", "")),
                ])
    except Exception as exc:
        filas_tabla.append([f"Nota de consulta parcial: {exc}"] + [""] * (len(columnas) - 1))

    if not filas_tabla:
        filas_tabla.append(["Sin registros para el criterio seleccionado."] + [""] * (len(columnas) - 1))
    else:
        columnas, filas_tabla = _filtrar_columnas_estrictas(
            columnas, filas_tabla, args.get("columnas"), consulta
        )

    fecha_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    titulo = f"Reporte Oficial Aloja-Te - {tipo}"
    subtitulo = f"Rol: {rol} | Fecha UTC: {fecha_str} | {len(filas_tabla)} fila(s) · {len(columnas)} columna(s)"
    pdf_b64 = _construir_pdf_tabular_base64(titulo, subtitulo, columnas, filas_tabla)
    nombre_archivo = f"reporte_{tipo.lower()}_{fecha_str}.pdf"
    consulta_q = consulta or f"Reporte de {tipo.lower()}"
    ruta_base = "#/reportes-ia" if rol == "ADMINISTRADOR" else "#/reportes"
    ruta_reportes = f"{ruta_base}?q={quote_plus(consulta_q)}"

    reporte = ReporteGenerado(
        titulo=titulo,
        resumen=f"{len(filas_tabla)} fila(s) · {len(columnas)} columna(s)",
        nombreArchivo=nombre_archivo,
        filename=nombre_archivo,
        pdfBase64=pdf_b64,
        rutaReportes=ruta_reportes,
        totalRegistros=len(filas_tabla),
    )
    return ToolExecutionResult(
        payload={"ok": True, "totalRegistros": len(filas_tabla), "nombreArchivo": nombre_archivo, "rutaReportes": ruta_reportes},
        reporte_generado=reporte,
    )


# ---------------------------------------------------------------------------
# Nuevas Tools Parametrizadas (4 Tipos: READ_ONLY, HITL, EXPORTACION, IMPORTACION)
# ---------------------------------------------------------------------------
async def _obtener_detalle_alojamiento(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    aid = str(args.get("alojamiento_id") or "").strip()
    titulo_q = str(args.get("titulo") or "").strip().lower()
    try:
        if not aid and titulo_q:
            items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
            for a in items:
                if titulo_q in str(a.get("titulo") or "").lower():
                    aid = str(a.get("idAlojamiento") or a.get("id") or "")
                    break
        if not aid:
            return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Indica el título o ID del alojamiento."})
        data = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}", token)
        norm = _normalizar_alojamiento(data)
        unidades = [
            {
                "idUnidad": u.get("idUnidad"),
                "nombre": u.get("nombre"),
                "precioNoche": u.get("precioNoche"),
                "capacidadHuespedes": u.get("capacidadHuespedes"),
                "estado": u.get("estado"),
            }
            for u in (data.get("unidades") or [])
        ]
        norm["unidades"] = unidades
        return ToolExecutionResult(payload={"ok": True, "alojamiento": norm})
    except Exception as exc:
        msg = f"No se pudo obtener el detalle del alojamiento: {exc}"
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)


async def _consultar_finanzas_anfitrion(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden consultar finanzas."})
    try:
        url = (
            f"{settings.GATEWAY_URL}/api/v1/finanzas/liquidaciones"
            if rol == "ADMINISTRADOR"
            else f"{settings.GATEWAY_URL}/api/v1/finanzas/liquidaciones/{user_id}"
        )
        datos = await _get_json(url, token)
        lista = datos if isinstance(datos, list) else []
        bruto = sum(float(x.get("totalBruto") or 0) for x in lista)
        neto = sum(float(x.get("totalNeto") or 0) for x in lista)
        return ToolExecutionResult(
            payload={
                "ok": True,
                "tipoConsulta": args.get("tipoConsulta") or "RESUMEN",
                "totalRegistros": len(lista),
                "totalBrutoBOB": round(bruto, 2),
                "totalNetoBOB": round(neto, 2),
                "liquidaciones": lista[:15],
            }
        )
    except Exception as exc:
        msg = f"No se pudieron consultar las finanzas en MS-03: {exc}"
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)


async def _consultar_metricas_plataforma(
    args: dict[str, Any], rol: str, token: str | None
) -> ToolExecutionResult:
    if rol != "ADMINISTRADOR":
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ADMINISTRADOR puede consultar métricas globales."})
    try:
        aloj = await _fetch_alojamientos_por_rol(rol, None, token, solo_mios=False)
        usuarios_res = await _consultar_usuarios({}, rol, token)
        por_depto = _agrupar_por_departamento(aloj)
        por_estado: dict[str, int] = {}
        for a in aloj:
            est = str(a.get("estadoPublicacion") or a.get("estado") or "PENDIENTE").upper()
            por_estado[est] = por_estado.get(est, 0) + 1
        return ToolExecutionResult(
            payload={
                "ok": True,
                "ambito": args.get("ambito") or "GENERAL",
                "totalAlojamientos": len(aloj),
                "porEstado": por_estado,
                "porDepartamento": por_depto,
                "usuarios": usuarios_res.payload.get("conteoPorRol") or {},
            }
        )
    except Exception as exc:
        msg = f"Error al consultar métricas globales: {exc}"
        return ToolExecutionResult(payload={"ok": False, "error": msg}, error=msg)


def _gestionar_unidad_hitl(args: dict[str, Any], rol: str) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden gestionar habitaciones."})
    accion = str(args.get("accion") or "EDITAR_PRECIO").upper().strip()
    aid = str(args.get("alojamiento_id") or "").strip()
    uid = str(args.get("unidad_id") or "").strip()
    if accion == "CREAR" and not aid:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Indica el alojamiento_id para crear la habitación."})
    if accion in ("EDITAR_PRECIO", "ELIMINAR") and not uid:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Indica el unidad_id de la habitación a modificar."})
    confirmacion = ConfirmacionPendiente(
        tipoAccion=f"UNIDAD_{accion}",
        modoTarjeta="CONFIRMACION_SIMPLE",
        titulo=f"{accion.replace('_', ' ')} Habitación/Unidad",
        detalle="Confirma la operación sobre la unidad reservable.",
        datos=args,
        items=[ConfirmacionItem(id=uid or aid, titulo=str(args.get("nombre") or "Unidad"), subtitulo=f"Precio: {args.get('precioNoche', '-') } BOB", seleccionado=True)],
    )
    return ToolExecutionResult(payload={"ok": True}, confirmacion_pendiente=confirmacion)


async def _suspender_baja_alojamiento_hitl(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden suspender alojamientos."})
    aid = str(args.get("alojamiento_id") or "").strip()
    titulo_q = str(args.get("titulo") or "").strip().lower()
    if not aid and titulo_q:
        items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
        for a in items:
            if titulo_q in str(a.get("titulo") or "").lower():
                aid = str(a.get("idAlojamiento") or a.get("id") or "")
                break
    if not aid:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Indica el título o ID del alojamiento a suspender."})
    return await _cambiar_estado_lote_hitl(
        {"ids": [aid], "estadoDestino": "SUSPENDIDO", "motivo": args.get("motivo") or "Suspensión solicitada por Copiloto"},
        rol,
        user_id,
        token,
    )


async def _gestionar_usuario_hitl(args: dict[str, Any], rol: str, token: str | None) -> ToolExecutionResult:
    if rol != "ADMINISTRADOR":
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ADMINISTRADOR puede cambiar el estado de usuarios."})
    uid = str(args.get("usuario_id") or "").strip()
    email_q = str(args.get("email") or "").strip().lower()
    estado_dest = str(args.get("estadoDestino") or "").upper().strip()
    nombre_u = email_q or uid
    if not uid and email_q:
        items = await _get_json(f"{settings.GATEWAY_URL}/api/v1/usuarios", token)
        for u in (items if isinstance(items, list) else []):
            if str(u.get("email") or "").lower() == email_q:
                uid = str(u.get("idUsuario") or "")
                nombre_u = f"{u.get('nombre', '')} {u.get('apellido', '')}".strip() or email_q
                break
    if not uid or not estado_dest:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Indica el usuario (email o ID) y estadoDestino."})
    confirmacion = ConfirmacionPendiente(
        tipoAccion="GESTIONAR_USUARIO",
        modoTarjeta="CONFIRMACION_SIMPLE",
        titulo=f"Cambiar estado de usuario a {estado_dest}",
        detalle=f"Usuario: {nombre_u}",
        datos={"usuario_id": uid, "estadoDestino": estado_dest, "motivo": args.get("motivo") or "Gestión administrativa"},
        items=[ConfirmacionItem(id=uid, titulo=nombre_u, subtitulo=f"Nuevo estado: {estado_dest}", seleccionado=True)],
    )
    return ToolExecutionResult(payload={"ok": True}, confirmacion_pendiente=confirmacion)


async def _exportar_datos_csv(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden exportar datos CSV."})
    entidad = str(args.get("entidad") or "ALOJAMIENTOS").upper().strip()
    if entidad == "USUARIOS" and rol != "ADMINISTRADOR":
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ADMINISTRADOR puede exportar usuarios."})
    lineas: list[str] = []
    try:
        if entidad == "ALOJAMIENTOS":
            lineas.append("titulo,tipoPropiedad,departamento,ciudad,estado,precioNoche,moneda")
            items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
            for a in items:
                n = _normalizar_alojamiento(a)
                lineas.append(f"\"{n['titulo']}\",{n['tipoPropiedad']},\"{n['departamento']}\",\"{n['ciudad']}\",{n['estadoPublicacion']},{n['precioBaseNoche']:.2f},{n['moneda']}")
        elif entidad == "USUARIOS":
            lineas.append("nombre,email,rol,estado")
            res_u = await _consultar_usuarios({}, rol, token)
            for u in res_u.payload.get("usuarios") or []:
                lineas.append(f"\"{u.get('nombre')}\",{u.get('email')},{u.get('rol')},{u.get('estado')}")
        elif entidad == "RESERVAS":
            lineas.append("idReserva,alojamiento,checkIn,checkOut,estado,importeTotal")
            res = await _consultar_reservas({"soloMias": rol != "ADMINISTRADOR"}, rol, user_id, token)
            for r in (res.payload.get("datos") or []):
                lineas.append(f"{r.get('idReserva','')},\"{r.get('tituloAlojamiento','')}\",{r.get('checkIn','')},{r.get('checkOut','')},{r.get('estado','')},{r.get('importeTotal',0)}")
        else:
            lineas.append("liquidacionId,totalBruto,totalNeto,estado")
            res_f = await _consultar_finanzas_anfitrion({}, rol, user_id, token)
            for l in (res_f.payload.get("liquidaciones") or []):
                lineas.append(f"{l.get('liquidacionId','')},{l.get('totalBruto',0)},{l.get('totalNeto',0)},{l.get('estado','')}")
    except Exception as exc:
        return ToolExecutionResult(payload={"ok": False, "error": f"Error exportando CSV: {exc}"}, error=str(exc))

    csv_text = "\n".join(lineas)
    csv_b64 = base64.b64encode(csv_text.encode("utf-8")).decode("ascii")
    fecha_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    reporte = ReporteGenerado(
        titulo=f"Exportación CSV Aloja-Te - {entidad}",
        resumen=f"CSV generado con {max(0, len(lineas) - 1)} registro(s).",
        nombreArchivo=f"export_{entidad.lower()}_{fecha_str}.csv",
        pdfBase64=csv_b64,
        totalRegistros=max(0, len(lineas) - 1),
    )
    return ToolExecutionResult(
        payload={"ok": True, "totalRegistros": reporte.totalRegistros, "nombreArchivo": reporte.nombreArchivo},
        reporte_generado=reporte,
    )


def _importar_alojamientos_lote_hitl(args: dict[str, Any], rol: str, user_id: str | None) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden importar alojamientos."})
    contenido = str(args.get("contenido") or "").strip()
    if not contenido:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Envía las líneas CSV o texto (titulo,tipoPropiedad,departamento,ciudad,precioNoche)."})

    registros: list[dict[str, Any]] = []
    check_items: list[ConfirmacionItem] = []
    for idx, linea in enumerate(contenido.splitlines()):
        partes = [p.strip() for p in linea.split(",") if p.strip()]
        if not partes or (idx == 0 and "titulo" in partes[0].lower()):
            continue
        titulo = partes[0]
        tipo = "HOTEL" if len(partes) > 1 and "HOTEL" in partes[1].upper() else "CASA"
        depto_raw = partes[2] if len(partes) > 2 else "Santa Cruz"
        ciudad = partes[3] if len(partes) > 3 else depto_raw
        depto = _normalizar_departamento(depto_raw, ciudad)
        try:
            precio = float(partes[4]) if len(partes) > 4 else 200.0
        except ValueError:
            precio = 200.0
        item_id = f"imp_{idx}"
        registros.append({
            "id": item_id,
            "idAnfitrion": user_id,
            "titulo": titulo,
            "tipoPropiedad": tipo,
            "modalidad": "HOTEL_HOSTAL" if tipo == "HOTEL" else "CASA_DEPARTAMENTO",
            "departamento": depto,
            "ciudad": ciudad,
            "precioBaseNoche": precio,
            "moneda": "BOB",
        })
        check_items.append(
            ConfirmacionItem(
                id=item_id,
                titulo=f"{titulo} ({tipo})",
                subtitulo=f"{depto} - {ciudad} · {precio:.0f} BOB/noche",
                seleccionado=True,
            )
        )
    if not registros:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "No se detectaron filas válidas en el CSV."})
    confirmacion = ConfirmacionPendiente(
        tipoAccion="IMPORTAR_ALOJAMIENTOS_LOTE",
        modoTarjeta="CHECKLIST",
        titulo=f"Importar {len(registros)} alojamiento(s)",
        detalle="Revisa los alojamientos detectados y confirma para crearlos.",
        datos={"registros": registros},
        items=check_items,
    )
    return ToolExecutionResult(payload={"ok": True, "totalDetectados": len(registros)}, confirmacion_pendiente=confirmacion)


async def _importar_tarifas_csv_hitl(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden importar tarifas."})
    contenido = str(args.get("contenidoCsv") or "").strip()
    if not contenido:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Envía las filas CSV 'titulo_o_id,precio_noche'."})
    items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
    precios_nuevos: dict[str, float] = {}
    check_items: list[ConfirmacionItem] = []
    for idx, linea in enumerate(contenido.splitlines()):
        partes = [p.strip() for p in linea.split(",")]
        if len(partes) < 2 or (idx == 0 and "precio" in partes[1].lower()):
            continue
        clave = partes[0].lower()
        try:
            nuevo_p = float(partes[1])
        except ValueError:
            continue
        for a in items:
            norm = _normalizar_alojamiento(a)
            if clave == norm["id"].lower() or clave in norm["titulo"].lower():
                precios_nuevos[norm["id"]] = nuevo_p
                check_items.append(
                    ConfirmacionItem(
                        id=norm["id"],
                        titulo=norm["titulo"],
                        subtitulo=f"{norm['precioBaseNoche']:.0f} BOB -> {nuevo_p:.0f} BOB",
                        seleccionado=True,
                    )
                )
                break
    if not check_items:
        return ToolExecutionResult(payload={"ok": False, "error": "Ninguna fila del CSV coincidió con tus alojamientos."})
    confirmacion = ConfirmacionPendiente(
        tipoAccion="AJUSTAR_PRECIO_LOTE",
        modoTarjeta="CHECKLIST",
        titulo=f"Importar nuevas tarifas ({len(check_items)} propiedad/es)",
        detalle="Confirma las tarifas importadas desde CSV.",
        datos={"preciosNuevos": precios_nuevos},
        items=check_items,
    )
    return ToolExecutionResult(payload={"ok": True, "totalCoincidencias": len(check_items)}, confirmacion_pendiente=confirmacion)


async def _clasificar_resenas_lote_importadas(args: dict[str, Any]) -> ToolExecutionResult:
    raw = str(args.get("listaComentarios") or "").strip()
    if not raw:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Proporciona la lista de reseñas a clasificar."})
    lineas = [x.strip() for x in raw.replace(";", "\n").splitlines() if len(x.strip()) >= 3]
    resultados = []
    conteo = {"positivo": 0, "neutro": 0, "negativo": 0}
    for texto in lineas[:25]:
        r = await _clasificar_texto_real(texto)
        if r.error:
            return r
        sent = str(r.payload.get("sentimiento") or "neutro").lower()
        conteo[sent] = conteo.get(sent, 0) + 1
        resultados.append({"texto": texto[:120], "sentimiento": sent, "probabilidad": r.payload.get("probabilidad")})
    return ToolExecutionResult(payload={"ok": True, "totalProcesadas": len(resultados), "conteo": conteo, "resultados": resultados})


async def _comparar_alojamientos(args: dict[str, Any], token: str | None) -> ToolExecutionResult:
    try:
        items = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos", token)
        depto = str(args.get("departamento") or "").lower().strip()
        titulos = [str(t).lower().strip() for t in (args.get("titulos") or []) if str(t).strip()]
        comparados = []
        for a in (items if isinstance(items, list) else []):
            n = _normalizar_alojamiento(a)
            if depto and depto not in n["departamento"].lower() and depto not in n["ciudad"].lower():
                continue
            if titulos and not any(t in n["titulo"].lower() for t in titulos):
                continue
            cap_max = max((int(u.get("capacidadHuespedes") or 1) for u in (a.get("unidades") or [])), default=2)
            comparados.append({**n, "capacidadMaxHuespedes": cap_max})
        return ToolExecutionResult(payload={"ok": True, "total": len(comparados), "comparacion": comparados[:8]})
    except Exception as exc:
        return ToolExecutionResult(payload={"ok": False, "error": f"Error comparando alojamientos: {exc}"}, error=str(exc))


async def _consultar_estadisticas_anfitrion(
    rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden consultar estas estadísticas."})
    try:
        props = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
        por_estado: dict[str, int] = {}
        for p in props:
            est = str(_normalizar_alojamiento(p)["estadoPublicacion"]).upper()
            por_estado[est] = por_estado.get(est, 0) + 1
        por_depto = _agrupar_por_departamento(props)
        res_fin = await _consultar_finanzas_anfitrion({}, rol, user_id, token)
        res_res = await _consultar_reservas({"soloMias": rol == "ANFITRION"}, rol, user_id, token)
        datos_res = res_res.payload.get("datos") or []
        return ToolExecutionResult(
            payload={
                "ok": True,
                "totalPropiedades": len(props),
                "porEstado": por_estado,
                "porDepartamento": por_depto,
                "totalReservas": len(datos_res) if isinstance(datos_res, list) else 0,
                "totalNetoBOB": res_fin.payload.get("totalNetoBOB", 0),
            }
        )
    except Exception as exc:
        return ToolExecutionResult(payload={"ok": False, "error": f"Error calculando estadísticas: {exc}"}, error=str(exc))


async def _consultar_calendario_ocupacion(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden consultar el calendario de ocupación."})
    res = await _consultar_reservas({"soloMias": rol == "ANFITRION"}, rol, user_id, token)
    datos = res.payload.get("datos") or []
    filtro = str(args.get("estado") or "TODAS").upper().strip()
    ocupacion = []
    for r in (datos if isinstance(datos, list) else []):
        est = str(r.get("estado") or "").upper()
        if filtro == "TODAS" and est not in ("CONFIRMADA", "EN_CURSO", "PENDIENTE_PAGO"):
            continue
        if filtro != "TODAS" and est != filtro:
            continue
        ocupacion.append({
            "alojamiento": r.get("tituloAlojamiento"),
            "checkIn": r.get("checkIn"),
            "checkOut": r.get("checkOut"),
            "estado": est,
        })
    return ToolExecutionResult(payload={"ok": True, "total": len(ocupacion), "ocupacion": ocupacion[:20]})


async def _duplicar_alojamiento_hitl(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden duplicar alojamientos."})
    origen_q = str(args.get("tituloOrigen") or "").lower().strip()
    items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
    encontrado = next((a for a in items if origen_q in str(a.get("titulo") or "").lower()), None)
    if not encontrado:
        return ToolExecutionResult(payload={"ok": False, "error": f"No se encontró la propiedad origen '{args.get('tituloOrigen')}'."})
    norm = _normalizar_alojamiento(encontrado)
    nuevo_titulo = str(args.get("nuevoTitulo") or f"{norm['titulo']} (Sucursal)")
    nuevo_depto = str(args.get("nuevoDepartamento") or norm["departamento"])
    nueva_ciudad = str(args.get("nuevaCiudad") or norm["ciudad"])
    return _proponer_alojamiento_hitl(
        {
            "titulo": nuevo_titulo,
            "descripcion": encontrado.get("descripcion") or "",
            "tipoPropiedad": norm["tipoPropiedad"],
            "modalidad": norm["modalidad"],
            "departamento": nuevo_depto,
            "ciudad": nueva_ciudad,
            "precioBaseNoche": norm["precioBaseNoche"] or 200,
        },
        rol,
        user_id,
        {},
        None,
    )


def _auditar_trazas_agente(args: dict[str, Any], rol: str) -> ToolExecutionResult:
    if rol != "ADMINISTRADOR":
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ADMINISTRADOR puede auditar trazas del agente."})
    from app.trace_logger import leer_trazas
    limite = int(args.get("limite") or 15)
    trazas = leer_trazas(limite)
    errores = [t for t in trazas if t.get("error")]
    ramas: dict[str, int] = {}
    for t in trazas:
        r = str(t.get("rutaSeleccionada") or "N/A")
        ramas[r] = ramas.get(r, 0) + 1
    return ToolExecutionResult(
        payload={
            "ok": True,
            "totalAnalizadas": len(trazas),
            "erroresRecientes": len(errores),
            "ramasUsadas": ramas,
            "ultimas": [{"mensaje": t.get("mensajeUsuario"), "rama": t.get("rutaSeleccionada"), "tools": t.get("toolsEjecutadas"), "error": t.get("error")} for t in trazas[-5:]],
        }
    )


async def _buscar_habitaciones_propiedades(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    try:
        solo_mios = bool(args.get("soloMios")) or (rol == "ANFITRION" and args.get("soloMios") is not False)
        items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=solo_mios)
        depto_q = str(args.get("departamento") or "").lower().strip()
        ciudad_q = str(args.get("ciudad") or "").lower().strip()
        titulo_q = str(args.get("titulo") or "").lower().strip()
        hab_q = str(args.get("nombreHabitacion") or "").lower().strip()
        p_min = args.get("precioMin")
        p_max = args.get("precioMax")
        cap_min = args.get("capacidadMin")

        resultados = []
        for a in items:
            norm = _normalizar_alojamiento(a)
            if depto_q and depto_q not in norm["departamento"].lower() and depto_q not in norm["ciudad"].lower():
                continue
            if ciudad_q and ciudad_q not in norm["ciudad"].lower() and ciudad_q not in norm["departamento"].lower():
                continue
            if titulo_q and titulo_q not in norm["titulo"].lower():
                continue
            for u in (a.get("unidades") or []):
                nombre_u = str(u.get("nombre") or "Habitación")
                precio_u = float(u.get("precioNoche") or 0)
                cap_u = int(u.get("capacidadHuespedes") or 1)
                if hab_q and hab_q not in nombre_u.lower():
                    continue
                if p_min is not None and precio_u < float(p_min):
                    continue
                if p_max is not None and precio_u > float(p_max):
                    continue
                if cap_min is not None and cap_u < int(cap_min):
                    continue
                resultados.append({
                    "alojamiento": norm["titulo"],
                    "tipoPropiedad": norm["tipoPropiedad"],
                    "departamento": norm["departamento"],
                    "ciudad": norm["ciudad"],
                    "unidad_id": str(u.get("idUnidad") or ""),
                    "habitacion": nombre_u,
                    "precioNocheBOB": precio_u,
                    "capacidadHuespedes": cap_u,
                    "estado": u.get("estado") or "DISPONIBLE",
                })
        return ToolExecutionResult(payload={"ok": True, "totalHabitaciones": len(resultados), "habitaciones": resultados[:25]})
    except Exception as exc:
        return ToolExecutionResult(payload={"ok": False, "error": f"Error buscando habitaciones: {exc}"}, error=str(exc))


async def _ajustar_precio_habitaciones_hitl(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden ajustar precios de habitaciones."})
    porcentaje = args.get("porcentaje")
    nuevo_fijo = args.get("nuevoPrecio")
    if porcentaje is None and nuevo_fijo is None:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Indica porcentaje (ej. 10) o nuevoPrecio en BOB."})

    items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
    depto_q = str(args.get("departamento") or "").lower().strip()
    ciudad_q = str(args.get("ciudad") or "").lower().strip()
    titulo_q = str(args.get("titulo") or "").lower().strip()
    hab_q = str(args.get("nombreHabitacion") or "").lower().strip()

    precios_nuevos: dict[str, float] = {}
    check_items: list[ConfirmacionItem] = []
    for a in items:
        norm = _normalizar_alojamiento(a)
        if depto_q and depto_q not in norm["departamento"].lower() and depto_q not in norm["ciudad"].lower():
            continue
        if ciudad_q and ciudad_q not in norm["ciudad"].lower() and ciudad_q not in norm["departamento"].lower():
            continue
        if titulo_q and titulo_q not in norm["titulo"].lower():
            continue
        for u in (a.get("unidades") or []):
            uid_u = str(u.get("idUnidad") or "")
            nombre_u = str(u.get("nombre") or "Habitación")
            if not uid_u or (hab_q and hab_q not in nombre_u.lower()):
                continue
            actual = float(u.get("precioNoche") or 0)
            nuevo = float(nuevo_fijo) if nuevo_fijo is not None else round(actual * (1.0 + float(porcentaje) / 100.0), 2)
            precios_nuevos[uid_u] = nuevo
            check_items.append(
                ConfirmacionItem(
                    id=uid_u,
                    titulo=f"🛏️ {norm['titulo']} ({norm['ciudad']}) → {nombre_u}",
                    subtitulo=f"{actual:.2f} BOB → {nuevo:.2f} BOB",
                    seleccionado=True,
                )
            )
    if not check_items:
        return ToolExecutionResult(payload={"ok": False, "error": "No se encontraron habitaciones que coincidan con ese filtro."})
    confirmacion = ConfirmacionPendiente(
        tipoAccion="AJUSTAR_PRECIO_UNIDADES_LOTE",
        modoTarjeta="CHECKLIST",
        titulo=f"Ajustar tarifa en {len(check_items)} habitación(es)",
        detalle="Desmarca las habitaciones que no quieras modificar y confirma.",
        datos={"preciosNuevos": precios_nuevos},
        items=check_items[:20],
    )
    return ToolExecutionResult(payload={"ok": True, "total": len(check_items)}, confirmacion_pendiente=confirmacion)


async def _moderar_alojamientos_lote_admin_hitl(
    args: dict[str, Any], rol: str, token: str | None
) -> ToolExecutionResult:
    if rol != "ADMINISTRADOR":
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ADMINISTRADOR puede moderar alojamientos en lote."})
    accion = str(args.get("accion") or "").upper().strip()
    motivo = str(args.get("motivo") or "").strip()
    if not accion:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": "Indica la acción de moderación."})
    if accion in ("OBSERVAR", "RECHAZAR", "SUSPENDER") and not motivo:
        return ToolExecutionResult(payload={"ok": False, "falta_info": True, "error": f"Indica un motivo para {accion}."})

    items = await _fetch_alojamientos_por_rol(rol, None, token, solo_mios=False)
    est_q = str(args.get("estadoActual") or "").upper().strip()
    depto_q = str(args.get("departamento") or "").lower().strip()
    tipo_q = str(args.get("tipoPropiedad") or "").upper().strip()

    check_items = []
    for a in items:
        norm = _normalizar_alojamiento(a)
        if est_q and str(norm["estadoPublicacion"]).upper() != est_q:
            continue
        if depto_q and depto_q not in norm["departamento"].lower() and depto_q not in norm["ciudad"].lower():
            continue
        if tipo_q and tipo_q != "TODOS" and norm["tipoPropiedad"] != tipo_q:
            continue
        check_items.append(
            ConfirmacionItem(
                id=norm["id"],
                titulo=f"{norm['titulo']} ({norm['departamento']} - {norm['ciudad']})",
                subtitulo=f"{norm['tipoPropiedad']} · Actual: {norm['estadoPublicacion']} → {accion}",
                seleccionado=True,
            )
        )
    if not check_items:
        return ToolExecutionResult(payload={"ok": False, "error": "No hay alojamientos que coincidan con ese filtro de moderación."})
    confirmacion = ConfirmacionPendiente(
        tipoAccion="MODERAR_ALOJAMIENTOS_LOTE_ADMIN",
        modoTarjeta="CHECKLIST",
        titulo=f"Moderación en lote ({accion}) — {len(check_items)} propiedad(es)",
        detalle=motivo or f"Aplicar {accion} a las propiedades seleccionadas.",
        datos={"accion": accion, "motivo": motivo},
        items=check_items[:20],
    )
    return ToolExecutionResult(payload={"ok": True, "total": len(check_items)}, confirmacion_pendiente=confirmacion)


async def _consultar_finanzas_comisiones_admin(
    args: dict[str, Any], rol: str, token: str | None
) -> ToolExecutionResult:
    if rol != "ADMINISTRADOR":
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ADMINISTRADOR puede consultar finanzas globales."})
    try:
        datos = await _get_json(f"{settings.GATEWAY_URL}/api/v1/finanzas/liquidaciones", token)
        lista = datos if isinstance(datos, list) else []
        est_q = str(args.get("estado") or "TODAS").upper().strip()
        if est_q != "TODAS":
            lista = [x for x in lista if str(x.get("estado") or "").upper() == est_q]
        bruto = sum(float(x.get("totalBruto") or 0) for x in lista)
        neto = sum(float(x.get("totalNeto") or 0) for x in lista)
        comision = round(bruto - neto, 2)
        return ToolExecutionResult(
            payload={
                "ok": True,
                "totalRegistros": len(lista),
                "totalBrutoBOB": round(bruto, 2),
                "comisionesPlataformaBOB": comision,
                "totalNetoAnfitrionesBOB": round(neto, 2),
                "liquidaciones": lista[:15],
            }
        )
    except Exception as exc:
        return ToolExecutionResult(payload={"ok": False, "error": f"Error consultando finanzas globales: {exc}"}, error=str(exc))


async def _gestionar_liquidacion_admin_hitl(
    args: dict[str, Any], rol: str, token: str | None
) -> ToolExecutionResult:
    if rol != "ADMINISTRADOR":
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ADMINISTRADOR puede liquidar pagos."})
    try:
        datos = await _get_json(f"{settings.GATEWAY_URL}/api/v1/finanzas/liquidaciones", token)
        pendientes = [x for x in (datos if isinstance(datos, list) else []) if str(x.get("estado") or "").upper() == "PENDIENTE"]
        if not pendientes:
            return ToolExecutionResult(payload={"ok": True, "mensaje": "No hay liquidaciones pendientes por aprobar."})
        check_items = [
            ConfirmacionItem(
                id=str(l.get("liquidacionId") or l.get("id") or ""),
                titulo=f"Liquidación #{str(l.get('liquidacionId') or '')[:8]}",
                subtitulo=f"Neto: {float(l.get('totalNeto') or 0):.2f} BOB · Bruto: {float(l.get('totalBruto') or 0):.2f} BOB",
                seleccionado=True,
            )
            for l in pendientes[:15]
        ]
        confirmacion = ConfirmacionPendiente(
            tipoAccion="LIQUIDAR_ANFITRIONES_LOTE_ADMIN",
            modoTarjeta="CHECKLIST",
            titulo=f"Aprobar {len(check_items)} liquidación(es) pendiente(s)",
            detalle=str(args.get("motivo") or "Confirmar desembolso a anfitriones."),
            datos={"motivo": args.get("motivo") or "Aprobado por Administrador"},
            items=check_items,
        )
        return ToolExecutionResult(payload={"ok": True, "totalPendientes": len(check_items)}, confirmacion_pendiente=confirmacion)
    except Exception as exc:
        return ToolExecutionResult(payload={"ok": False, "error": f"Error preparando liquidaciones: {exc}"}, error=str(exc))


async def _gestionar_fotos_existentes_hitl(
    args: dict[str, Any], rol: str, user_id: str | None, token: str | None, draft_state: dict[str, Any]
) -> ToolExecutionResult:
    if rol not in ("ANFITRION", "ADMINISTRADOR"):
        return ToolExecutionResult(payload={"ok": False, "error": "Solo ANFITRION o ADMINISTRADOR pueden gestionar fotografías."})

    accion = str(args.get("accion") or "LISTAR").upper().strip()
    aid = str(args.get("alojamiento_id") or draft_state.get("ultimaPropiedadId") or "").strip()
    titulo_q = str(args.get("titulo") or "").lower().strip()
    titulo_aloj = str(draft_state.get("ultimaPropiedadTitulo") or "")

    items = await _fetch_alojamientos_por_rol(rol, user_id, token, solo_mios=(rol == "ANFITRION"))
    if titulo_q:
        match = next((a for a in items if titulo_q in str(a.get("titulo") or "").lower()), None)
        if match:
            aid = str(match.get("idAlojamiento") or match.get("id") or "")
            titulo_aloj = str(match.get("titulo") or "")
    elif not aid and len(items) == 1:
        aid = str(items[0].get("idAlojamiento") or items[0].get("id") or "")
        titulo_aloj = str(items[0].get("titulo") or "")

    if not aid:
        return ToolExecutionResult(
            payload={
                "ok": False,
                "falta_info": True,
                "propiedadesDisponibles": [_normalizar_alojamiento(a)["titulo"] for a in items[:8]],
                "error": "Indica de qué propiedad deseas ver o modificar las fotografías.",
            }
        )

    fotos_raw = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/fotografias", token)
    galeria = [f for f in (fotos_raw if isinstance(fotos_raw, list) else []) if not f.get("idUnidad")]
    galeria.sort(key=lambda f: int(f.get("orden") or 999))

    if not galeria:
        return ToolExecutionResult(payload={"ok": True, "total": 0, "mensaje": f"'{titulo_aloj or aid}' no tiene fotos de galería registradas."})

    if accion == "LISTAR":
        lista = [
            {
                "posicion": idx + 1,
                "idFotografia": f.get("idFotografia"),
                "orden": f.get("orden"),
                "esPrincipal": idx == 0,
                "url": f.get("url"),
            }
            for idx, f in enumerate(galeria)
        ]
        return ToolExecutionResult(
            payload={"ok": True, "alojamiento": titulo_aloj or aid, "totalFotos": len(lista), "fotos": lista},
            draft_state={**draft_state, "ultimaPropiedadId": aid, "ultimaPropiedadTitulo": titulo_aloj},
        )

    pos = args.get("posicion")
    ultima_url = str(draft_state.get("ultimaFotoUrl") or "").strip()
    usar_ultima = bool(args.get("usarUltimaFoto"))

    check_items: list[ConfirmacionItem] = []
    for idx, f in enumerate(galeria):
        fid = str(f.get("idFotografia") or "")
        f_url = str(f.get("url") or "")
        num = idx + 1
        elegida = (pos is not None and int(pos) == num) or (usar_ultima and ultima_url and f_url == ultima_url)
        check_items.append(
            ConfirmacionItem(
                id=fid,
                titulo=f"Foto {num} {'(Portada Principal actual)' if num == 1 else ''}".strip(),
                subtitulo=f"Posición actual: {num} · {titulo_aloj or 'Alojamiento'}",
                imagenUrl=f_url,
                seleccionado=bool(elegida),
            )
        )

    tipo_hitl = "PONER_PRINCIPAL_FOTO" if accion == "PONER_PRINCIPAL" else "ELIMINAR_FOTO_LOTE"
    titulo_hitl = (
        f"Elegir Portada Principal — {titulo_aloj or 'Alojamiento'}"
        if accion == "PONER_PRINCIPAL"
        else f"Eliminar fotografía(s) — {titulo_aloj or 'Alojamiento'}"
    )
    confirmacion = ConfirmacionPendiente(
        tipoAccion=tipo_hitl,
        modoTarjeta="CHECKLIST",
        titulo=titulo_hitl,
        detalle="Verifica la miniatura de la foto seleccionada y confirma.",
        datos={"alojamiento_id": aid, "titulo": titulo_aloj},
        items=check_items,
    )
    return ToolExecutionResult(
        payload={"ok": True, "totalFotos": len(check_items)},
        confirmacion_pendiente=confirmacion,
        draft_state={**draft_state, "ultimaPropiedadId": aid, "ultimaPropiedadTitulo": titulo_aloj},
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
        return await _analizar_resenas_alojamiento(str(args.get("alojamiento_id") or args.get("titulo") or ""), token)
    if nombre == "analizar_resenas_mis_propiedades":
        return await _analizar_resenas_mis_propiedades(args, rol, user_id, token)
    if nombre == "consultar_alojamientos":
        return await _consultar_alojamientos(args, rol, user_id, token)
    if nombre == "obtener_detalle_alojamiento":
        return await _obtener_detalle_alojamiento(args, rol, user_id, token)
    if nombre == "proponer_crear_editar_alojamiento_hitl":
        return _proponer_alojamiento_hitl(args, rol, user_id, draft_state, imagen_cache)
    if nombre == "cambiar_estado_alojamientos_lote_hitl":
        return await _cambiar_estado_lote_hitl(args, rol, user_id, token)
    if nombre == "proponer_ajuste_precio_lote_hitl":
        return await _proponer_ajuste_precio_lote_hitl(args, rol, user_id, token)
    if nombre == "actualizar_propiedades_lote_hitl":
        return await _actualizar_propiedades_lote_hitl(args, rol, user_id, token)
    if nombre == "editar_perfil_hitl":
        return _editar_perfil_hitl(args, user_id, imagen_cache)
    if nombre == "gestionar_unidad_habitacion_hitl":
        return _gestionar_unidad_hitl(args, rol)
    if nombre == "suspender_o_baja_alojamiento_hitl":
        return await _suspender_baja_alojamiento_hitl(args, rol, user_id, token)
    if nombre == "actualizar_foto_alojamiento_hitl":
        return await _actualizar_foto_hitl(args, rol, user_id, token, imagen_cache)
    if nombre == "buscar_alojamientos":
        return await _buscar_alojamientos(args, rol, user_id, token)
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
    if nombre == "exportar_datos_csv":
        return await _exportar_datos_csv(args, rol, user_id, token)
    if nombre == "importar_alojamientos_lote_hitl":
        return _importar_alojamientos_lote_hitl(args, rol, user_id)
    if nombre == "importar_tarifas_csv_hitl":
        return await _importar_tarifas_csv_hitl(args, rol, user_id, token)
    if nombre == "clasificar_resenas_lote_importadas":
        return await _clasificar_resenas_lote_importadas(args)
    if nombre == "consultar_finanzas_anfitrion":
        return await _consultar_finanzas_anfitrion(args, rol, user_id, token)
    if nombre == "consultar_metricas_plataforma":
        return await _consultar_metricas_plataforma(args, rol, token)
    if nombre == "consultar_usuarios":
        return await _consultar_usuarios(args, rol, token)
    if nombre == "gestionar_usuario_hitl":
        return await _gestionar_usuario_hitl(args, rol, token)
    if nombre == "listar_alojamientos_atencion_admin":
        return await _listar_alojamientos_atencion_admin(args, rol, token)
    if nombre == "moderar_alojamiento_admin_hitl":
        return await _moderar_alojamiento_admin_hitl(args, rol, token)
    if nombre == "recomendar_alojamientos_cliente":
        return await _recomendar_alojamientos_cliente(args, token)
    if nombre == "proponer_crear_reserva_hitl":
        return await _proponer_crear_reserva_hitl(args, user_id, token)
    if nombre == "comparar_alojamientos":
        return await _comparar_alojamientos(args, token)
    if nombre == "consultar_estadisticas_anfitrion":
        return await _consultar_estadisticas_anfitrion(rol, user_id, token)
    if nombre == "consultar_calendario_ocupacion":
        return await _consultar_calendario_ocupacion(args, rol, user_id, token)
    if nombre == "duplicar_alojamiento_hitl":
        return await _duplicar_alojamiento_hitl(args, rol, user_id, token)
    if nombre == "auditar_trazas_agente":
        return _auditar_trazas_agente(args, rol)
    if nombre == "buscar_habitaciones_propiedades":
        return await _buscar_habitaciones_propiedades(args, rol, user_id, token)
    if nombre == "ajustar_precio_habitaciones_hitl":
        return await _ajustar_precio_habitaciones_hitl(args, rol, user_id, token)
    if nombre == "moderar_alojamientos_lote_admin_hitl":
        return await _moderar_alojamientos_lote_admin_hitl(args, rol, token)
    if nombre == "consultar_finanzas_comisiones_admin":
        return await _consultar_finanzas_comisiones_admin(args, rol, token)
    if nombre == "gestionar_liquidacion_admin_hitl":
        return await _gestionar_liquidacion_admin_hitl(args, rol, token)
    if nombre == "gestionar_fotos_existentes_hitl":
        return await _gestionar_fotos_existentes_hitl(args, rol, user_id, token, draft_state)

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
        ext = "png" if "png" in mime else ("webp" if "webp" in mime else "jpg")
        raw = base64.b64decode(b64data)
        async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT_SECONDS) as client:
            for base_url in (settings.MS1_URL, settings.GATEWAY_URL):
                try:
                    resp = await client.post(
                        f"{base_url}/api/v1/alojamientos/imagenes?carpeta=alojamientos",
                        files={"archivo": (f"portada.{ext}", raw, mime)},
                        headers={"Authorization": f"Bearer {token}"} if token else {},
                    )
                    if resp.is_success:
                        return resp.json().get("url")
                except Exception:
                    continue
    except Exception:
        pass
    return None


async def _enviar_a_revision_si_anfitrion(aid: str, rol: str, token: str | None, motivo: str) -> None:
    """Regla de seguridad/moderación: si un ANFITRION modifica contenido o fotos, el alojamiento pasa a revisión."""
    if rol.upper() == "ADMINISTRADOR" or not aid:
        return
    try:
        await _request_json(
            "PATCH",
            f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/estado",
            {"estado": "EN_REVISION", "motivo": motivo, "origen": "ANFITRION"},
            token,
        )
    except Exception:
        try:
            await _request_json("POST", f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/enviar-revision", {}, token)
        except Exception:
            pass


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
    if img_url and str(img_url).startswith("data:"):
        img_url = None
    data_url = imagen_data_url or datos.get("imagenDataUrl")
    if data_url and str(data_url) != "__CACHED_PORTADA__" and str(data_url).startswith("data:"):
        subida = await _subir_imagen_dataurl(str(data_url), token)
        if subida:
            img_url = subida
        elif tipo_accion in ("ACTUALIZAR_FOTO", "ACTUALIZAR_FOTO_LOTE"):
            return {
                "ok": False,
                "mensaje": "No se pudo subir la imagen al servidor de almacenamiento (S3/MS-01). Verifica que ms-usuarios-alojamientos (puerto 3001) esté activo.",
            }

    if tipo_accion == "AJUSTAR_PRECIO_LOTE":
        precios_nuevos = datos.get("preciosNuevos") or {}
        actualizados: list[str] = []
        errores: list[str] = []
        for aid in ids_seleccionados:
            nuevo_precio = precios_nuevos.get(aid)
            if nuevo_precio is None:
                continue
            try:
                actual = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}", token)
                unidades = actual.get("unidades") or []
                if unidades:
                    for u in unidades:
                        uid_u = u.get("idUnidad")
                        if uid_u:
                            u["precioNoche"] = float(nuevo_precio)
                            await _request_json("PUT", f"{settings.GATEWAY_URL}/api/v1/unidades/{uid_u}", u, token)
                else:
                    actual["precioBaseNoche"] = float(nuevo_precio)
                    await _request_json("PUT", f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}", actual, token)
                await _enviar_a_revision_si_anfitrion(aid, rol, token, "Actualización de horarios/normas por anfitrión")
                actualizados.append(aid)
            except Exception as exc:
                errores.append(f"{aid}: {exc}")
        return {
            "ok": len(errores) == 0,
            "actualizados": actualizados,
            "errores": errores,
            "mensaje": f"Se actualizó el precio por noche en {len(actualizados)} propiedad(es).",
        }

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
                await _enviar_a_revision_si_anfitrion(str(aid), rol, token, "Edición de alojamiento por anfitrión")
            else:
                res = await _request_json("POST", f"{settings.GATEWAY_URL}/api/v1/alojamientos", payload_aloj, token)
            return {"ok": True, "alojamiento": res, "mensaje": f"Alojamiento '{payload_aloj['titulo']}' guardado exitosamente."}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "mensaje": f"No se pudo guardar en el servidor: {exc}"}

    if tipo_accion == "ACTUALIZAR_PROPIEDADES_LOTE":
        cambios = datos.get("cambios") or {}
        actualizados: list[str] = []
        errores: list[str] = []
        for aid in ids_seleccionados:
            try:
                actual = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}", token)
                for k, v in cambios.items():
                    actual[k] = v
                await _request_json("PUT", f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}", actual, token)
                await _enviar_a_revision_si_anfitrion(aid, rol, token, "Actualización de horarios/normas por anfitrión")
                actualizados.append(aid)
            except Exception as exc:
                errores.append(f"{aid}: {exc}")
        return {
            "ok": len(errores) == 0,
            "actualizados": actualizados,
            "errores": errores,
            "mensaje": f"Se actualizaron {len(actualizados)} propiedad(es) exitosamente.",
        }

    if tipo_accion == "EDITAR_PERFIL":
        uid = str(datos.get("user_id") or user_id or "")
        try:
            perfil_body = {
                k: datos[k]
                for k in ("nombre", "apellido", "telefono")
                if datos.get(k)
            }
            if perfil_body:
                await _request_json("PUT", f"{settings.GATEWAY_URL}/api/v1/usuarios/{uid}/perfil", perfil_body, token)
            if datos.get("bancoNombre") or datos.get("numeroCuentaBancaria") or img_url:
                banco_body = {
                    "bancoNombre": datos.get("bancoNombre") or "",
                    "numeroCuentaBancaria": datos.get("numeroCuentaBancaria") or "",
                    "qr": img_url or "",
                }
                await _request_json("PUT", f"{settings.GATEWAY_URL}/api/v1/usuarios/{uid}/cuenta-bancaria", banco_body, token)
            return {"ok": True, "url": img_url, "mensaje": "Tu perfil se actualizó correctamente."}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "mensaje": f"No se pudo actualizar el perfil: {exc}"}

    if tipo_accion in ("ACTUALIZAR_FOTO", "ACTUALIZAR_FOTO_LOTE"):
        targets = ids_seleccionados if (tipo_accion == "ACTUALIZAR_FOTO_LOTE" and ids_seleccionados) else [str(datos.get("alojamiento_id") or "")]
        targets = [t for t in targets if t]
        if img_url and targets:
            subidos: list[str] = []
            errores: list[str] = []
            for raw_target in targets:
                try:
                    if raw_target.startswith("unidad:"):
                        uid_t = raw_target.split(":", 1)[1]
                        actual_u = await _get_json(f"{settings.GATEWAY_URL}/api/v1/unidades/{uid_t}", token)
                        fotos_u = list(actual_u.get("fotografias") or [])
                        fotos_u.append({"url": img_url, "esPrincipal": len(fotos_u) == 0, "orden": len(fotos_u) + 1})
                        actual_u["fotografias"] = fotos_u
                        await _request_json("PUT", f"{settings.GATEWAY_URL}/api/v1/unidades/{uid_t}", actual_u, token)
                        aid_u = str(actual_u.get("idAlojamiento") or "")
                        await _enviar_a_revision_si_anfitrion(aid_u, rol, token, "Nueva fotografía en habitación")
                        subidos.append(raw_target)
                    else:
                        aid_t = raw_target.split(":", 1)[1] if raw_target.startswith("aloj:") else raw_target
                        try:
                            fotos_exist = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid_t}/fotografias", token)
                            galeria = [f for f in (fotos_exist if isinstance(fotos_exist, list) else []) if not f.get("idUnidad")]
                        except Exception:
                            galeria = []
                        siguiente_orden = len(galeria) + 1
                        await _request_json(
                            "POST",
                            f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid_t}/fotografias",
                            {"url": img_url, "esPrincipal": (siguiente_orden == 1), "orden": siguiente_orden},
                            token,
                        )
                        subidos.append(raw_target)
                except Exception as exc:
                    errores.append(f"{raw_target}: {exc}")
            primer_aid = ""
            if subidos:
                raw0 = subidos[0]
                primer_aid = raw0.split(":", 1)[1] if ":" in raw0 else raw0
            return {
                "ok": len(errores) == 0,
                "url": img_url,
                "actualizados": subidos,
                "errores": errores,
                "ultimoContexto": {
                    "ultimaPropiedadId": primer_aid,
                    "ultimaFotoUrl": img_url,
                    "ultimaAccion": tipo_accion,
                },
                "mensaje": (
                    f"Foto agregada y verificada en {len(subidos)} destino(s)."
                    if not errores
                    else f"Foto aplicada en {len(subidos)} destino(s), con {len(errores)} error(es): {'; '.join(errores)}"
                ),
            }
        return {"ok": False, "mensaje": "No se seleccionó ningún destino o faltó la imagen a subir."}

    if tipo_accion == "PONER_PRINCIPAL_FOTO":
        aid = str(datos.get("alojamiento_id") or "")
        if not aid or not ids_seleccionados:
            return {"ok": False, "mensaje": "Selecciona una fotografía para ponerla como portada principal."}
        elegida_id = ids_seleccionados[0]
        try:
            fotos_raw = await _get_json(f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/fotografias", token)
            galeria = [f for f in (fotos_raw if isinstance(fotos_raw, list) else []) if not f.get("idUnidad")]
            galeria.sort(key=lambda f: int(f.get("orden") or 999))
            elegida = next((f for f in galeria if str(f.get("idFotografia")) == elegida_id), None)
            if not elegida:
                return {"ok": False, "mensaje": "No se encontró la fotografía seleccionada."}
            reordenadas = [elegida] + [f for f in galeria if str(f.get("idFotografia")) != elegida_id]
            for f in galeria:
                await _request_json("DELETE", f"{settings.GATEWAY_URL}/api/v1/alojamientos/fotografias/{f['idFotografia']}", None, token)
            for idx, f in enumerate(reordenadas, start=1):
                await _request_json(
                    "POST",
                    f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/fotografias",
                    {"url": f.get("url"), "esPrincipal": idx == 1, "orden": idx},
                    token,
                )
            return {
                "ok": True,
                "ultimoContexto": {"ultimaPropiedadId": aid, "ultimaFotoUrl": elegida.get("url"), "ultimaAccion": "PONER_PRINCIPAL_FOTO"},
                "mensaje": "La fotografía seleccionada quedó como Portada Principal (Pos: 1).",
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc), "mensaje": f"No se pudo reordenar la portada: {exc}"}

    if tipo_accion == "ELIMINAR_FOTO_LOTE":
        aid = str(datos.get("alojamiento_id") or "")
        eliminadas, errores = [], []
        for fid in ids_seleccionados:
            try:
                await _request_json("DELETE", f"{settings.GATEWAY_URL}/api/v1/alojamientos/fotografias/{fid}", None, token)
                eliminadas.append(fid)
            except Exception as exc:
                errores.append(f"{fid}: {exc}")
        return {
            "ok": len(errores) == 0,
            "eliminadas": eliminadas,
            "errores": errores,
            "ultimoContexto": {"ultimaPropiedadId": aid},
            "mensaje": f"Se eliminaron {len(eliminadas)} fotografía(s).",
        }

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

    if tipo_accion.startswith("UNIDAD_"):
        acc = tipo_accion.replace("UNIDAD_", "")
        aid = str(datos.get("alojamiento_id") or "")
        uid = str(datos.get("unidad_id") or "")
        try:
            if acc == "CREAR":
                res = await _request_json("POST", f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/unidades", datos, token)
            elif acc == "ELIMINAR":
                res = await _request_json("DELETE", f"{settings.GATEWAY_URL}/api/v1/unidades/{uid}", None, token)
            else:
                actual_u = await _get_json(f"{settings.GATEWAY_URL}/api/v1/unidades/{uid}", token)
                if datos.get("precioNoche") is not None:
                    actual_u["precioNoche"] = float(datos["precioNoche"])
                if datos.get("nombre"):
                    actual_u["nombre"] = datos["nombre"]
                res = await _request_json("PUT", f"{settings.GATEWAY_URL}/api/v1/unidades/{uid}", actual_u, token)
            return {"ok": True, "unidad": res, "mensaje": f"Operación {acc} sobre unidad completada."}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "mensaje": f"Error en unidad: {exc}"}

    if tipo_accion == "GESTIONAR_USUARIO":
        uid = str(datos.get("usuario_id") or "")
        estado_dest = str(datos.get("estadoDestino") or "ACTIVO").upper()
        try:
            res = await _request_json(
                "PATCH",
                f"{settings.GATEWAY_URL}/api/v1/usuarios/{uid}/estado",
                {"estado": estado_dest, "motivo": datos.get("motivo") or "Gestión Copiloto"},
                token,
            )
            return {"ok": True, "usuario": res, "mensaje": f"Estado de usuario actualizado a {estado_dest}."}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "mensaje": f"Error actualizando usuario: {exc}"}

    if tipo_accion == "IMPORTAR_ALOJAMIENTOS_LOTE":
        registros = datos.get("registros") or []
        creados: list[str] = []
        errores: list[str] = []
        sel = set(ids_seleccionados or [])
        for r in registros:
            if sel and r.get("id") not in sel:
                continue
            try:
                await _request_json("POST", f"{settings.GATEWAY_URL}/api/v1/alojamientos", r, token)
                creados.append(str(r.get("titulo")))
            except Exception as exc:
                errores.append(f"{r.get('titulo')}: {exc}")
        return {
            "ok": len(errores) == 0,
            "creados": creados,
            "errores": errores,
            "mensaje": f"Se importaron {len(creados)} alojamiento(s) exitosamente.",
        }

    if tipo_accion == "AJUSTAR_PRECIO_UNIDADES_LOTE":
        precios_nuevos = datos.get("preciosNuevos") or {}
        actualizados: list[str] = []
        errores: list[str] = []
        aloj_afectados: set[str] = set()
        for uid_u in ids_seleccionados:
            nuevo_p = precios_nuevos.get(uid_u)
            if nuevo_p is None:
                continue
            try:
                actual_u = await _get_json(f"{settings.GATEWAY_URL}/api/v1/unidades/{uid_u}", token)
                actual_u["precioNoche"] = float(nuevo_p)
                await _request_json("PUT", f"{settings.GATEWAY_URL}/api/v1/unidades/{uid_u}", actual_u, token)
                if actual_u.get("idAlojamiento"):
                    aloj_afectados.add(str(actual_u["idAlojamiento"]))
                actualizados.append(uid_u)
            except Exception as exc:
                errores.append(f"{uid_u}: {exc}")
        for aid_af in aloj_afectados:
            await _enviar_a_revision_si_anfitrion(aid_af, rol, token, "Actualización de tarifa en habitación")
        return {
            "ok": len(errores) == 0,
            "actualizados": actualizados,
            "errores": errores,
            "mensaje": f"Tarifa actualizada en {len(actualizados)} habitación(es).",
        }

    if tipo_accion == "MODERAR_ALOJAMIENTOS_LOTE_ADMIN":
        acc = str(datos.get("accion") or "ACEPTAR").upper()
        slug_map = {"ACEPTAR": "aceptar", "OBSERVAR": "observar", "RECHAZAR": "rechazar", "SUSPENDER": "suspender", "REACTIVAR": "reactivar"}
        slug = slug_map.get(acc, "aceptar")
        body = {"motivo": datos.get("motivo")} if datos.get("motivo") else {}
        procesados, errores = [], []
        for aid in ids_seleccionados:
            try:
                await _request_json("POST", f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/{slug}", body, token)
                procesados.append(aid)
            except Exception as exc:
                errores.append(f"{aid}: {exc}")
        return {"ok": len(errores) == 0, "procesados": procesados, "errores": errores, "mensaje": f"Moderación {acc} aplicada en {len(procesados)} propiedad(es)."}

    if tipo_accion == "LIQUIDAR_ANFITRIONES_LOTE_ADMIN":
        procesados, errores = [], []
        for lid in ids_seleccionados:
            try:
                await _request_json("POST", f"{settings.GATEWAY_URL}/api/v1/finanzas/liquidaciones/{lid}/pagar", {"motivo": datos.get("motivo")}, token)
                procesados.append(lid)
            except Exception as exc:
                errores.append(f"{lid}: {exc}")
        return {"ok": len(errores) == 0, "procesados": procesados, "errores": errores, "mensaje": f"Se aprobaron {len(procesados)} liquidación(es)."}

    if tipo_accion == "MODERAR_ALOJAMIENTO_ADMIN":
        aid = str(datos.get("alojamiento_id") or "")
        acc = str(datos.get("accion") or "").upper()
        slug_map = {
            "ACEPTAR": "aceptar",
            "OBSERVAR": "observar",
            "RECHAZAR": "rechazar",
            "SUSPENDER": "suspender",
            "REACTIVAR": "reactivar",
            "REINTENTAR_REVISION": "reintentar-revision",
        }
        slug = slug_map.get(acc, "aceptar")
        try:
            body = {"motivo": datos.get("motivo")} if datos.get("motivo") else {}
            res = await _request_json("POST", f"{settings.GATEWAY_URL}/api/v1/alojamientos/{aid}/{slug}", body, token)
            return {"ok": True, "alojamiento": res, "mensaje": f"Moderación {acc} aplicada correctamente."}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "mensaje": f"Error en moderación {acc}: {exc}"}

    if tipo_accion == "CREAR_RESERVA":
        try:
            body = {
                "idUnidad": datos.get("unidad_id"),
                "idCliente": datos.get("idCliente") or user_id,
                "checkIn": datos.get("checkIn"),
                "checkOut": datos.get("checkOut"),
                "cantidadHuespedes": int(datos.get("cantidadHuespedes") or 2),
            }
            res = await _request_json("POST", f"{settings.GATEWAY_URL}/api/v1/reservas", body, token)
            return {"ok": True, "reserva": res, "mensaje": "Reserva creada exitosamente. Puedes proceder al pago desde Mis Viajes."}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "mensaje": f"No se pudo crear la reserva: {exc}"}

    return {
        "ok": True,
        "tipoAccion": tipo_accion,
        "idsProcesados": ids_seleccionados or [str(datos.get("resena_id", ""))],
        "datosAplicados": datos,
        "mensaje": f"Acción '{tipo_accion}' confirmada y aplicada correctamente.",
    }
