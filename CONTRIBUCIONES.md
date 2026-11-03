# Registro de Contribuciones

**Proyecto:** Clasificador de Reseñas de Alojamientos Turísticos con NLP y Machine Learning  
**Materia:** Tópicos y Programación Avanzada  
**Autor:** Daniel Quispe Choque  
**Modalidad:** Individual (100% de autoría y desarrollo de punta a punta)  

---

## Detalle de Contribución por Capa del Sistema

Como proyecto de desarrollo individual, todas las áreas de la arquitectura, desde los datos crudos hasta la interfaz gráfica, fueron construidas, integradas y probadas por **Daniel Quispe Choque**:

| Capa del Proyecto | Responsabilidad Técnica | Commits Clave en el Repositorio | Aporte Específico en NLP y Machine Learning |
| :--- | :--- | :--- | :--- |
| **1. Datos y EDA** | Curación y generación del dataset de alojamientos en Bolivia (`data/`), análisis de valores faltantes, deduplicación y partición estratificada (`src/data/prepare.py`). | `feat(data): setup dataset and data preparation pipeline for bolivian accommodations` | Tratamiento justificado de desbalance de clases y eliminación de fuga de datos (*data leakage*). |
| **2. Pipeline de NLP** | Construcción del transformador `TextPreprocessor` (`src/nlp/preprocessing.py`): normalización, manejo de emojis, tokenización, stop words adaptadas y stemming vs lematización. | `feat(nlp): implement TextPreprocessor with normalization, emoji handling and protected stopwords` | **Lista de stop words ajustada:** Se preservaron las negaciones (*no*, *nunca*, *jamas*, *tampoco*) elevando el F1-Score en +5 puntos. |
| **3. Modelado y ML** | Validación cruzada de 5 particiones con `GridSearchCV` (`src/models/experiments.py`), cálculo de métricas (`src/models/evaluate.py`) y script de entrenamiento (`src/models/train.py`). | `feat(models): implement stratified cross validation, grid search and reproducible training pipeline` | Comparación experimental de Naive Bayes Multinomial vs Regresión Logística vs Línea Base (Dummy) y análisis de errores por fenómeno. |
| **4. Backend (API)** | Desarrollo de la API REST en FastAPI (`api/main.py`), esquemas de validación Pydantic (`api/schemas.py`), servicio singleton y manejo de errores HTTP. | `feat(api,frontend): add FastAPI REST service and interactive web UI with step-by-step NLP breakdown` | Endpoint `POST /api/predict` que expone los pasos intermedios del pipeline sin reimplementar el preprocesamiento. |
| **5. Frontend** | Interfaz web interactiva (`frontend/index.html`) con Tailwind CSS: analizador en tiempo real, desglose paso a paso, auditoría por lote y tablero de métricas. | `feat(api,frontend): add FastAPI REST service and interactive web UI with step-by-step NLP breakdown` | Visualización en vivo de la transformación del texto (Original $\rightarrow$ Normalizado $\rightarrow$ Tokens $\rightarrow$ Stopwords $\rightarrow$ Raíces). |
| **6. Testing y Docs** | Suite de pruebas automatizadas con `pytest` (`tests/`), informe técnico (`docs/informe_tecnico.md`) y guía de modificaciones en vivo. | `test: add automated test suite for nlp preprocessor, pipeline reproducibility and api contracts`<br>`docs: add technical report, live modification guide, interactive review and deliverables` | 14 pruebas automatizadas cubriendo todas las capas del sistema. |

---

## Trazabilidad y Verificación en Git

El historial del repositorio refleja la totalidad de los commits realizados por el autor:

```bash
# Ver historial de autoría
git log --author="Daniel" --oneline

# Ver detalle de archivos modificados
git log --stat
```
