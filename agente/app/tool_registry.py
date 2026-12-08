"""Catálogo de herramientas tipadas por rama (6 ramas) y PromptBuilder RBAC."""

import json
from typing import Any
from app.router_ramas import RamaIntencion

# --- Rama 1: ANALISIS_RESENAS ---
TOOL_CLASIFICAR_RESENA = {
    "type": "function",
    "function": {
        "name": "clasificar_resena",
        "description": (
            "Clasifica el sentimiento de una reseña en texto (positivo, neutro o negativo) "
            "usando en tiempo real el modelo supervisado TF-IDF del 1er parcial (clasificador-resenas)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "texto": {
                    "type": "string",
                    "description": "Texto literal de la reseña a clasificar. Si no hay texto, pasar cadena vacía.",
                }
            },
            "required": ["texto"],
        },
    },
}

TOOL_ANALIZAR_RESENAS_ALOJAMIENTO = {
    "type": "function",
    "function": {
        "name": "analizar_resenas_alojamiento",
        "description": "Obtiene las reseñas reales de un alojamiento desde Aloja-Te y las clasifica en lote.",
        "parameters": {
            "type": "object",
            "properties": {
                "alojamiento_id": {"type": "string", "description": "UUID del alojamiento a analizar."}
            },
            "required": ["alojamiento_id"],
        },
    },
}

# --- Rama 2: GESTION_ALOJAMIENTOS ---
TOOL_CONSULTAR_ALOJAMIENTOS = {
    "type": "function",
    "function": {
        "name": "consultar_alojamientos",
        "description": "Consulta alojamientos según el rol: todos/pendientes (ADMIN), propios (ANFITRION) o publicados (CLIENTE).",
        "parameters": {
            "type": "object",
            "properties": {
                "ciudad": {"type": ["string", "null"], "description": "Filtro opcional de ciudad/departamento."},
                "tipoPropiedad": {"type": ["string", "null"], "description": "Filtro opcional: CASA o HOTEL."},
                "estadoPublicacion": {"type": ["string", "null"], "description": "Filtro opcional: PENDIENTE, PUBLICADO, SUSPENDIDO, OBSERVADO, RECHAZADO."},
                "soloMios": {"type": ["boolean", "null"], "description": "True para consultar solo alojamientos del usuario actual."},
            },
            "required": [],
        },
    },
}

TOOL_PROPONER_ALOJAMIENTO_HITL = {
    "type": "function",
    "function": {
        "name": "proponer_crear_editar_alojamiento_hitl",
        "description": (
            "Prepara la creación o edición de un alojamiento combinando con ESTADO_ACTIVO y abre "
            "un formulario interactivo editable (HITL) para que el anfitrión/admin revise y confirme."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "alojamiento_id": {"type": ["string", "null"], "description": "UUID si es edición (vacío si es creación)."},
                "titulo": {"type": ["string", "null"], "description": "Título del alojamiento."},
                "descripcion": {"type": ["string", "null"], "description": "Descripción breve."},
                "tipoPropiedad": {"type": ["string", "null"], "description": "CASA o HOTEL."},
                "modalidad": {"type": ["string", "null"], "description": "PROPIEDAD_COMPLETA o HOTEL_HOSTAL."},
                "ciudad": {"type": ["string", "null"], "description": "Ciudad en Bolivia."},
                "departamento": {"type": ["string", "null"], "description": "Departamento en Bolivia."},
                "precioBaseNoche": {"type": ["number", "null"], "description": "Precio por noche en BOB."},
                "imagenUrl": {"type": ["string", "null"], "description": "URL de imagen de portada si existe."},
            },
            "required": [],
        },
    },
}

TOOL_CAMBIAR_ESTADO_LOTE_HITL = {
    "type": "function",
    "function": {
        "name": "cambiar_estado_alojamientos_lote_hitl",
        "description": (
            "Lista los alojamientos que coinciden con el filtro (ej. tipoPropiedad=CASA) y prepara "
            "una tarjeta checklist HITL para cambiar su estado en lote tras confirmación."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "tipoPropiedad": {"type": ["string", "null"], "description": "Filtro opcional: CASA o HOTEL."},
                "estadoDestino": {
                    "type": "string",
                    "enum": ["PUBLICADO", "SUSPENDIDO", "OBSERVADO", "RECHAZADO", "EN_REVISION"],
                    "description": "Estado destino (ej. 'en mantenimiento'/'pausar' -> SUSPENDIDO).",
                },
                "motivo": {"type": ["string", "null"], "description": "Motivo opcional del cambio."},
                "ids": {"type": ["array", "null"], "items": {"type": "string"}, "description": "Lista opcional de IDs específicos."},
            },
            "required": ["estadoDestino"],
        },
    },
}

TOOL_ACTUALIZAR_FOTO_HITL = {
    "type": "function",
    "function": {
        "name": "actualizar_foto_alojamiento_hitl",
        "description": "Prepara confirmación HITL para subir la foto en caché y asociarla a un alojamiento.",
        "parameters": {
            "type": "object",
            "properties": {
                "alojamiento_id": {"type": "string", "description": "UUID del alojamiento."},
                "imagenDataUrl": {"type": ["string", "null"], "description": "DataURL base64 si está disponible."},
            },
            "required": ["alojamiento_id"],
        },
    },
}

# --- Rama 3: RESERVAS_OPERACION ---
TOOL_BUSCAR_ALOJAMIENTOS = {
    "type": "function",
    "function": {
        "name": "buscar_alojamientos",
        "description": "Busca alojamientos publicados en el catálogo de Aloja-Te filtrando por ciudad o modalidad.",
        "parameters": {
            "type": "object",
            "properties": {
                "ciudad": {"type": ["string", "null"], "description": "Ciudad o departamento (ej. Santa Cruz, La Paz)."},
                "modalidad": {"type": ["string", "null"], "description": "PROPIEDAD_COMPLETA o HOTEL_HOSTAL."},
            },
            "required": [],
        },
    },
}

TOOL_CONSULTAR_RESERVAS = {
    "type": "function",
    "function": {
        "name": "consultar_reservas",
        "description": "Consulta reservas reales según el rol en MS-02 (por reserva_id o las del usuario/anfitrión).",
        "parameters": {
            "type": "object",
            "properties": {
                "reserva_id": {"type": ["string", "null"], "description": "ID de reserva opcional."},
                "soloMias": {"type": ["boolean", "null"], "description": "True para consultar reservas del usuario/anfitrión actual."},
            },
            "required": [],
        },
    },
}

TOOL_VERIFICAR_DISPONIBILIDAD = {
    "type": "function",
    "function": {
        "name": "verificar_disponibilidad",
        "description": "Verifica disponibilidad de una unidad en MS-02 para un rango de fechas YYYY-MM-DD.",
        "parameters": {
            "type": "object",
            "properties": {
                "unidad_id": {"type": "string", "description": "ID de la unidad reservable."},
                "checkIn": {"type": "string", "description": "Fecha inicio YYYY-MM-DD."},
                "checkOut": {"type": "string", "description": "Fecha fin YYYY-MM-DD."},
            },
            "required": ["unidad_id", "checkIn", "checkOut"],
        },
    },
}

TOOL_GESTIONAR_RESERVA_HITL = {
    "type": "function",
    "function": {
        "name": "gestionar_reserva_hitl",
        "description": "Prepara confirmación HITL antes de mutar una reserva (CANCELAR, CHECK_IN o CHECK_OUT).",
        "parameters": {
            "type": "object",
            "properties": {
                "reserva_id": {"type": "string", "description": "ID de la reserva."},
                "accion": {"type": "string", "enum": ["CANCELAR", "CHECK_IN", "CHECK_OUT"]},
                "codigoCheckin": {"type": ["string", "null"], "description": "PIN de 6 dígitos si accion=CHECK_IN."},
            },
            "required": ["reserva_id", "accion"],
        },
    },
}

# --- Rama 4: MODERACION_RESENAS_HITL ---
TOOL_PREPARAR_MODERACION_HITL = {
    "type": "function",
    "function": {
        "name": "preparar_moderacion_resena_hitl",
        "description": "Prepara moderación o respuesta oficial sobre una reseña con confirmación humana HITL.",
        "parameters": {
            "type": "object",
            "properties": {
                "alojamiento_id": {"type": ["string", "null"], "description": "ID del alojamiento."},
                "resena_id": {"type": ["string", "null"], "description": "ID o referencia de la reseña."},
                "accion": {"type": ["string", "null"], "description": "OCULTAR_RESENA, PUBLICAR_RESPUESTA o MARCAR_REVISION."},
                "motivo": {"type": ["string", "null"], "description": "Motivo de la acción."},
                "respuesta_sugerida": {"type": ["string", "null"], "description": "Texto de respuesta al huésped si aplica."},
            },
            "required": [],
        },
    },
}

# --- Rama 5: REPORTES_PDF ---
TOOL_GENERAR_REPORTE_PDF = {
    "type": "function",
    "function": {
        "name": "generar_reporte_pdf",
        "description": "Consulta datos reales del Gateway/MS-02/MS-03 y genera un PDF descargable en base64.",
        "parameters": {
            "type": "object",
            "properties": {
                "tipoReporte": {
                    "type": "string",
                    "enum": ["RESENAS", "ALOJAMIENTOS", "RESERVAS", "FINANZAS"],
                    "description": "Tipo de reporte PDF a generar.",
                },
                "filtro": {"type": ["string", "null"], "description": "Filtro de texto opcional."},
                "ciudad": {"type": ["string", "null"], "description": "Ciudad opcional."},
                "estado": {"type": ["string", "null"], "description": "Estado opcional."},
            },
            "required": ["tipoReporte"],
        },
    },
}

TOOLS_POR_RAMA: dict[RamaIntencion, list[dict[str, Any]]] = {
    "ANALISIS_RESENAS": [
        TOOL_CLASIFICAR_RESENA,
        TOOL_ANALIZAR_RESENAS_ALOJAMIENTO,
    ],
    "GESTION_ALOJAMIENTOS": [
        TOOL_CONSULTAR_ALOJAMIENTOS,
        TOOL_PROPONER_ALOJAMIENTO_HITL,
        TOOL_CAMBIAR_ESTADO_LOTE_HITL,
        TOOL_ACTUALIZAR_FOTO_HITL,
    ],
    "RESERVAS_OPERACION": [
        TOOL_BUSCAR_ALOJAMIENTOS,
        TOOL_CONSULTAR_RESERVAS,
        TOOL_VERIFICAR_DISPONIBILIDAD,
        TOOL_GESTIONAR_RESERVA_HITL,
    ],
    "MODERACION_RESENAS_HITL": [
        TOOL_PREPARAR_MODERACION_HITL,
        TOOL_CLASIFICAR_RESENA,
    ],
    "REPORTES_PDF": [
        TOOL_GENERAR_REPORTE_PDF,
    ],
    "FUERA_DE_ALCANCE": [],
}


def obtener_tools_por_rama(rama: RamaIntencion) -> list[dict[str, Any]]:
    """Devuelve únicamente las tools de la rama seleccionada."""
    return TOOLS_POR_RAMA.get(rama, [])


def construir_system_prompt(
    rama: RamaIntencion,
    rol: str,
    user_id: str | None,
    ruta_actual: str,
    draft_state: dict[str, Any] | None = None,
) -> str:
    """Construye un System Prompt corto y focalizado con RBAC y ESTADO_ACTIVO."""
    estado_json = json.dumps(draft_state or {}, ensure_ascii=False)

    reglas_rama = {
        "ANALISIS_RESENAS": (
            "Analiza o clasifica reseñas usando `clasificar_resena` o `analizar_resenas_alojamiento`. "
            "PROHIBIDO inventar sentimientos o probabilidades. Si falta texto e ID, pide los datos faltantes."
        ),
        "GESTION_ALOJAMIENTOS": (
            "Gestiona alojamientos según el rol: CLIENTE solo consulta; ANFITRION solo sus propiedades; ADMIN todas. "
            "Para crear/editar usa `proponer_crear_editar_alojamiento_hitl` pasando SOLO campos nuevos (el sistema fusiona ESTADO_ACTIVO). "
            "Para cambios masivos ('en mantenimiento'/'pausar'->SUSPENDIDO) usa `cambiar_estado_alojamientos_lote_hitl`."
        ),
        "RESERVAS_OPERACION": (
            "Consulta alojamientos publicados, reservas propias/del anfitrión o disponibilidad real en MS-02. "
            "Para cancelar o hacer check-in/check-out usa `gestionar_reserva_hitl`."
        ),
        "MODERACION_RESENAS_HITL": (
            "Prepara moderación o respuesta oficial usando `preparar_moderacion_resena_hitl`. "
            "Pasa SOLO campos nuevos; no repitas preguntas ya respondidas en ESTADO_ACTIVO."
        ),
        "REPORTES_PDF": (
            "Genera el reporte PDF real con `generar_reporte_pdf`. El sistema devolverá la tarjeta de descarga automáticamente."
        ),
        "FUERA_DE_ALCANCE": (
            "La solicitud está fuera de tu alcance. Explica brevemente qué sí puedes hacer en Aloja-Te."
        ),
    }[rama]

    return (
        f"Eres el Copiloto IA oficial de Aloja-Te Bolivia.\n"
        f"ROL_USUARIO={rol} | USER_ID={user_id or 'ANONIMO'} | RUTA_ACTUAL={ruta_actual} | RAMA={rama}\n"
        f"ESTADO_ACTIVO={estado_json}\n\n"
        f"REGLAS ESTRICTAS:\n"
        f"1. {reglas_rama}\n"
        f"2. Nunca respondas pasos manuales ni JSON crudo al usuario; usa las herramientas disponibles.\n"
        f"3. Si una herramienta devuelve error, falta de permisos por rol o falta de datos, explícalo con claridad.\n"
        f"4. Responde siempre en español claro y conciso."
    )
