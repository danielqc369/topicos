"""Pruebas automatizadas de reproducibilidad y entrenamiento."""

from pathlib import Path
import joblib
import pandas as pd

from src.config import ARTIFACTS_DIR, PARAMS_FILE, load_params


def test_params_file_exists_and_loads():
    assert PARAMS_FILE.exists()
    params = load_params()
    assert "seed" in params
    assert "data" in params
    assert "nlp" in params
    assert "experiments" in params


def test_artifacts_exist():
    assert (ARTIFACTS_DIR / "model.joblib").exists()
    assert (ARTIFACTS_DIR / "metrics.json").exists()
    assert (ARTIFACTS_DIR / "experiments.csv").exists()
    assert (ARTIFACTS_DIR / "errors.csv").exists()


def test_model_pipeline_predicts():
    modelo_path = ARTIFACTS_DIR / "model.joblib"
    artefacto = joblib.load(modelo_path)
    pipeline = artefacto["pipeline"]

    texto_prueba = "El hotel estuvo excelente, habitación impecable y anfitrión muy amable"
    prediccion = pipeline.predict([texto_prueba])[0]
    probabilidades = pipeline.predict_proba([texto_prueba])[0]

    assert prediccion in ["negativo", "neutro", "positivo"]
    assert len(probabilidades) == 3
    assert prediccion == "positivo"


def test_experiments_csv_valid():
    df_exp = pd.read_csv(ARTIFACTS_DIR / "experiments.csv")
    assert "model" in df_exp.columns
    assert "cv_f1_macro" in df_exp.columns
    assert len(df_exp) >= 8  # Debe contener múltiples configuraciones evaluadas
