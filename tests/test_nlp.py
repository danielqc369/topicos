"""Pruebas automatizadas para el pipeline de NLP."""

import pytest
from src.nlp.preprocessing import (
    TextPreprocessor,
    normalize,
    tokenize,
    strip_accents,
    obtener_stopwords,
)


def test_strip_accents():
    assert strip_accents("habitación") == "habitacion"
    assert strip_accents("baño") == "baño"  # La letra ñ debe conservarse
    assert strip_accents("cómodo y cálido") == "comodo y calido"


def test_normalize_emojis_urls_and_slang():
    texto_crudo = "La cabaña está muuuy hermosa 😍 https://fotos.com #turismo q lindo"
    texto_norm = normalize(texto_crudo)

    # 1. Minúsculas
    assert texto_norm == texto_norm.lower()
    # 2. Reducción de elongación: 'muuuy' -> 'muy'
    assert "muy" in texto_norm and "muuuy" not in texto_norm
    # 3. Conversión de emoji a categoría de sentimiento
    assert "emojipositivo" in texto_norm
    # 4. Eliminación de URL
    assert "https" not in texto_norm
    # 5. Expansión de jerga chat: 'q' -> 'que'
    assert " que " in f" {texto_norm} "


def test_tokenize():
    norm = "el bano estaba limpio y ordenado"
    tokens = tokenize(norm)
    # Se eliminan tokens de un solo caracter ('y')
    assert "y" not in tokens
    assert "limpio" in tokens
    assert "ordenado" in tokens


def test_adjusted_stopwords_preserve_negations():
    palabras_a_conservar = ("no", "nunca", "jamas", "nada", "pero")
    stopwords_ajustadas = obtener_stopwords("adjusted", palabras_a_conservar=palabras_a_conservar)

    # Las negaciones clave NO deben eliminarse
    for palabra in ["no", "nunca", "jamas", "nada", "pero"]:
        assert palabra not in stopwords_ajustadas

    # Palabras comunes sin sentimiento SÍ deben eliminarse
    assert "de" in stopwords_ajustadas
    assert "el" in stopwords_ajustadas
    assert "para" in stopwords_ajustadas


def test_text_preprocessor_explain():
    pre = TextPreprocessor(normalizer="stem", stopword_list="adjusted", keep_words=("no", "pero"))
    explicacion = pre.explain("La habitación no tenía agua caliente pero la cama era cómoda.")

    assert "original" in explicacion
    assert "normalized" in explicacion
    assert "tokens" in explicacion
    assert "removed_stopwords" in explicacion
    assert "without_stopwords" in explicacion
    assert "roots" in explicacion
    assert "final" in explicacion

    # Verificar que 'no' no fue removido
    assert "no" in explicacion["without_stopwords"]
