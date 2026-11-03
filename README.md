# Aloja-Te Bolivia · Clasificador de Reseñas Turísticas con NLP y Machine Learning

Sistema completo de Procesamiento de Lenguaje Natural (NLP) y Machine Learning para la **clasificación de sentimiento en reseñas de alojamientos turísticos en Bolivia** (`negativo`, `neutro`, `positivo`) y auditoría automática de comentarios.

Desarrollado para el **Proyecto Integrador de Tópicos y Programación Avanzada** y como microservicio de Inteligencia Artificial para la plataforma **Aloja-Te Bolivia**.

---

## 1. Cumplimiento de las Cinco Capas Obligatorias

| Capa | Qué incluye en este proyecto | Dónde se ubica |
| :--- | :--- | :--- |
| **1. Datos y EDA** | 3.230 reseñas de alojamientos en Bolivia con desbalance realista, opiniones mixtas, negaciones complejas, ironía y valores nulos/duplicados. | `data/raw/`, `src/data/` |
| **2. Pipeline de NLP** | Normalización (emojis con polaridad, URLs, jerga), tokenización, stop words adaptadas preservando negaciones (*no*, *nunca*), comparación **Stemming vs Lematización**, **Unigramas vs Bigramas**, y vectorización **TF-IDF**. | `src/nlp/` |
| **3. Modelos de ML** | **Naive Bayes Multinomial** y **Regresión Logística Multinomial** ajustados con validación cruzada estratificada de 5 particiones (`GridSearchCV`), comparados contra una **Línea Base (`DummyClassifier`)** y análisis de errores por fenómeno. | `src/models/` |
| **4. Pipeline Reproducible** | Script maestro de **un solo comando** que procesa datos crudos, entrena y guarda el mejor modelo en `artifacts/model.joblib`. El backend nunca reimplementa el preprocesamiento. | `src/pipeline.py` |
| **5. Backend y Frontend** | API REST en **FastAPI** (`/api/predict`, `/api/batch`, `/api/metrics`, `/api/health`) con documentación interactiva Swagger (`/api/docs`) e interfaz web interactiva con desglose paso a paso del texto. | `api/`, `frontend/` |

---

## 2. Cómo Levantar el Sistema en 1 Solo Comando

### Requisitos:
- Python 3.10 o superior (compatible con Python 3.11, 3.12 y 3.13).

### Pasos:

1. **Instalar dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Ejecutar el Pipeline Reproducible (Entrenar todos los modelos y serializar artefactos):**
   ```bash
   python -m src.pipeline
   ```
   *Generará los datos si no existen, ejecutará los 16 experimentos con validación cruzada y guardará el pipeline ganador en `artifacts/model.joblib`.*

3. **Iniciar el Servidor (Backend + Frontend integrado):**
   ```bash
   uvicorn api.main:app --port 8000 --reload
   ```

4. **Abrir en el Navegador:**
   - **Aplicación Web Interactiva:** [http://localhost:8000](http://localhost:8000)
   - **Documentación Swagger de la API:** [http://localhost:8000/api/docs](http://localhost:8000/api/docs)

---

## 3. Pruebas Automatizadas

El proyecto cuenta con una suite de pruebas automatizadas que verifican el pipeline de NLP, la reproducibilidad y los contratos de la API:

```bash
pytest -v
```

---

## 4. Resultados Obtenidos

Evaluación rigurosa con validación cruzada (CV 5-Folds) y conjunto de prueba independiente (616 reseñas nunca vistas):

| Modelo | Configuración | CV F1 Macro | Exactitud (Prueba) | F1 Macro (Prueba) | Estado |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Línea Base (Dummy)** | Predecir siempre la clase más frecuente | 0.2024 | 43.7 % | 0.2026 | Línea Base |
| **Regresión Logística** | Stemming, Stopwords ajustadas, (1,2), C=1.0 | 0.9343 | 92.7 % | 0.9203 | Candidato |
| **Naive Bayes Multinomial** | Stemming, Stopwords ajustadas, (1,2), alpha=0.1 | **0.9347** | **92.7 %** | **0.9203** | **En Producción** |

*El informe técnico completo y justificaciones matemáticas están en [`docs/informe_tecnico.md`](docs/informe_tecnico.md).*

---

## 5. Conexión con la Plataforma Aloja-Te Bolivia

Este clasificador se integra con la plataforma global de alojamientos de dos formas:

1. **Vía API REST:**
   Cuando un usuario registra una reseña en el frontend (`portal-clientes`), el backend (Spring Boot MS-01 o Gateway API) realiza una petición POST:
   ```json
   POST http://localhost:8000/api/predict
   {
     "texto": "La cabaña en Coroico estaba impecable, anfitrión amable y hermosa vista."
   }
   ```
   Respuesta en menos de 10 ms:
   ```json
   {
     "sentimiento": "positivo",
     "probabilidad": 0.985,
     "distribucion_probabilidades": { "positivo": 0.985, "neutro": 0.012, "negativo": 0.003 }
   }
   ```

2. **Carga Directa del Pipeline Serializado:**
   Cualquier script o worker de Python en `backend/ms-ia/` puede usar el clasificador sin peticiones de red:
   ```python
   import joblib
   modelo = joblib.load("topicos/artifacts/model.joblib")["pipeline"]
   sentimiento = modelo.predict(["Habitación sin agua caliente"])[0]  # Devuelve 'negativo'
   ```

---

## 6. Documentos para la Evaluación y Defensa

- **[`docs/informe_tecnico.md`](docs/informe_tecnico.md):** Justificación de cada técnica de NLP y modelo exigido por la rúbrica.
- **[`docs/modificaciones_en_vivo.md`](docs/modificaciones_en_vivo.md):** Recetas preparadas para implementar cambios en vivo ante el docente.
- **[`CONTRIBUCIONES.md`](CONTRIBUCIONES.md):** Matriz de autoría y commits de cada integrante.
- **[`data/README.md`](data/README.md):** Diccionario del dataset.
