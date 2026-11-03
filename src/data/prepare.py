"""Limpieza, análisis exploratorio (EDA) y partición estratificada del dataset."""

from collections import Counter
import pandas as pd
from sklearn.model_selection import train_test_split

from src.nlp.preprocessing import normalize, strip_accents, tokenize, obtener_stopwords


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Limpia el DataFrame eliminando registros vacíos y duplicados exactos."""
    total_inicial = len(df)

    # 1. Eliminar textos nulos o vacíos
    sin_nulos = df.dropna(subset=["texto"]).copy()
    sin_nulos["texto"] = sin_nulos["texto"].astype(str).str.strip()
    sin_vacios = sin_nulos[sin_nulos["texto"].str.len() > 0]
    nulos_eliminados = total_inicial - len(sin_vacios)

    # 2. Eliminar duplicados de texto para evitar fuga entre train y test
    limpio = sin_vacios.drop_duplicates(subset=["texto"]).copy()
    duplicados_eliminados = len(sin_vacios) - len(limpio)

    estadisticas_limpieza = {
        "total_inicial": total_inicial,
        "nulos_eliminados": nulos_eliminados,
        "duplicados_eliminados": duplicados_eliminados,
        "total_final": len(limpio),
    }
    return limpio, estadisticas_limpieza


def describe(df: pd.DataFrame, keep_words: tuple = (), extra_stopwords: tuple = ()) -> dict:
    """Calcula las estadísticas del Análisis Exploratorio de Datos (EDA)."""
    # 1. Distribución de clases
    conteos_sentimiento = df["sentimiento"].value_counts().to_dict()
    proporciones = (df["sentimiento"].value_counts(normalize=True).round(3) * 100).to_dict()

    # 2. Longitud de los textos (palabras y caracteres)
    longitudes_palabras = df["texto"].str.split().str.len()
    longitudes_caracteres = df["texto"].str.len()

    estadisticas_longitud = {
        "palabras_mediana": float(longitudes_palabras.median()),
        "palabras_max": int(longitudes_palabras.max()),
        "palabras_min": int(longitudes_palabras.min()),
        "caracteres_mediana": float(longitudes_caracteres.median()),
        "caracteres_max": int(longitudes_caracteres.max()),
        "caracteres_min": int(longitudes_caracteres.min()),
    }

    # 3. Palabras más frecuentes por clase de sentimiento
    stop_words = obtener_stopwords("adjusted", keep_words, extra_stopwords)
    palabras_top_por_clase = {}

    for clase in ["negativo", "neutro", "positivo"]:
        textos_clase = df[df["sentimiento"] == clase]["texto"]
        contador_palabras = Counter()
        for t in textos_clase:
            norm = normalize(t)
            tokens = tokenize(norm)
            filtrados = [strip_accents(tok) for tok in tokens if strip_accents(tok) not in stop_words]
            contador_palabras.update(filtrados)
        palabras_top_por_clase[clase] = contador_palabras.most_common(10)

    return {
        "distribucion_clases": conteos_sentimiento,
        "proporciones_clases": proporciones,
        "longitudes": estadisticas_longitud,
        "top_palabras": palabras_top_por_clase,
    }


def split(df: pd.DataFrame, test_size: float = 0.20, seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Partición estratificada y reproducible con semilla fija."""
    train_df, test_df = train_test_split(
        df,
        test_size=test_size,
        random_state=seed,
        stratify=df["sentimiento"]
    )
    return train_df.reset_index(drop=True), test_df.reset_index(drop=True)
