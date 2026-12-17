"""Router por 6 ramas (Patrón 7) y detector de intención operativa."""

from typing import Literal

RamaIntencion = Literal[
    "ANALISIS_RESENAS",
    "GESTION_ALOJAMIENTOS",
    "GESTION_USUARIOS",
    "RESERVAS_OPERACION",
    "MODERACION_RESENAS_HITL",
    "REPORTES_PDF",
    "FUERA_DE_ALCANCE",
]

KEYWORDS_FUERA_ALCANCE = (
    "receta",
    "cocina",
    "pizza",
    "clima",
    "temperatura",
    "lluvia",
    "fútbol",
    "futbol",
    "partido",
    "chiste",
    "poema",
    "matemática",
    "matematica",
    "ecuación",
    "ecuacion",
    "bitcoin",
    "cripto",
    "horóscopo",
    "horoscopo",
    "traduce",
    "traducir",
    "programar",
    "código python",
    "c++",
    "quién ganó",
    "quien gano",
    "capital de",
    "presidente",
    "alcalde",
    "película",
    "pelicula",
    "música",
    "musica",
    "historia universal",
    "biología",
    "química",
)

KEYWORDS_REPORTES_PDF = (
    "pdf",
    "exporta",
    "exportar",
    "descargar csv",
    "exportar csv",
    "reporte oficial",
    "genera un reporte",
    "generar reporte",
    "informe pdf",
    "liquidaciones",
    "finanzas",
)

KEYWORDS_MODERACION_HITL = (
    "oculta la reseña",
    "ocultar reseña",
    "oculta reseña",
    "moderar",
    "modera",
    "elimina reseña",
    "eliminar reseña",
    "responder reseña",
    "responde la reseña",
    "publicar respuesta",
    "publica respuesta",
    "aprobar reseña",
    "reportar reseña",
    "borrar comentario",
)

KEYWORDS_ANALISIS_RESENAS = (
    "reseña",
    "resena",
    "reseñas",
    "resenas",
    "comentario",
    "comentarios",
    "opinión",
    "opinion",
    "opiniones",
    "sentimiento",
    "clasifica",
    "clasificar",
    "positivo",
    "positivos",
    "negativo",
    "negativos",
    "neutro",
    "neutros",
    "estrellas",
    "calificación",
    "calificacion",
    "tópico",
    "topico",
)

KEYWORDS_GESTION_USUARIOS = (
    "usuario",
    "usuarios",
    "cuantos usuarios",
    "cuántos usuarios",
    "roles de usuario",
    "que rol tiene",
    "qué rol tiene",
    "métricas",
    "metricas",
    "bloquear usuario",
    "suspender usuario",
    "activar usuario",
    "mi perfil",
    "perfil",
    "mi teléfono",
    "mi telefono",
    "cuenta bancaria",
    "foto de perfil",
)

KEYWORDS_GESTION_ALOJAMIENTOS = (
    "crea alojamiento",
    "crear alojamiento",
    "nuevo alojamiento",
    "crear hotel",
    "nuevo hotel",
    "crear casa",
    "nueva casa",
    "edita",
    "editar",
    "mantenimiento",
    "suspende",
    "suspender",
    "suspendido",
    "dar de baja",
    "aprueba",
    "aprobar",
    "observa",
    "observar",
    "rechaza",
    "rechazar",
    "pendientes",
    "mis propiedades",
    "mis alojamientos",
    "propiedad",
    "propiedades",
    "publicada",
    "publicadas",
    "publicado",
    "publicados",
    "en revision",
    "en revisión",
    "pendiente",
    "observada",
    "observadas",
    "observado",
    "observados",
    "rechazada",
    "rechazadas",
    "cuantas casas",
    "cuántas casas",
    "cuantos hoteles",
    "cuántos hoteles",
    "cada departamento",
    "por departamento",
    "cambia mis",
    "cambiar estado",
    "lote",
    "portada",
    "actualiza foto",
    "actualizar foto",
    "sube foto",
    "subir foto",
    "pausar",
    "aumenta",
    "aumentale",
    "auméntale",
    "sube el precio",
    "sube su precio",
    "baja el precio",
    "ajusta precio",
    "porcentaje",
    "%",
    "importa",
    "importar",
    "tarifas csv",
    "habitacion",
    "habitación",
    "unidad",
    "duplicar",
    "clonar",
    "calendario",
    "ocupacion",
    "ocupación",
    "estadisticas",
    "estadísticas",
    "resumen de mis",
    "horario",
    "hora de check",
    "horas de registro",
    "hora de salida",
    "hora de entrada",
    "normas",
    "políticas",
    "politicas",
    "esta foto",
    "ponla en",
    "portada principal",
    "listame las fotos",
    "lístame las fotos",
    "fotos de",
    "foto",
)

KEYWORDS_RESERVAS_OPERACION = (
    "reserva",
    "reservas",
    "disponibilidad",
    "check-in",
    "checkin",
    "check-out",
    "checkout",
    "pin",
    "viaje",
    "viajes",
    "alojamiento",
    "alojamientos",
    "hotel",
    "hoteles",
    "casa",
    "cabaña",
    "departamento",
    "habitación",
    "habitacion",
    "precio",
    "hospedaje",
)

KEYWORDS_CIUDADES_CONTEXTO = (
    "santa cruz",
    "la paz",
    "cochabamba",
    "tarija",
    "sucre",
)

VERBOS_ACCION_CONSULTA = (
    "analiza",
    "analizar",
    "clasifica",
    "clasificar",
    "evalúa",
    "evalua",
    "busca",
    "buscar",
    "lista",
    "listar",
    "muestra",
    "mostrar",
    "consulta",
    "consultar",
    "revisa",
    "revisar",
    "oculta",
    "ocultar",
    "modera",
    "moderar",
    "responde",
    "responder",
    "publica",
    "publicar",
    "verifica",
    "verificar",
    "cambia",
    "cambiar",
    "crea",
    "crear",
    "edita",
    "editar",
    "sube",
    "subir",
    "actualiza",
    "actualizar",
    "genera",
    "generar",
    "reporte",
    "pdf",
    "suspende",
    "suspender",
    "aprueba",
    "aprobar",
    "cancela",
    "cancelar",
    "check-in",
    "check-out",
    "aumenta",
    "aumentale",
    "auméntale",
    "sube",
    "baja",
    "dime",
    "cual",
    "cuál",
    "cuantas",
    "cuántas",
    "cuantos",
    "cuántos",
    "exporta",
    "exportar",
    "importa",
    "importar",
)


def clasificar_rama(mensaje: str, draft_state: dict | None = None) -> RamaIntencion:
    """Clasifica determinísticamente en una de las 6 ramas para acotar tools del LLM."""
    texto = (mensaje or "").lower().strip()

    if any(k in texto for k in KEYWORDS_FUERA_ALCANCE):
        return "FUERA_DE_ALCANCE"

    # Continuación de flujo multi-turno activo
    if draft_state:
        flujo = draft_state.get("flujo")
        if flujo == "GESTION_ALOJAMIENTO_HITL":
            return "GESTION_ALOJAMIENTOS"
        if flujo == "MODERACION_RESENA_HITL":
            return "MODERACION_RESENAS_HITL"
        if flujo == "RESERVA_HITL":
            return "RESERVAS_OPERACION"

    if any(k in texto for k in KEYWORDS_REPORTES_PDF):
        return "REPORTES_PDF"

    if any(k in texto for k in KEYWORDS_MODERACION_HITL):
        return "MODERACION_RESENAS_HITL"

    if any(k in texto for k in KEYWORDS_ANALISIS_RESENAS):
        return "ANALISIS_RESENAS"

    if any(k in texto for k in KEYWORDS_GESTION_USUARIOS):
        return "GESTION_USUARIOS"

    if any(k in texto for k in KEYWORDS_GESTION_ALOJAMIENTOS):
        return "GESTION_ALOJAMIENTOS"

    if any(k in texto for k in KEYWORDS_RESERVAS_OPERACION):
        return "RESERVAS_OPERACION"

    if any(c in texto for c in KEYWORDS_CIUDADES_CONTEXTO) and any(
        w in texto for w in ("donde", "dónde", "hospedar", "dormir", "quedar", "buscar", "disponible", "comparar", "recomienda")
    ):
        return "RESERVAS_OPERACION"

    if any(w in texto for w in ("compara", "comparar", "recomienda", "recomendacion", "recomendación", "presupuesto", "barato", "económico", "economico")):
        return "RESERVAS_OPERACION"

    if any(w in texto for w in ("traza", "trazas", "auditoria", "auditoría", "cola de moderacion", "cola de moderación")):
        return "GESTION_USUARIOS"

    if len(texto.split()) <= 5 and any(
        w in texto for w in ("hola", "buenas", "ayuda", "qué haces", "que haces", "quién eres", "quien eres")
    ):
        return "ANALISIS_RESENAS"

    return "FUERA_DE_ALCANCE"


def requiere_tool_forzada(mensaje: str, rama: RamaIntencion) -> bool:
    """Indica si en iteración 0 debemos forzar tool_choice='required'."""
    if rama == "FUERA_DE_ALCANCE":
        return False
    texto = (mensaje or "").lower()
    return any(v in texto for v in VERBOS_ACCION_CONSULTA)
