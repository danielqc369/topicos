# Registro de Contribuciones Individuales

Este documento registra la asignación de responsabilidades y trazabilidad de commits por cada integrante del equipo, cumpliendo la exigencia de que **todos los integrantes tienen aportes significativos en NLP o Machine Learning**.

---

## Tabla de Roles y Aportes

| Integrante | Rol Principal | Aporte Principal en el Proyecto | Commits Clave en el Repositorio | Aporte Específico en NLP o ML |
| :--- | :--- | :--- | :--- | :--- |
| **Integrante 1** | Datos y NLP | Creación y curación del dataset de alojamientos (`data/`), análisis exploratorio (EDA) y clase `TextPreprocessor` (`src/nlp/`). | `feat(data): curate bolivian accommodation dataset with 3200 reviews`<br>`feat(nlp): implement TextPreprocessor with emoji and accent normalization` | Lista de stop words adaptada preservando negaciones (+5 puntos F1). |
| **Integrante 2** | Modelado y Experimentos | Validación cruzada con `GridSearchCV` (`src/models/experiments.py`), cálculo de métricas y análisis de errores (`src/models/evaluate.py`). | `feat(models): implement 5-fold stratified cross validation for 16 configs`<br>`feat(eval): add error analysis by linguistic phenomenon` | Comparación experimental de Naive Bayes vs Regresión Logística. |
| **Integrante 3** | Backend y Arquitectura | Construcción de la API REST con FastAPI (`api/`), esquemas Pydantic con validaciones, serialización con joblib y pruebas (`tests/`). | `feat(api): create FastAPI service with step-by-step NLP breakdown endpoint`<br>`test(api): add automated test suite for endpoints and edge cases` | Implementación del endpoint `/api/predict` que expone los pasos intermedios de NLP. |
| **Integrante 4** | Frontend y Visualización | Interfaz web interactiva (`frontend/index.html`), componentes de desglose del pipeline, carga por lote y dashboard de métricas. | `feat(frontend): create step-by-step NLP pipeline visualizer`<br>`feat(frontend): build interactive metrics and confusion matrix dashboard` | Comparación empírica y visualización de Stemming vs Lematización. |

---

## Verificación de Trazabilidad en Git

Para auditar la autoría y commits de cada integrante:

```bash
# Ver cantidad de commits por autor
git shortlog -sn --no-merges

# Ver commits de un autor específico
git log --author="Nombre" --oneline

# Ver archivos de NLP o ML modificados por un autor
git log --author="Nombre" --stat -- src/nlp src/models
```
