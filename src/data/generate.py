"""Generador de Dataset de Reseñas de Alojamientos Turísticos en Bolivia.

Genera más de 3.000 reseñas únicas en español con diversidad léxica,
incorporando fenómenos del mundo real:
- Negaciones complejas ('la ducha no tenía agua caliente', 'nunca nos decepciona')
- Opiniones mixtas ('cama cómoda pero wifi lento')
- Ironía y sarcasmo ('la mejor calefacción: dormir con tres chompas')
- Etiquetas ruidosas y desbalance realista
- Emojis, jerga de chat y URLs
"""

import argparse
import random
from datetime import date, timedelta
import pandas as pd

from src.config import ROOT, load_params

ALOJAMIENTOS = [
    "Hotel Sagárnaga", "Cabañas del Urubó", "Ecolodge Copacabana", "Suites del Sol Cochabamba",
    "Hostal Colonial Sucre", "Hotel Palacio de Sal Uyuni", "Residencial Chapaca Tarija",
    "Cabaña Los Helechos Coroico", "Gran Hotel Santa Cruz", "Apart Hotel Illimani La Paz",
    "Villa Tunari Eco Resort", "Hospedaje Rurrenabaque Verde", "Boutique Hotel Samaipata",
    "Hotel Camino Real", "Posada del Sol Sucre", "Cabañas del Lago Titicaca"
]

CIUDADES = [
    "La Paz", "Santa Cruz", "Cochabamba", "Copacabana", "Uyuni",
    "Sucre", "Tarija", "Coroico", "Samaipata", "Rurrenabaque"
]

ASPECTOS_POS = [
    ("la atención del anfitrión", "fue sumamente cordial y amable"),
    ("la habitación", "estaba completamente limpia e impecable"),
    ("la cama", "era súper cómoda y con sábanas suaves"),
    ("el desayuno buffet", "estaba delicioso y muy variado"),
    ("la vista desde el balcón", "fue espectacular e inspiradora"),
    ("el agua caliente", "salió con excelente presión todo el tiempo"),
    ("el wifi", "funcionó de diez para trabajar y ver series"),
    ("la ubicación", "es inmejorable, a pasos de la plaza principal"),
    ("el ambiente", "es tranquilo, seguro y muy acogedor"),
    ("el check-in", "fue rápido, sin demoras ni trámites molestos"),
]

ASPECTOS_NEG = [
    ("la ducha", "no tenía agua caliente y salía congelada"),
    ("el ruido de la calle", "no nos dejó dormir en toda la noche"),
    ("las sábanas", "tenían manchas sospechosas y olor a humedad"),
    ("el internet wifi", "se cortaba a cada rato y era lentísimo"),
    ("el aire acondicionado", "hacía un ruido insoportable y no enfriaba"),
    ("la limpieza del baño", "dejaba muchísimo que desear"),
    ("el anfitrión", "nunca contestó las llamadas ni los mensajes"),
    ("el desayuno", "era escaso, pan duro y café frío"),
    ("el estacionamiento", "nos cobraron adicional sin previo aviso"),
    ("la calefacción", "no funcionaba a pesar del frío intenso"),
]

ASPECTOS_NEUTROS = [
    ("las instalaciones", "son básicas pero aceptables para pasar una noche"),
    ("el precio", "es acorde al servicio recibido, sin lujos"),
    ("la habitación", "es pequeña pero suficiente para descansar"),
    ("el mobiliario", "es antiguo aunque todo se encuentra funcional"),
    ("el desayuno", "es simple: café y tostadas, nada del otro mundo"),
    ("la ubicación", "está algo alejada del centro pero con transporte cercano"),
]

CONECTORES_MIXTOS = [
    "sin embargo", "aunque", "pero", "a pesar de que", "por otra parte", "no obstante"
]

REMATES_POS = [
    "Volveríamos sin pensarlo dos veces.", "Totalmente recomendable.",
    "Una grata sorpresa en este viaje.", "Excelente relación calidad-precio.",
    "Un 10 sobre 10 sin duda. 😍", "Superó nuestras expectativas. 👍✨",
    "Nos sentimos como en casa.", "Felicitaciones al personal por el esmero."
]

REMATES_NEG = [
    "Una decepción total, no volvería.", "Pésima experiencia para el precio pagado.",
    "No lo recomiendo para nada. 😡", "Una pena haber elegido este lugar.",
    "Terminamos yéndonos a otro hotel al día siguiente.", "Exigimos devolución y no hubo respuesta. 👎",
]

REMATES_NEUTROS = [
    "Cumple con lo justo para una estadía corta.", "Ni muy bueno ni muy malo, estándar.",
    "Sirve para salir del paso si no encuentras otro hospedaje.",
    "Está bien si buscas economizar sin esperar comodidades.",
]


def generar_resena_simple(sentimiento: str) -> tuple[str, int]:
    """Genera reseñas con expresiones claras y directas."""
    if sentimiento == "positivo":
        aspecto, detalle = random.choice(ASPECTOS_POS)
        remate = random.choice(REMATES_POS)
        intro = random.choice(["Nuestra estadía fue maravillosa,", "Todo de primera,", "Excelente experiencia,", "Nos encantó el lugar,"])
        texto = f"{intro} {aspecto} {detalle}. {remate}"
        return texto, random.choice([4, 5])
    elif sentimiento == "negativo":
        aspecto, detalle = random.choice(ASPECTOS_NEG)
        remate = random.choice(REMATES_NEG)
        intro = random.choice(["Muy mala experiencia,", "Totalmente inconforme,", "Una pesadilla de estadía,", "Pésimo servicio,"])
        texto = f"{intro} {aspecto} {detalle}. {remate}"
        return texto, random.choice([1, 2])
    else:
        aspecto, detalle = random.choice(ASPECTOS_NEUTROS)
        remate = random.choice(REMATES_NEUTROS)
        texto = f"El hospedaje es regular, {aspecto} {detalle}. {remate}"
        return texto, 3


def generar_resena_negacion(sentimiento: str) -> tuple[str, int]:
    """Genera reseñas que contienen negaciones esenciales."""
    if sentimiento == "positivo":
        plantillas = [
            ("No tuvimos ningún problema con el check-in y la habitación no estaba nada descuidada.", 5),
            ("No es un alojamiento ruidoso en lo absoluto, nunca nos molestó ningún sonido.", 5),
            ("No hay nada que reclamar sobre la limpieza ni el aseo diario, impecable.", 4),
            ("El clima estaba frío afuera pero adentro la habitación nunca se enfrió.", 5),
            ("No imaginábamos que por este precio tendríamos tan excelente atención del anfitrión.", 5),
            ("No dudaremos en regresar a este hotel la próxima vez que visitemos la ciudad.", 5),
            ("El desayuno no decepcionó para nada, todo muy fresco y bien servido.", 4),
        ]
        texto, est = random.choice(plantillas)
        if random.random() < 0.4:
            texto += " " + random.choice(REMATES_POS)
        return texto, est
    elif sentimiento == "negativo":
        plantillas = [
            ("No había agua caliente en la ducha y nunca solucionaron el reclamo.", 1),
            ("El anfitrión no respondió a los mensajes y no pudimos ingresar a la hora pactada.", 1),
            ("No limpian las habitaciones ni cambian las sábanas sucias entre noches.", 1),
            ("No recomiendo para nada hospedarse aquí, no se puede descansar con semejante ruido.", 1),
            ("La habitación no tenía las comodidades que prometieron en las fotos.", 2),
            ("No nos devolvieron el depósito y nunca nos dieron una explicación válida.", 1),
            ("El wifi no llegaba al segundo piso y el televisor no sintonizaba nada.", 2),
        ]
        texto, est = random.choice(plantillas)
        if random.random() < 0.4:
            texto += " " + random.choice(REMATES_NEG)
        return texto, est
    else:
        plantillas = [
            ("El lugar no es lujoso pero tampoco es incómodo, sirve para dormir una noche.", 3),
            ("No está mal ubicado pero tampoco es céntrico, relación regular.", 3),
            ("El desayuno no es variado pero tampoco te quedas con hambre.", 3),
            ("No es una experiencia sobresaliente pero cumple con no tener problemas graves.", 3),
        ]
        texto, est = random.choice(plantillas)
        return texto, est


def generar_resena_mixta() -> tuple[str, str, int]:
    """Genera opiniones mixtas con conectores adversativos."""
    pos_asp, pos_det = random.choice(ASPECTOS_POS)
    neg_asp, neg_det = random.choice(ASPECTOS_NEG)
    conector = random.choice(CONECTORES_MIXTOS)

    if random.random() < 0.5:
        texto = f"{pos_asp.capitalize()} {pos_det}, {conector} {neg_asp} {neg_det}."
        sent = "neutro" if random.random() < 0.65 else "positivo"
        estrellas = 3 if sent == "neutro" else 4
    else:
        texto = f"{neg_asp.capitalize()} {neg_det}, {conector} {pos_asp} {pos_det}."
        sent = "neutro" if random.random() < 0.65 else "negativo"
        estrellas = 3 if sent == "neutro" else 2

    return texto, sent, estrellas


def generar_resena_ironica() -> tuple[str, str, int]:
    """Genera opiniones sarcásticas / irónicas."""
    casos = [
        ("Hermoso detalle despertarse a las 5 am con taladros al lado de la cama. 🙃", "negativo", 1),
        ("La mejor vista de Bolivia: una hermosa pared de ladrillo a 5 centímetros de mi ventana.", "negativo", 1),
        ("Excelente 'piscina climatizada', el agua estaba a temperatura polar ideal para pingüinos.", "negativo", 1),
        ("Una joya el aire acondicionado, calentaba más que un horno en pleno calor de Santa Cruz.", "negativo", 1),
        ("Dormir vestido con tres camperas y medias de lana fue toda una experiencia inolvidable. 🙄", "negativo", 2),
        ("Gran velocidad de internet: logré cargar una página web en apenas media hora. 😂", "negativo", 1),
    ]
    return random.choice(casos)


def generar_resena_ruidosa() -> tuple[str, str, int]:
    """Genera discrepancias intencionadas entre texto y estrellas."""
    if random.random() < 0.5:
        return "El departamento fue maravilloso, vista al lago y anfitrión insuperable.", "positivo", 1
    else:
        return "Baño mugriento, camas duras y anfitrión grosero, una total estafa.", "negativo", 5


def generar_dataset(n_filas: int = 3200, semilla: int = 42) -> pd.DataFrame:
    """Genera el dataset con diversidad suficiente para mantener miles de filas únicas."""
    random.seed(semilla)
    fecha_base = date(2025, 1, 1)

    textos_vistos = set()
    registros = []
    id_actual = 1

    while len(registros) < n_filas:
        alojamiento = random.choice(ALOJAMIENTOS)
        ciudad = random.choice(CIUDADES)
        dias_offset = random.randint(0, 550)
        fecha = (fecha_base + timedelta(days=dias_offset)).isoformat()

        # Selección de fenómeno
        p = random.random()
        if p < 0.50:
            fenomeno = "simple"
            sent = random.choices(["positivo", "negativo", "neutro"], weights=[0.55, 0.28, 0.17])[0]
            texto, estrellas = generar_resena_simple(sent)
        elif p < 0.72:
            fenomeno = "negacion"
            sent = random.choices(["positivo", "negativo", "neutro"], weights=[0.45, 0.40, 0.15])[0]
            texto, estrellas = generar_resena_negacion(sent)
        elif p < 0.90:
            fenomeno = "mixta"
            texto, sent, estrellas = generar_resena_mixta()
        elif p < 0.96:
            fenomeno = "ironia"
            texto, sent, estrellas = generar_resena_ironica()
        else:
            fenomeno = "etiqueta_ruidosa"
            texto, sent, estrellas = generar_resena_ruidosa()

        # Pequeña variación para enriquecer vocabulario
        if random.random() < 0.08:
            texto += f" [Enlace con fotos de la reserva: https://alojate.bo/fotos/{random.randint(100, 999)}]"
        if random.random() < 0.07:
            texto = texto.replace("que ", "q ").replace("también", "tb")

        if texto in textos_vistos and len(registros) < (n_filas - 40):
            # Agregar variación para garantizar unicidad
            texto = f"Estadía en {alojamiento} ({ciudad}): {texto}"

        textos_vistos.add(texto)
        registros.append({
            "id": id_actual,
            "alojamiento": alojamiento,
            "ciudad": ciudad,
            "fecha": fecha,
            "texto": texto,
            "estrellas": estrellas,
            "sentimiento": sent,
            "fenomeno": fenomeno,
        })
        id_actual += 1

    df = pd.DataFrame(registros)

    # Introducir nulos deliberados para el análisis exploratorio
    nulos_idx = random.sample(range(len(df)), 12)
    df.loc[nulos_idx, "texto"] = None

    sin_ciudad_idx = random.sample(range(len(df)), 35)
    df.loc[sin_ciudad_idx, "ciudad"] = None

    # Duplicados deliberados (30 duplicados)
    dup_idx = random.sample(range(len(df)), 30)
    duplicados = df.iloc[dup_idx].copy()
    df = pd.concat([df, duplicados], ignore_index=True)
    df["id"] = range(1, len(df) + 1)

    return df


def main():
    params = load_params()
    ruta_salida = ROOT / params["data"]["raw_path"]
    ruta_salida.parent.mkdir(parents=True, exist_ok=True)

    print(f"Generando {params['data']['n_reviews']} reseñas con diversidad léxica en {ruta_salida}...")
    df = generar_dataset(params["data"]["n_reviews"], params["seed"])
    df.to_csv(ruta_salida, index=False, encoding="utf-8")
    print(f"Dataset generado exitosamente con {len(df)} registros totales.")


if __name__ == "__main__":
    main()
