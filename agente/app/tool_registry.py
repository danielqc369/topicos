"""Catálogo jerárquico (Árbol de Tools) por 4 tipos, RBAC por rol y PromptBuilder."""

import json
from typing import Any
from app.router_ramas import RamaIntencion

# =============================================================================
# 1. DEFINICIÓN DE HERRAMIENTAS POR LOS 4 TIPOS
#    Tipos: READ_ONLY | HITL | EXPORTACION | IMPORTACION
# =============================================================================

# -----------------------------------------------------------------------------
# TIPO 1: READ_ONLY (Consultas, búsqueda parametrizada y análisis NLP sin mutar)
# -----------------------------------------------------------------------------
TOOL_BUSCAR_ALOJAMIENTOS = {
    "type": "function",
    "function": {
        "name": "buscar_alojamientos",
        "description": (
            "Busca alojamientos en Aloja-Te parametrizados por tipoPropiedad ('CASA', 'HOTEL', 'TODOS'), "
            "departamento (ej. 'Santa Cruz', 'La Paz'), ciudad (ej. 'Cotoca'), estadoPublicacion (solo HOST/ADMIN), "
            "rango de precios en BOB, soloMios (bool) y agruparPorDepartamento (bool para conteo por departamento y tipo)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "tipoPropiedad": {"type": ["string", "null"], "description": "CASA, HOTEL o TODOS."},
                "departamento": {"type": ["string", "null"], "description": "Departamento en Bolivia (ej. Santa Cruz, La Paz, Cochabamba)."},
                "ciudad": {"type": ["string", "null"], "description": "Ciudad o provincia opcional (ej. Cotoca)."},
                "modalidad": {"type": ["string", "null"], "description": "CASA_DEPARTAMENTO, PROPIEDAD_COMPLETA o HOTEL_HOSTAL."},
                "estadoPublicacion": {"type": ["string", "null"], "description": "PUBLICADO, PENDIENTE, SUSPENDIDO, OBSERVADO, RECHAZADO."},
                "soloMios": {"type": ["boolean", "null"], "description": "True para consultar solo propiedades del usuario actual."},
                "agruparPorDepartamento": {"type": ["boolean", "null"], "description": "True para devolver conteo exacto de casas y hoteles por departamento."},
                "precioMin": {"type": ["number", "null"], "description": "Precio mínimo por noche en BOB."},
                "precioMax": {"type": ["number", "null"], "description": "Precio máximo por noche en BOB."},
            },
            "required": [],
        },
    },
}

TOOL_CONSULTAR_ALOJAMIENTOS = {
    "type": "function",
    "function": {
        "name": "consultar_alojamientos",
        "description": (
            "Consulta alojamientos según el rol: todos/pendientes (ADMIN), propios (ANFITRION) o publicados (CLIENTE). "
            "Soporta filtro por departamento, ciudad, tipoPropiedad ('CASA'/'HOTEL'), estadoPublicacion y agruparPorDepartamento."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "departamento": {"type": ["string", "null"], "description": "Filtro opcional de departamento (ej. Santa Cruz)."},
                "ciudad": {"type": ["string", "null"], "description": "Filtro opcional de ciudad/provincia (ej. Cotoca)."},
                "tipoPropiedad": {"type": ["string", "null"], "description": "Filtro opcional: CASA o HOTEL."},
                "estadoPublicacion": {"type": ["string", "null"], "description": "Filtro opcional: PENDIENTE, PUBLICADO, SUSPENDIDO, OBSERVADO, RECHAZADO."},
                "soloMios": {"type": ["boolean", "null"], "description": "True para consultar solo alojamientos del usuario actual."},
                "agruparPorDepartamento": {"type": ["boolean", "null"], "description": "True para incluir conteo agrupado por departamento y tipo."},
            },
            "required": [],
        },
    },
}

TOOL_OBTENER_DETALLE_ALOJAMIENTO = {
    "type": "function",
    "function": {
        "name": "obtener_detalle_alojamiento",
        "description": "Obtiene el detalle completo de un alojamiento por su ID o título, incluyendo habitaciones/unidades y precios reales en BOB.",
        "parameters": {
            "type": "object",
            "properties": {
                "alojamiento_id": {"type": ["string", "null"], "description": "UUID del alojamiento."},
                "titulo": {"type": ["string", "null"], "description": "Título aproximado si no se tiene el UUID."},
            },
            "required": [],
        },
    },
}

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
                "texto": {"type": "string", "description": "Texto literal de la reseña a clasificar."},
            },
            "required": ["texto"],
        },
    },
}

TOOL_ANALIZAR_RESENAS_ALOJAMIENTO = {
    "type": "function",
    "function": {
        "name": "analizar_resenas_alojamiento",
        "description": "Obtiene las reseñas reales de un alojamiento desde Aloja-Te y las clasifica en lote con el modelo de Tópicos.",
        "parameters": {
            "type": "object",
            "properties": {
                "alojamiento_id": {"type": ["string", "null"], "description": "UUID del alojamiento a analizar."},
                "titulo": {"type": ["string", "null"], "description": "Título del alojamiento si no se conoce el UUID."},
            },
            "required": [],
        },
    },
}

TOOL_ANALIZAR_RESENAS_MIS_PROPIEDADES = {
    "type": "function",
    "function": {
        "name": "analizar_resenas_mis_propiedades",
        "description": (
            "Analiza las reseñas reales de todas las propiedades del anfitrión (o todas si es ADMIN), "
            "clasificando en POSITIVO/NEUTRO/NEGATIVO con el modelo de Tópicos y ordenando por más negativas o positivas."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filtroSentimiento": {"type": ["string", "null"], "description": "NEGATIVO, POSITIVO, NEUTRO o TODOS."},
                "orden": {"type": ["string", "null"], "description": "MAS_NEGATIVAS o MAS_POSITIVAS."},
                "departamento": {"type": ["string", "null"], "description": "Departamento opcional para filtrar propiedades."},
            },
            "required": [],
        },
    },
}

TOOL_CONSULTAR_RESERVAS = {
    "type": "function",
    "function": {
        "name": "consultar_reservas",
        "description": "Consulta reservas reales según el rol en MS-02 (por reserva_id, estado o las del usuario/anfitrión).",
        "parameters": {
            "type": "object",
            "properties": {
                "reserva_id": {"type": ["string", "null"], "description": "ID de reserva opcional."},
                "estado": {"type": ["string", "null"], "description": "Filtro opcional: PENDIENTE_PAGO, CONFIRMADA, EN_CURSO, COMPLETADA, CANCELADA."},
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
        "description": "Verifica disponibilidad de una unidad/habitación en MS-02 para un rango de fechas YYYY-MM-DD.",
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

TOOL_CONSULTAR_FINANZAS_ANFITRION = {
    "type": "function",
    "function": {
        "name": "consultar_finanzas_anfitrion",
        "description": "Consulta ingresos brutos, comisiones, montos netos y estado de liquidaciones reales en MS-03.",
        "parameters": {
            "type": "object",
            "properties": {
                "tipoConsulta": {"type": ["string", "null"], "description": "RESUMEN, LIQUIDACIONES o COMISIONES."},
            },
            "required": [],
        },
    },
}

TOOL_CONSULTAR_METRICAS_PLATAFORMA = {
    "type": "function",
    "function": {
        "name": "consultar_metricas_plataforma",
        "description": "Consolida métricas globales de Aloja-Te (alojamientos por departamento/estado/tipo, reservas y usuarios). Solo ADMINISTRADOR.",
        "parameters": {
            "type": "object",
            "properties": {
                "ambito": {"type": ["string", "null"], "description": "GENERAL, ALOJAMIENTOS_POR_DEPARTAMENTO, RESERVAS o USUARIOS."},
            },
            "required": [],
        },
    },
}

TOOL_CONSULTAR_USUARIOS = {
    "type": "function",
    "function": {
        "name": "consultar_usuarios",
        "description": "Consulta la lista de usuarios del sistema y sus roles (solo ADMINISTRADOR).",
        "parameters": {
            "type": "object",
            "properties": {
                "rolFiltro": {"type": ["string", "null"], "description": "CLIENTE, ANFITRION o ADMINISTRADOR."},
                "estado": {"type": ["string", "null"], "description": "ACTIVO, PENDIENTE_VERIFICACION, SUSPENDIDO."},
            },
            "required": [],
        },
    },
}

TOOL_LISTAR_ATENCION_ADMIN = {
    "type": "function",
    "function": {
        "name": "listar_alojamientos_atencion_admin",
        "description": "Lista alojamientos en PENDIENTE, EN_REVISION o que requieren atención administrativa. Solo ADMINISTRADOR.",
        "parameters": {
            "type": "object",
            "properties": {
                "filtro": {"type": ["string", "null"], "description": "PENDIENTE, EN_REVISION, ATENCION o TODOS."},
            },
            "required": [],
        },
    },
}

TOOL_RECOMENDAR_ALOJAMIENTOS_CLIENTE = {
    "type": "function",
    "function": {
        "name": "recomendar_alojamientos_cliente",
        "description": "Recomienda alojamientos publicados según presupuesto máximo en BOB, departamento, tipo (CASA/HOTEL) y huéspedes.",
        "parameters": {
            "type": "object",
            "properties": {
                "departamento": {"type": ["string", "null"], "description": "Departamento en Bolivia (ej. Santa Cruz)."},
                "tipoPropiedad": {"type": ["string", "null"], "description": "CASA, HOTEL o TODOS."},
                "presupuestoMax": {"type": ["number", "null"], "description": "Presupuesto máximo por noche en BOB."},
                "huespedes": {"type": ["integer", "null"], "description": "Cantidad mínima de huéspedes."},
            },
            "required": [],
        },
    },
}

TOOL_COMPARAR_ALOJAMIENTOS = {
    "type": "function",
    "function": {
        "name": "comparar_alojamientos",
        "description": "Compara alojamientos publicados (precio por noche, tipo, departamento/ciudad y capacidad) filtrando por departamento o títulos.",
        "parameters": {
            "type": "object",
            "properties": {
                "departamento": {"type": ["string", "null"], "description": "Departamento opcional."},
                "titulos": {"type": ["array", "null"], "items": {"type": "string"}, "description": "Lista opcional de títulos a comparar."},
            },
            "required": [],
        },
    },
}

TOOL_CONSULTAR_ESTADISTICAS_ANFITRION = {
    "type": "function",
    "function": {
        "name": "consultar_estadisticas_anfitrion",
        "description": "Devuelve estadísticas consolidadas del anfitrión: conteo por estado (PUBLICADO/PENDIENTE/EN_REVISION/OBSERVADO), por departamento/tipo, reservas e ingresos netos.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
}

TOOL_CONSULTAR_CALENDARIO_OCUPACION = {
    "type": "function",
    "function": {
        "name": "consultar_calendario_ocupacion",
        "description": "Consulta próximas fechas ocupadas, reservas confirmadas y huéspedes en curso (check-in/check-out) para propiedades del anfitrión.",
        "parameters": {
            "type": "object",
            "properties": {
                "estado": {"type": ["string", "null"], "description": "Opcional: CONFIRMADA, EN_CURSO o TODAS."},
            },
            "required": [],
        },
    },
}

TOOL_AUDITAR_TRAZAS_AGENTE = {
    "type": "function",
    "function": {
        "name": "auditar_trazas_agente",
        "description": "Audita las últimas ejecuciones del Copiloto IA (ramas usadas, tools, errores). Solo ADMINISTRADOR.",
        "parameters": {
            "type": "object",
            "properties": {
                "limite": {"type": ["integer", "null"], "description": "Cantidad de trazas recientes (por defecto 15)."},
            },
            "required": [],
        },
    },
}

# -----------------------------------------------------------------------------
# TIPO 2: HITL (Human-in-the-Loop — toda mutación requiere confirmación humana)
# -----------------------------------------------------------------------------
TOOL_PROPONER_ALOJAMIENTO_HITL = {
    "type": "function",
    "function": {
        "name": "proponer_crear_editar_alojamiento_hitl",
        "description": (
            "SOLO para crear o editar UN (1) alojamiento individual combinando con ESTADO_ACTIVO y abriendo "
            "un formulario interactivo editable (HITL). PROHIBIDO usarla si el usuario envía varios alojamientos "
            "en CSV o lote: en ese caso solicita tipoTool='IMPORTACION' y usa importar_alojamientos_lote_hitl."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "alojamiento_id": {"type": ["string", "null"], "description": "UUID si es edición (vacío si es creación)."},
                "titulo": {"type": ["string", "null"], "description": "Título del alojamiento."},
                "descripcion": {"type": ["string", "null"], "description": "Descripción breve."},
                "tipoPropiedad": {"type": ["string", "null"], "description": "CASA o HOTEL."},
                "modalidad": {"type": ["string", "null"], "description": "CASA_DEPARTAMENTO o HOTEL_HOSTAL."},
                "ciudad": {"type": ["string", "null"], "description": "Ciudad o provincia en Bolivia."},
                "departamento": {"type": ["string", "null"], "description": "Departamento en Bolivia (ej. Santa Cruz)."},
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
            "Lista los alojamientos que coinciden con el filtro (tipoPropiedad, departamento, ids) y prepara "
            "una tarjeta checklist HITL para cambiar su estado en lote tras confirmación."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "tipoPropiedad": {"type": ["string", "null"], "description": "CASA o HOTEL."},
                "departamento": {"type": ["string", "null"], "description": "Departamento opcional (ej. Santa Cruz)."},
                "estadoDestino": {
                    "type": "string",
                    "enum": ["PUBLICADO", "SUSPENDIDO", "OBSERVADO", "RECHAZADO", "EN_REVISION"],
                    "description": "Estado destino (ej. mantenimiento/pausar -> SUSPENDIDO).",
                },
                "motivo": {"type": ["string", "null"], "description": "Motivo opcional del cambio."},
                "ids": {"type": ["array", "null"], "items": {"type": "string"}, "description": "Lista opcional de IDs específicos."},
            },
            "required": ["estadoDestino"],
        },
    },
}

TOOL_PROPONER_AJUSTE_PRECIO_LOTE_HITL = {
    "type": "function",
    "function": {
        "name": "proponer_ajuste_precio_lote_hitl",
        "description": (
            "Busca propiedades del anfitrión (por departamento y tipoPropiedad CASA/HOTEL), calcula el nuevo precio por noche "
            "aplicando porcentaje (+5, -10) y genera checklist HITL para desmarcar las no deseadas."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "departamento": {"type": ["string", "null"], "description": "Departamento o ciudad (ej. Santa Cruz)."},
                "tipoPropiedad": {"type": ["string", "null"], "description": "CASA o HOTEL (opcional)."},
                "porcentaje": {"type": "number", "description": "Porcentaje de ajuste (ej. 5 para +5%, -10 para -10%)."},
            },
            "required": ["porcentaje"],
        },
    },
}

TOOL_GESTIONAR_UNIDAD_HITL = {
    "type": "function",
    "function": {
        "name": "gestionar_unidad_habitacion_hitl",
        "description": "Prepara creación, edición de precio/capacidad o baja de una habitación/unidad reservable con confirmación HITL.",
        "parameters": {
            "type": "object",
            "properties": {
                "accion": {"type": "string", "enum": ["CREAR", "EDITAR_PRECIO", "ELIMINAR"]},
                "alojamiento_id": {"type": ["string", "null"], "description": "UUID del alojamiento."},
                "unidad_id": {"type": ["string", "null"], "description": "UUID de la unidad (para EDITAR_PRECIO o ELIMINAR)."},
                "nombre": {"type": ["string", "null"], "description": "Nombre de la habitación o unidad."},
                "precioNoche": {"type": ["number", "null"], "description": "Nuevo precio por noche en BOB."},
                "capacidadHuespedes": {"type": ["integer", "null"], "description": "Capacidad de huéspedes."},
            },
            "required": ["accion"],
        },
    },
}

TOOL_SUSPENDER_BAJA_ALOJAMIENTO_HITL = {
    "type": "function",
    "function": {
        "name": "suspender_o_baja_alojamiento_hitl",
        "description": "Prepara tarjeta HITL para suspender o dar de baja un alojamiento específico por título o ID.",
        "parameters": {
            "type": "object",
            "properties": {
                "alojamiento_id": {"type": ["string", "null"], "description": "UUID del alojamiento."},
                "titulo": {"type": ["string", "null"], "description": "Título del alojamiento si no se tiene UUID."},
                "motivo": {"type": ["string", "null"], "description": "Motivo de la suspensión o baja."},
            },
            "required": [],
        },
    },
}

TOOL_ACTUALIZAR_PROPIEDADES_LOTE_HITL = {
    "type": "function",
    "function": {
        "name": "actualizar_propiedades_lote_hitl",
        "description": (
            "Actualiza en lote horarioEntrada (check-in), horarioSalida (check-out), politicas o descripcion "
            "de propiedades filtradas por departamento, ciudad, tipoPropiedad (CASA/HOTEL) o titulo con checklist HITL."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "departamento": {"type": ["string", "null"], "description": "Departamento (ej. Santa Cruz)."},
                "ciudad": {"type": ["string", "null"], "description": "Ciudad opcional (ej. Cotoca)."},
                "tipoPropiedad": {"type": ["string", "null"], "description": "CASA, HOTEL o TODOS."},
                "titulo": {"type": ["string", "null"], "description": "Título aproximado opcional."},
                "horarioEntrada": {"type": ["string", "null"], "description": "Hora check-in (ej. '08:00')."},
                "horarioSalida": {"type": ["string", "null"], "description": "Hora check-out (ej. '22:00')."},
                "politicas": {"type": ["string", "null"], "description": "Normas o políticas opcionales."},
                "descripcion": {"type": ["string", "null"], "description": "Descripción opcional."},
                "direccion": {"type": ["string", "null"], "description": "Dirección física opcional."},
            },
            "required": [],
        },
    },
}

TOOL_EDITAR_PERFIL_HITL = {
    "type": "function",
    "function": {
        "name": "editar_perfil_hitl",
        "description": (
            "Prepara edición HITL del perfil del usuario actual (nombre, apellido, telefono, bancoNombre, "
            "numeroCuentaBancaria o foto de perfil precargada)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "nombre": {"type": ["string", "null"], "description": "Nuevo nombre."},
                "apellido": {"type": ["string", "null"], "description": "Nuevo apellido."},
                "telefono": {"type": ["string", "null"], "description": "Nuevo teléfono."},
                "bancoNombre": {"type": ["string", "null"], "description": "Banco (solo anfitrión/admin)."},
                "numeroCuentaBancaria": {"type": ["string", "null"], "description": "Número de cuenta (solo anfitrión/admin)."},
                "usarFotoAdjunta": {"type": ["boolean", "null"], "description": "True si se asignará la foto adjunta al perfil."},
            },
            "required": [],
        },
    },
}

TOOL_BUSCAR_HABITACIONES_PROPIEDADES = {
    "type": "function",
    "function": {
        "name": "buscar_habitaciones_propiedades",
        "description": (
            "Busca habitaciones/unidades dentro de hoteles o propiedades filtrando por departamento, ciudad (ej. Cotoca), "
            "titulo del hotel (ej. Rizor), nombreHabitacion (ej. Suite Presidencial), precioMin, precioMax o capacidadMin."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "departamento": {"type": ["string", "null"], "description": "Departamento en Bolivia (ej. Santa Cruz)."},
                "ciudad": {"type": ["string", "null"], "description": "Ciudad o provincia (ej. Cotoca)."},
                "titulo": {"type": ["string", "null"], "description": "Nombre aproximado del hotel/alojamiento (ej. Rizor)."},
                "nombreHabitacion": {"type": ["string", "null"], "description": "Nombre aproximado de la habitación (ej. Suite Presidencial)."},
                "precioMin": {"type": ["number", "null"], "description": "Precio mínimo por noche en BOB."},
                "precioMax": {"type": ["number", "null"], "description": "Precio máximo por noche en BOB."},
                "capacidadMin": {"type": ["integer", "null"], "description": "Capacidad mínima de huéspedes."},
                "soloMios": {"type": ["boolean", "null"], "description": "True para buscar solo en propiedades del anfitrión actual."},
            },
            "required": [],
        },
    },
}

TOOL_AJUSTAR_PRECIO_HABITACIONES_HITL = {
    "type": "function",
    "function": {
        "name": "ajustar_precio_habitaciones_hitl",
        "description": (
            "Busca habitaciones específicas (ej. 'Suite') dentro de hoteles filtrados por departamento, ciudad y titulo, "
            "calcula el nuevo precio por porcentaje o monto fijo y abre checklist HITL para confirmar."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "departamento": {"type": ["string", "null"], "description": "Departamento opcional."},
                "ciudad": {"type": ["string", "null"], "description": "Ciudad opcional."},
                "titulo": {"type": ["string", "null"], "description": "Nombre del hotel opcional."},
                "nombreHabitacion": {"type": ["string", "null"], "description": "Nombre de la habitación (ej. Suite)."},
                "porcentaje": {"type": ["number", "null"], "description": "Porcentaje de ajuste (ej. 10 para +10%, -5 para -5%)."},
                "nuevoPrecio": {"type": ["number", "null"], "description": "Opcional: precio fijo exacto en BOB si no se usa porcentaje."},
            },
            "required": [],
        },
    },
}

TOOL_MODERAR_ALOJAMIENTOS_LOTE_ADMIN_HITL = {
    "type": "function",
    "function": {
        "name": "moderar_alojamientos_lote_admin_hitl",
        "description": (
            "Filtra alojamientos por estadoActual (PENDIENTE, EN_REVISION, OBSERVADO), departamento o tipoPropiedad "
            "y prepara checklist HITL para ACEPTAR, OBSERVAR, RECHAZAR o SUSPENDER en lote. Solo ADMINISTRADOR."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "estadoActual": {"type": ["string", "null"], "description": "PENDIENTE, EN_REVISION, OBSERVADO o PUBLICADO."},
                "departamento": {"type": ["string", "null"], "description": "Departamento opcional."},
                "tipoPropiedad": {"type": ["string", "null"], "description": "CASA o HOTEL opcional."},
                "accion": {"type": "string", "enum": ["ACEPTAR", "OBSERVAR", "RECHAZAR", "SUSPENDER", "REACTIVAR"]},
                "motivo": {"type": ["string", "null"], "description": "Motivo administrativo (obligatorio para OBSERVAR/RECHAZAR/SUSPENDER)."},
            },
            "required": ["accion"],
        },
    },
}

TOOL_CONSULTAR_FINANZAS_COMISIONES_ADMIN = {
    "type": "function",
    "function": {
        "name": "consultar_finanzas_comisiones_admin",
        "description": "Consulta global de pagos, comisiones de plataforma y liquidaciones en MS-03. Solo ADMINISTRADOR.",
        "parameters": {
            "type": "object",
            "properties": {
                "estado": {"type": ["string", "null"], "description": "PENDIENTE, PAGADA o TODAS."},
            },
            "required": [],
        },
    },
}

TOOL_GESTIONAR_LIQUIDACION_ADMIN_HITL = {
    "type": "function",
    "function": {
        "name": "gestionar_liquidacion_admin_hitl",
        "description": "Lista liquidaciones pendientes de pago a anfitriones y prepara checklist HITL para aprobar/liquidar. Solo ADMINISTRADOR.",
        "parameters": {
            "type": "object",
            "properties": {
                "motivo": {"type": ["string", "null"], "description": "Referencia o nota de liquidación."},
            },
            "required": [],
        },
    },
}

TOOL_ACTUALIZAR_FOTO_HITL = {
    "type": "function",
    "function": {
        "name": "actualizar_foto_alojamiento_hitl",
        "description": (
            "Asigna una foto (precargada en caché o URL) a un alojamiento, a una habitación específica de hotel o al perfil. "
            "Busca globalmente por departamento, ciudad (ej. Cotoca), titulo del hotel (ej. Rizor) y nombreHabitacion (ej. Suite Presidencial); "
            "si hay varios hoteles/habitaciones homónimos (ej. Rizor del Sur vs Rizor del Norte), abre checklist HITL para elegir."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "destino": {"type": ["string", "null"], "description": "ALOJAMIENTO, HABITACION o PERFIL."},
                "alojamiento_id": {"type": ["string", "null"], "description": "UUID del alojamiento si se conoce."},
                "unidad_id": {"type": ["string", "null"], "description": "UUID de la habitación si se conoce."},
                "tipoPropiedad": {"type": ["string", "null"], "description": "CASA o HOTEL opcional."},
                "titulo": {"type": ["string", "null"], "description": "Nombre aproximado del hotel/alojamiento (ej. Rizor)."},
                "nombreHabitacion": {"type": ["string", "null"], "description": "Nombre aproximado de la habitación/suite (ej. Suite Presidencial)."},
                "departamento": {"type": ["string", "null"], "description": "Departamento (ej. Santa Cruz)."},
                "ciudad": {"type": ["string", "null"], "description": "Ciudad o provincia (ej. Cotoca)."},
                "imagenUrl": {"type": ["string", "null"], "description": "URL https://... si el usuario pegó un enlace."},
                "imagenDataUrl": {"type": ["string", "null"], "description": "DataURL base64 si está disponible."},
            },
            "required": [],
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

TOOL_GESTIONAR_USUARIO_HITL = {
    "type": "function",
    "function": {
        "name": "gestionar_usuario_hitl",
        "description": "Prepara cambio de estado de un usuario (ACTIVO, SUSPENDIDO, BLOQUEADO) con confirmación HITL. Solo ADMINISTRADOR.",
        "parameters": {
            "type": "object",
            "properties": {
                "usuario_id": {"type": ["string", "null"], "description": "UUID del usuario."},
                "email": {"type": ["string", "null"], "description": "Email del usuario si no se conoce el UUID."},
                "estadoDestino": {"type": "string", "enum": ["ACTIVO", "SUSPENDIDO", "BLOQUEADO"]},
                "motivo": {"type": ["string", "null"], "description": "Motivo administrativo."},
            },
            "required": ["estadoDestino"],
        },
    },
}

TOOL_MODERAR_ALOJAMIENTO_ADMIN_HITL = {
    "type": "function",
    "function": {
        "name": "moderar_alojamiento_admin_hitl",
        "description": "Prepara decisión administrativa HITL sobre un alojamiento: ACEPTAR, OBSERVAR, RECHAZAR, SUSPENDER, REACTIVAR o REINTENTAR_REVISION. Solo ADMINISTRADOR.",
        "parameters": {
            "type": "object",
            "properties": {
                "alojamiento_id": {"type": ["string", "null"], "description": "UUID del alojamiento."},
                "titulo": {"type": ["string", "null"], "description": "Título del alojamiento si no se conoce el UUID."},
                "accion": {"type": "string", "enum": ["ACEPTAR", "OBSERVAR", "RECHAZAR", "SUSPENDER", "REACTIVAR", "REINTENTAR_REVISION"]},
                "motivo": {"type": ["string", "null"], "description": "Motivo (requerido para OBSERVAR, RECHAZAR o SUSPENDER)."},
            },
            "required": ["accion"],
        },
    },
}

TOOL_DUPLICAR_ALOJAMIENTO_HITL = {
    "type": "function",
    "function": {
        "name": "duplicar_alojamiento_hitl",
        "description": "Clona una propiedad existente precargando sus datos en un formulario HITL para crear una nueva sucursal rápidamente.",
        "parameters": {
            "type": "object",
            "properties": {
                "tituloOrigen": {"type": "string", "description": "Título de la propiedad a clonar."},
                "nuevoTitulo": {"type": ["string", "null"], "description": "Título para la nueva propiedad."},
                "nuevoDepartamento": {"type": ["string", "null"], "description": "Nuevo departamento opcional."},
                "nuevaCiudad": {"type": ["string", "null"], "description": "Nueva ciudad opcional."},
            },
            "required": ["tituloOrigen"],
        },
    },
}

TOOL_PROPONER_CREAR_RESERVA_HITL = {
    "type": "function",
    "function": {
        "name": "proponer_crear_reserva_hitl",
        "description": "Prepara una nueva reserva con confirmación HITL antes de crearla en MS-02 (CLIENTE/ANFITRION/ADMIN).",
        "parameters": {
            "type": "object",
            "properties": {
                "titulo": {"type": ["string", "null"], "description": "Título del alojamiento deseado."},
                "unidad_id": {"type": ["string", "null"], "description": "UUID de la unidad/habitación."},
                "checkIn": {"type": "string", "description": "Fecha entrada YYYY-MM-DD."},
                "checkOut": {"type": "string", "description": "Fecha salida YYYY-MM-DD."},
                "cantidadHuespedes": {"type": ["integer", "null"], "description": "Cantidad de huéspedes (por defecto 2)."},
            },
            "required": ["checkIn", "checkOut"],
        },
    },
}

# -----------------------------------------------------------------------------
# TIPO 3: EXPORTACION (Reportes PDF y CSV descargables)
# -----------------------------------------------------------------------------
TOOL_GENERAR_REPORTE_PDF = {
    "type": "function",
    "function": {
        "name": "generar_reporte_pdf",
        "description": (
            "Genera un reporte PDF tabular real con los datos de Aloja-Te a partir de una consultaNatural "
            "(o tipoReporte) y devuelve pdfBase64, filename y rutaReportes (/reportes?q=...) para verlo en el módulo de Reportes."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "consultaNatural": {"type": ["string", "null"], "description": "Consulta exacta del usuario en lenguaje natural."},
                "tipoReporte": {
                    "type": ["string", "null"],
                    "enum": ["RESENAS", "ALOJAMIENTOS", "RESERVAS", "FINANZAS", "USUARIOS"],
                    "description": "Tipo de reporte PDF si se especifica.",
                },
                "departamento": {"type": ["string", "null"], "description": "Filtro opcional de departamento (ej. Santa Cruz)."},
                "tipoPropiedad": {"type": ["string", "null"], "description": "Filtro opcional: CASA o HOTEL."},
                "estado": {"type": ["string", "null"], "description": "Estado opcional."},
                "columnas": {
                    "type": ["array", "null"],
                    "items": {"type": "string"},
                    "description": (
                        "Lista ESTRICTA de columnas que pidió el usuario (ej. ['Nombre', 'Departamento', 'Precio (BOB)']). "
                        "Si pide 'solo X, Y, Z', envía ÚNICAMENTE esas columnas."
                    ),
                },
            },
            "required": [],
        },
    },
}

TOOL_EXPORTAR_DATOS_CSV = {
    "type": "function",
    "function": {
        "name": "exportar_datos_csv",
        "description": "Exporta datos reales en formato CSV estructurado (alojamientos, reservas, finanzas o usuarios) listo para descarga.",
        "parameters": {
            "type": "object",
            "properties": {
                "entidad": {"type": "string", "enum": ["ALOJAMIENTOS", "RESERVAS", "FINANZAS", "USUARIOS"]},
                "departamento": {"type": ["string", "null"], "description": "Departamento opcional."},
                "tipoPropiedad": {"type": ["string", "null"], "description": "CASA o HOTEL opcional."},
            },
            "required": ["entidad"],
        },
    },
}

# -----------------------------------------------------------------------------
# TIPO 4: IMPORTACION (Carga masiva y validación previa con HITL / Tópicos)
# -----------------------------------------------------------------------------
TOOL_IMPORTAR_ALOJAMIENTOS_LOTE_HITL = {
    "type": "function",
    "function": {
        "name": "importar_alojamientos_lote_hitl",
        "description": (
            "Importa y valida una lista de alojamientos en formato CSV o texto estructurado "
            "(titulo,tipoPropiedad,departamento,ciudad,precioNoche) y genera checklist HITL para crearlos."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "contenido": {"type": "string", "description": "Líneas CSV o texto con los alojamientos a importar."},
                "formato": {"type": ["string", "null"], "description": "CSV o JSON (por defecto CSV)."},
            },
            "required": ["contenido"],
        },
    },
}

TOOL_IMPORTAR_TARIFAS_CSV_HITL = {
    "type": "function",
    "function": {
        "name": "importar_tarifas_csv_hitl",
        "description": (
            "Importa una tabla CSV de tarifas (titulo_o_id,precio_noche) para propiedades existentes "
            "y genera tarjeta checklist HITL para aplicar los nuevos precios."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "contenidoCsv": {"type": "string", "description": "Filas CSV 'titulo_o_id,precio_noche'."},
            },
            "required": ["contenidoCsv"],
        },
    },
}

TOOL_CLASIFICAR_RESENAS_LOTE_IMPORTADAS = {
    "type": "function",
    "function": {
        "name": "clasificar_resenas_lote_importadas",
        "description": (
            "Importa múltiples reseñas separadas por saltos de línea o ';' y las clasifica en lote "
            "con el modelo supervisado de Tópicos, devolviendo conteo positivo/neutro/negativo."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "listaComentarios": {"type": "string", "description": "Comentarios separados por salto de línea o punto y coma."},
            },
            "required": ["listaComentarios"],
        },
    },
}

TOOL_GESTIONAR_FOTOS_EXISTENTES_HITL = {
    "type": "function",
    "function": {
        "name": "gestionar_fotos_existentes_hitl",
        "description": (
            "Opera sobre fotografías ya guardadas en un alojamiento: LISTAR todas las fotos (Pos 1, 2, 3...), "
            "PONER_PRINCIPAL (poner la foto N o la última subida como Pos 1 / Portada Principal) o ELIMINAR (borrar foto N con miniatura HITL)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "accion": {"type": "string", "enum": ["LISTAR", "PONER_PRINCIPAL", "ELIMINAR"]},
                "titulo": {"type": ["string", "null"], "description": "Título del alojamiento (si no se usa el último activo)."},
                "alojamiento_id": {"type": ["string", "null"], "description": "UUID del alojamiento opcional."},
                "posicion": {"type": ["integer", "null"], "description": "Número de foto (1, 2, 3, 4...)."},
                "usarUltimaFoto": {"type": ["boolean", "null"], "description": "True si el usuario dijo 'esa foto' refiriéndose a la última subida."},
            },
            "required": ["accion"],
        },
    },
}

TOOL_REPORTAR_CAPACIDAD_FALTANTE = {
    "type": "function",
    "function": {
        "name": "reportar_capacidad_faltante",
        "description": (
            "Registra automáticamente en el reporte de brechas (tool_gaps) cuando el usuario pide una acción "
            "válida de Aloja-Te pero ninguna tool existente la soporta."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "accion_faltante": {"type": "string", "description": "Nombre corto de la capacidad faltante."},
                "entidad": {"type": ["string", "null"], "description": "Entidad afectada (ej. FOTOGRAFIAS, CUPONES, RESERVAS)."},
                "detalle": {"type": ["string", "null"], "description": "Descripción breve de lo que pidió el usuario."},
            },
            "required": ["accion_faltante"],
        },
    },
}

# -----------------------------------------------------------------------------
# META-TOOL DEL ÁRBOL: Expansión dinámica bajo demanda
# -----------------------------------------------------------------------------
TOOL_SOLICITAR_MAS_TOOLS = {
    "type": "function",
    "function": {
        "name": "solicitar_mas_tools",
        "description": (
            "Expande dinámicamente el Árbol de Tools del Harness cuando necesites herramientas adicionales "
            "de otro tipo (READ_ONLY, HITL, EXPORTACION, IMPORTACION) o categoría (ALOJAMIENTOS, RESERVAS, RESENAS, FINANZAS, USUARIOS)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "tipoTool": {
                    "type": "string",
                    "enum": ["READ_ONLY", "HITL", "EXPORTACION", "IMPORTACION", "TODAS"],
                    "description": "Tipo de herramientas a desbloquear del árbol.",
                },
                "categoria": {
                    "type": ["string", "null"],
                    "description": "Categoría opcional: ALOJAMIENTOS, RESERVAS, RESENAS, FINANZAS, USUARIOS.",
                },
            },
            "required": ["tipoTool"],
        },
    },
}

# =============================================================================
# 2. ÁRBOL EXPLÍCITO DE TOOLS POR TIPO Y POR ROL (para explicación y RBAC)
# =============================================================================
TODAS_LAS_TOOLS: dict[str, dict[str, Any]] = {
    t["function"]["name"]: t
    for t in [
        # READ_ONLY
        TOOL_BUSCAR_ALOJAMIENTOS,
        TOOL_CONSULTAR_ALOJAMIENTOS,
        TOOL_OBTENER_DETALLE_ALOJAMIENTO,
        TOOL_CLASIFICAR_RESENA,
        TOOL_ANALIZAR_RESENAS_ALOJAMIENTO,
        TOOL_ANALIZAR_RESENAS_MIS_PROPIEDADES,
        TOOL_CONSULTAR_RESERVAS,
        TOOL_VERIFICAR_DISPONIBILIDAD,
        TOOL_CONSULTAR_FINANZAS_ANFITRION,
        TOOL_CONSULTAR_METRICAS_PLATAFORMA,
        TOOL_CONSULTAR_USUARIOS,
        TOOL_LISTAR_ATENCION_ADMIN,
        TOOL_RECOMENDAR_ALOJAMIENTOS_CLIENTE,
        TOOL_COMPARAR_ALOJAMIENTOS,
        TOOL_CONSULTAR_ESTADISTICAS_ANFITRION,
        TOOL_CONSULTAR_CALENDARIO_OCUPACION,
        TOOL_BUSCAR_HABITACIONES_PROPIEDADES,
        TOOL_CONSULTAR_FINANZAS_COMISIONES_ADMIN,
        TOOL_AUDITAR_TRAZAS_AGENTE,
        # HITL
        TOOL_PROPONER_ALOJAMIENTO_HITL,
        TOOL_DUPLICAR_ALOJAMIENTO_HITL,
        TOOL_CAMBIAR_ESTADO_LOTE_HITL,
        TOOL_PROPONER_AJUSTE_PRECIO_LOTE_HITL,
        TOOL_AJUSTAR_PRECIO_HABITACIONES_HITL,
        TOOL_ACTUALIZAR_PROPIEDADES_LOTE_HITL,
        TOOL_EDITAR_PERFIL_HITL,
        TOOL_GESTIONAR_UNIDAD_HITL,
        TOOL_SUSPENDER_BAJA_ALOJAMIENTO_HITL,
        TOOL_ACTUALIZAR_FOTO_HITL,
        TOOL_GESTIONAR_FOTOS_EXISTENTES_HITL,
        TOOL_GESTIONAR_RESERVA_HITL,
        TOOL_PROPONER_CREAR_RESERVA_HITL,
        TOOL_PREPARAR_MODERACION_HITL,
        TOOL_GESTIONAR_USUARIO_HITL,
        TOOL_MODERAR_ALOJAMIENTO_ADMIN_HITL,
        TOOL_MODERAR_ALOJAMIENTOS_LOTE_ADMIN_HITL,
        TOOL_GESTIONAR_LIQUIDACION_ADMIN_HITL,
        # EXPORTACION
        TOOL_GENERAR_REPORTE_PDF,
        TOOL_EXPORTAR_DATOS_CSV,
        # IMPORTACION
        TOOL_IMPORTAR_ALOJAMIENTOS_LOTE_HITL,
        TOOL_IMPORTAR_TARIFAS_CSV_HITL,
        TOOL_CLASIFICAR_RESENAS_LOTE_IMPORTADAS,
    ]
}

# Clasificación por los 4 tipos del Árbol
ARBOL_TOOLS_POR_TIPO: dict[str, list[str]] = {
    "READ_ONLY": [
        "buscar_alojamientos",
        "consultar_alojamientos",
        "obtener_detalle_alojamiento",
        "clasificar_resena",
        "analizar_resenas_alojamiento",
        "analizar_resenas_mis_propiedades",
        "consultar_reservas",
        "verificar_disponibilidad",
        "consultar_finanzas_anfitrion",
        "consultar_metricas_plataforma",
        "consultar_usuarios",
        "listar_alojamientos_atencion_admin",
        "recomendar_alojamientos_cliente",
        "comparar_alojamientos",
        "consultar_estadisticas_anfitrion",
        "consultar_calendario_ocupacion",
        "buscar_habitaciones_propiedades",
        "consultar_finanzas_comisiones_admin",
        "auditar_trazas_agente",
    ],
    "HITL": [
        "proponer_crear_editar_alojamiento_hitl",
        "duplicar_alojamiento_hitl",
        "cambiar_estado_alojamientos_lote_hitl",
        "proponer_ajuste_precio_lote_hitl",
        "ajustar_precio_habitaciones_hitl",
        "actualizar_propiedades_lote_hitl",
        "editar_perfil_hitl",
        "gestionar_unidad_habitacion_hitl",
        "suspender_o_baja_alojamiento_hitl",
        "actualizar_foto_alojamiento_hitl",
        "gestionar_fotos_existentes_hitl",
        "gestionar_reserva_hitl",
        "proponer_crear_reserva_hitl",
        "preparar_moderacion_resena_hitl",
        "gestionar_usuario_hitl",
        "moderar_alojamiento_admin_hitl",
        "moderar_alojamientos_lote_admin_hitl",
        "gestionar_liquidacion_admin_hitl",
    ],
    "EXPORTACION": [
        "generar_reporte_pdf",
        "exportar_datos_csv",
    ],
    "IMPORTACION": [
        "importar_alojamientos_lote_hitl",
        "importar_tarifas_csv_hitl",
        "clasificar_resenas_lote_importadas",
    ],
}

# Distinción explícita por Rol (RBAC)
TOOLS_CLIENTE: set[str] = {
    "buscar_alojamientos",
    "recomendar_alojamientos_cliente",
    "comparar_alojamientos",
    "consultar_alojamientos",
    "obtener_detalle_alojamiento",
    "clasificar_resena",
    "analizar_resenas_alojamiento",
    "consultar_reservas",
    "verificar_disponibilidad",
    "gestionar_reserva_hitl",
    "proponer_crear_reserva_hitl",
    "editar_perfil_hitl",
    "actualizar_foto_alojamiento_hitl",
        "gestionar_fotos_existentes_hitl",
    "generar_reporte_pdf",
    "clasificar_resenas_lote_importadas",
}

TOOLS_ANFITRION: set[str] = TOOLS_CLIENTE | {
    "analizar_resenas_mis_propiedades",
    "consultar_finanzas_anfitrion",
    "consultar_estadisticas_anfitrion",
    "consultar_calendario_ocupacion",
    "buscar_habitaciones_propiedades",
    "proponer_crear_editar_alojamiento_hitl",
    "duplicar_alojamiento_hitl",
    "cambiar_estado_alojamientos_lote_hitl",
    "proponer_ajuste_precio_lote_hitl",
    "ajustar_precio_habitaciones_hitl",
    "actualizar_propiedades_lote_hitl",
    "gestionar_unidad_habitacion_hitl",
    "suspender_o_baja_alojamiento_hitl",
    "actualizar_foto_alojamiento_hitl",
        "gestionar_fotos_existentes_hitl",
    "preparar_moderacion_resena_hitl",
    "exportar_datos_csv",
    "importar_alojamientos_lote_hitl",
    "importar_tarifas_csv_hitl",
}

TOOLS_ADMIN: set[str] = TOOLS_ANFITRION | {
    "consultar_usuarios",
    "consultar_metricas_plataforma",
    "gestionar_usuario_hitl",
    "listar_alojamientos_atencion_admin",
    "moderar_alojamiento_admin_hitl",
    "moderar_alojamientos_lote_admin_hitl",
    "consultar_finanzas_comisiones_admin",
    "gestionar_liquidacion_admin_hitl",
    "auditar_trazas_agente",
}

TOOLS_POR_ROL: dict[str, set[str]] = {
    "CLIENTE": TOOLS_CLIENTE,
    "ANFITRION": TOOLS_ANFITRION,
    "ADMINISTRADOR": TOOLS_ADMIN,
}

# Ramas iniciales del Router (subconjunto acotado para no saturar al LLM)
TOOLS_POR_RAMA: dict[RamaIntencion, list[dict[str, Any]]] = {
    "ANALISIS_RESENAS": [
        TOOL_CLASIFICAR_RESENA,
        TOOL_ANALIZAR_RESENAS_ALOJAMIENTO,
        TOOL_ANALIZAR_RESENAS_MIS_PROPIEDADES,
        TOOL_CLASIFICAR_RESENAS_LOTE_IMPORTADAS,
    ],
    "GESTION_ALOJAMIENTOS": [
        TOOL_BUSCAR_ALOJAMIENTOS,
        TOOL_BUSCAR_HABITACIONES_PROPIEDADES,
        TOOL_PROPONER_ALOJAMIENTO_HITL,
        TOOL_CAMBIAR_ESTADO_LOTE_HITL,
        TOOL_PROPONER_AJUSTE_PRECIO_LOTE_HITL,
        TOOL_AJUSTAR_PRECIO_HABITACIONES_HITL,
        TOOL_ACTUALIZAR_PROPIEDADES_LOTE_HITL,
        TOOL_ACTUALIZAR_FOTO_HITL,
        TOOL_GESTIONAR_FOTOS_EXISTENTES_HITL,
        TOOL_LISTAR_ATENCION_ADMIN,
        TOOL_MODERAR_ALOJAMIENTO_ADMIN_HITL,
    ],
    "GESTION_USUARIOS": [
        TOOL_CONSULTAR_USUARIOS,
        TOOL_GESTIONAR_USUARIO_HITL,
        TOOL_EDITAR_PERFIL_HITL,
        TOOL_CONSULTAR_METRICAS_PLATAFORMA,
    ],
    "RESERVAS_OPERACION": [
        TOOL_BUSCAR_ALOJAMIENTOS,
        TOOL_RECOMENDAR_ALOJAMIENTOS_CLIENTE,
        TOOL_OBTENER_DETALLE_ALOJAMIENTO,
        TOOL_CONSULTAR_RESERVAS,
        TOOL_VERIFICAR_DISPONIBILIDAD,
        TOOL_GESTIONAR_RESERVA_HITL,
        TOOL_PROPONER_CREAR_RESERVA_HITL,
        TOOL_CONSULTAR_FINANZAS_ANFITRION,
    ],
    "MODERACION_RESENAS_HITL": [
        TOOL_PREPARAR_MODERACION_HITL,
        TOOL_CLASIFICAR_RESENA,
    ],
    "REPORTES_PDF": [
        TOOL_BUSCAR_ALOJAMIENTOS,
        TOOL_CONSULTAR_FINANZAS_ANFITRION,
        TOOL_CONSULTAR_METRICAS_PLATAFORMA,
        TOOL_GENERAR_REPORTE_PDF,
        TOOL_EXPORTAR_DATOS_CSV,
    ],
    "FUERA_DE_ALCANCE": [],
}


def obtener_tools_por_rama(rama: RamaIntencion, rol: str = "CLIENTE") -> list[dict[str, Any]]:
    """Devuelve únicamente las tools de la rama permitidas para el rol + meta-tool del árbol."""
    if rama == "FUERA_DE_ALCANCE":
        return []
    tools = TOOLS_POR_RAMA.get(rama, [])
    rol_u = (rol or "CLIENTE").upper()
    permitidas = TOOLS_POR_ROL.get(rol_u, TOOLS_CLIENTE)
    filtradas = [t for t in tools if t["function"]["name"] in permitidas]
    if filtradas:
        filtradas.append(TOOL_SOLICITAR_MAS_TOOLS)
        filtradas.append(TOOL_REPORTAR_CAPACIDAD_FALTANTE)
    return filtradas


def expandir_tools_desde_arbol(
    tipo_tool: str,
    categoria: str | None,
    rol: str,
    tools_actuales: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Expande dinámicamente el set de tools desde ARBOL_TOOLS_POR_TIPO respetando RBAC."""
    rol_u = (rol or "CLIENTE").upper()
    permitidas = TOOLS_POR_ROL.get(rol_u, TOOLS_CLIENTE)
    tipo_u = (tipo_tool or "TODAS").upper().strip()
    cat_u = (categoria or "").upper().strip()

    if tipo_u == "TODAS":
        candidatas = list(TODAS_LAS_TOOLS.keys())
    else:
        candidatas = ARBOL_TOOLS_POR_TIPO.get(tipo_u, [])

    if cat_u:
        keywords_cat = {
            "ALOJAMIENTOS": ("alojamiento", "unidad", "foto", "precio", "tarifa"),
            "RESERVAS": ("reserva", "disponibilidad"),
            "RESENAS": ("resena", "moderacion"),
            "FINANZAS": ("finanza", "reporte", "csv"),
            "USUARIOS": ("usuario", "metricas"),
        }.get(cat_u, ())
        if keywords_cat:
            filtradas_cat = [n for n in candidatas if any(k in n for k in keywords_cat)]
            if filtradas_cat:
                candidatas = filtradas_cat

    existentes = {t["function"]["name"] for t in tools_actuales}
    nuevas_tools = list(tools_actuales)
    agregadas: list[str] = []
    for nombre in candidatas:
        if nombre in permitidas and nombre not in existentes and nombre in TODAS_LAS_TOOLS:
            nuevas_tools.append(TODAS_LAS_TOOLS[nombre])
            existentes.add(nombre)
            agregadas.append(nombre)

    return nuevas_tools, agregadas


def construir_system_prompt(
    rama: RamaIntencion,
    rol: str,
    user_id: str | None,
    ruta_actual: str,
    draft_state: dict[str, Any] | None = None,
    tiene_foto: bool = False,
    nombre_foto: str | None = None,
) -> str:
    """Construye un System Prompt corto y focalizado con RBAC y ESTADO_ACTIVO."""
    estado_json = json.dumps(draft_state or {}, ensure_ascii=False)

    reglas_rama = {
        "ANALISIS_RESENAS": (
            "Analiza o clasifica reseñas usando `clasificar_resena`, `analizar_resenas_alojamiento`, "
            "`analizar_resenas_mis_propiedades` o `clasificar_resenas_lote_importadas`. PROHIBIDO inventar sentimientos."
        ),
        "GESTION_ALOJAMIENTOS": (
            "Usa `buscar_alojamientos` para consultar por departamento/tipo. "
            "Para crear/editar UN solo alojamiento usa `proponer_crear_editar_alojamiento_hitl`. "
            "Si el usuario envía múltiples alojamientos en CSV/texto o pide importar en lote o tarifas CSV, "
            "llama a `solicitar_mas_tools(categoria='ALOJAMIENTOS', tipoTool='IMPORTACION')` y usa "
            "`importar_alojamientos_lote_hitl` o `importar_tarifas_csv_hitl` (NUNCA `proponer_crear_editar_alojamiento_hitl`). "
            "Para estados en lote usa `cambiar_estado_alojamientos_lote_hitl`; "
            "para precios `proponer_ajuste_precio_lote_hitl`; para horarios de check-in/check-out o políticas en lote usa `actualizar_propiedades_lote_hitl`; "
            "para fotos precargadas o URLs usa `actualizar_foto_alojamiento_hitl` DIRECTAMENTE sin pedir el nombre exacto (la tool lista hoteles y habitaciones en checklist)."
        ),
        "GESTION_USUARIOS": (
            "Para editar el perfil propio (nombre, teléfono, banco o foto de perfil) usa `editar_perfil_hitl`. "
            "Si es ADMIN, consulta usuarios con `consultar_usuarios` o métricas con `consultar_metricas_plataforma`."
        ),
        "RESERVAS_OPERACION": (
            "Usa `buscar_alojamientos` (parametrizado por `tipoPropiedad` CASA/HOTEL, `departamento`, precios), "
            "`obtener_detalle_alojamiento`, `consultar_reservas`, `verificar_disponibilidad` o `consultar_finanzas_anfitrion`. "
            "Para cancelar o hacer check-in/check-out usa `gestionar_reserva_hitl`."
        ),
        "MODERACION_RESENAS_HITL": (
            "Prepara moderación o respuesta oficial usando `preparar_moderacion_resena_hitl`. "
            "Pasa SOLO campos nuevos; no repitas preguntas ya respondidas en ESTADO_ACTIVO."
        ),
        "REPORTES_PDF": (
            "Si piden un conteo/resumen breve en texto, consulta primero `buscar_alojamientos` (con `soloMios=true` si es ANFITRION y `agruparPorDepartamento=true`). "
            "Si piden PDF o exportar archivo, llama `generar_reporte_pdf` o `exportar_datos_csv`. "
            "Si el usuario pide columnas específicas (ej. 'solo nombre, departamento, precio'), DEBES pasarlas exactamente en el parámetro `columnas`."
        ),
        "FUERA_DE_ALCANCE": (
            "La solicitud está fuera de tu alcance. Explica brevemente qué sí puedes hacer en Aloja-Te."
        ),
    }[rama]

    regla_foto = (
        f"\nATENCIÓN PORTADA_ADJUNTA=SI (archivo='{nombre_foto or 'imagen_adjunta'}'): "
        "El usuario ya adjuntó una foto en caché local. PROHIBIDO pedirle la URL o que vuelva a subirla; "
        "llama inmediatamente a `actualizar_foto_alojamiento_hitl`, `proponer_crear_editar_alojamiento_hitl` o `editar_perfil_hitl` "
        "para devolver la tarjeta HITL sin guardar todavía en BD."
        if tiene_foto
        else ""
    )

    return (
        f"Eres el Copiloto IA oficial de Aloja-Te Bolivia.\n"
        f"ROL_USUARIO={rol} | USER_ID={user_id or 'ANONIMO'} | RUTA_ACTUAL={ruta_actual} | RAMA={rama} | FOTO_PRECARGADA={'SI' if tiene_foto else 'NO'}\n"
        f"ESTADO_ACTIVO={estado_json}{regla_foto}\n\n"
        f"REGLAS ESTRICTAS:\n"
        f"1. {reglas_rama}\n"
        f"2. Si te falta una herramienta de otro tipo (READ_ONLY, HITL, EXPORTACION, IMPORTACION), llama primero a `solicitar_mas_tools`.\n"
        f"3. Nunca inventes UUIDs ni respondas pasos manuales; usa las herramientas disponibles.\n"
        f"4. PROHIBIDO mostrar UUIDs, IDs técnicos internos o hashes al usuario.\n"
        f"5. PROHIBIDO usar tablas Markdown ('| col |') que se cortan en la burbuja; usa listas breves con viñetas ('• ...') y precios en BOB.\n"
        f"6. En Bolivia distingue siempre Departamento (Santa Cruz, La Paz, Cochabamba, etc.) de Ciudad/Provincia (ej. Cotoca pertenece a Santa Cruz).\n"
        f"7. Responde siempre en español claro, amable y conciso."
    )
