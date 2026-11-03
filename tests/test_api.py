"""Pruebas automatizadas de la API REST."""

from fastapi.testclient import TestClient
import pytest

from api.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    datos = response.json()
    assert datos["estado"] == "ok"
    assert "modelo_en_produccion" in datos
    assert "version_modelo" in datos
    assert datos["etiquetas"] == ["negativo", "neutro", "positivo"]


def test_predict_positive_review():
    payload = {
        "texto": "Excelente atención, la cama súper cómoda y la vista al lago hermosa. 10/10!"
    }
    response = client.post("/api/predict", json=payload)
    assert response.status_code == 200
    datos = response.json()
    assert datos["sentimiento"] == "positivo"
    assert datos["probabilidad"] > 0.5
    assert "desglose_nlp" in datos
    assert "distribucion_probabilidades" in datos
    assert datos["distribucion_probabilidades"]["positivo"] > 0.5


def test_predict_validation_empty_text():
    # El API debe rechazar textos vacíos con código 422
    payload = {"texto": "   "}
    response = client.post("/api/predict", json=payload)
    assert response.status_code == 422


def test_predict_batch():
    payload = {
        "resenas": [
            "Excelente lugar y muy limpio",
            "Pésimo servicio, agua congelada y cama rota",
            "Normal, precio acorde sin lujos"
        ]
    }
    response = client.post("/api/batch", json=payload)
    assert response.status_code == 200
    datos = response.json()
    assert datos["total"] == 3
    assert len(datos["resultados"]) == 3
    assert "resumen_sentimientos" in datos


def test_metrics_endpoint():
    response = client.get("/api/metrics")
    assert response.status_code == 200
    datos = response.json()
    assert "production" in datos
    assert "models" in datos
    assert "experiments" in datos
    assert "factor_effects" in datos
