"""Router por 6 ramas (Patrón 7) y detector de intención operativa."""

from typing import Literal

RamaIntencion = Literal[
    "ANALISIS_RESENAS",
    "GESTION_ALOJAMIENTOS",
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
    "reporte",
    "reportes",
    "pdf",
    "informe",
    "exporta",
    "exportar",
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
    "negativo",
    "neutro",
    "estrellas",
    "calificación",
    "calificacion",
    "tópico",
    "topico",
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
    "aprueba",
    "aprobar",
    "observa",
    "observar",
    "rechaza",
    "rechazar",
    "pendientes",
    "mis propiedades",
    "mis alojamientos",
    "cambia mis",
    "cambiar estado",
    "lote",
    "portada",
    "actualiza foto",
    "actualizar foto",
    "sube foto",
    "subir foto",
    "pausar",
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

    if any(k in texto for k in KEYWORDS_GESTION_ALOJAMIENTOS):
        return "GESTION_ALOJAMIENTOS"

    if any(k in texto for k in KEYWORDS_RESERVAS_OPERACION):
        return "RESERVAS_OPERACION"

    if any(c in texto for c in KEYWORDS_CIUDADES_CONTEXTO) and any(
        w in texto for w in ("donde", "dónde", "hospedar", "dormir", "quedar", "buscar", "disponible")
    ):
        return "RESERVAS_OPERACION"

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
