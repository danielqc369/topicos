# Plan de Proyecto Integrador: Clasificación y Análisis de Reseñas de Alojamientos Turísticos con NLP y Machine Learning

## 1. Visión General del Proyecto
Desarrollar un sistema completo de procesamiento de lenguaje natural (NLP) y Machine Learning para la **clasificación de sentimiento en reseñas de alojamientos turísticos en español** (ej. "Positivo", "Neutro", "Negativo" o bimodal "Positivo" / "Negativo").

El sistema integrará:
1. **Dataset y EDA:** Dataset real de reseñas turísticas en español (+1,500 registros) con análisis exploratorio.
2. **Pipeline de NLP Riguroso y Justificado:** Normalización, tokenización, tratamiento crítico de stop words (conservando negaciones como *"no"*, *"jamás"*, *"nunca"*), comparación empírica de **Stemming vs Lematización**, comparación de **Unigramas vs Unigramas + Bigramas**, y vectorización **TF-IDF**.
3. **Modelos de Machine Learning (Scikit-Learn):**
   - **Modelo 1 (Base Probabilística):** *Multinomial Naive Bayes* (`MultinomialNB`).
   - **Modelo 2 (Lineal / Producción):** *Regresión Logística* (`LogisticRegression`).
   - *Justificación pedagógica y de defensa:* Son los modelos más rápidos de entrenar (segundos), tienen formulación matemática transparente fácil de explicar ante preguntas del docente, y permiten modificaciones en vivo en segundos (ej. cambiar `alpha`, `C`, o `ngram_range`). Descartamos redes neuronales / TensorFlow porque la materia exige los modelos vistos en clase y Scikit-Learn es el estándar de la rúbrica.
4. **Backend (API REST con FastAPI):** Carga los artefactos serializados (`.joblib`), valida entradas (longitud mínima, caracteres no vacíos), expone endpoints de predicción con probabilidades, desglose paso a paso del pipeline y métricas del modelo.
5. **Frontend Interactivo:** Permite al usuario escribir una reseña o cargar archivos, ver la predicción con barras de confianza, inspeccionar el pipeline paso a paso (antes / después) y consultar el tablero de métricas comparativas.
6. **Entregables Académicos:** `CONTRIBUCIONES.md`, `README.md` reproducible y `docs/informe_tecnico.md`.

---

## 2. Decisiones Técnicas Críticas y Justificaciones

| Decisión | Opción Seleccionada | Justificación para Defensa |
| :--- | :--- | :--- |
| **Dominio y Tarea** | Reseñas de Alojamientos / Clasificación de Sentimiento | Conecta directamente con la temática de hospitalidad boliviana, cuenta con datasets ricos en español y tiene un caso de uso comercial evidente. |
| **Librería de ML** | `scikit-learn` (NO TensorFlow/Keras) | La rúbrica exige los 8 modelos de la materia. Scikit-learn es ligero, interpretable, reproducible en 1 comando y permite defender coeficientes y probabilidades sin cajas negras. |
| **Modelo 1** | Multinomial Naive Bayes | Basado en el Teorema de Bayes asumiendo independencia condicional. Excepcional para texto disperso (TF-IDF), cálculo ultra veloz y con un solo hiperparámetro clave: `alpha` (suavizado de Laplace). |
| **Modelo 2** | Regresión Logística con regularización $L_2$ | Aplica la función sigmoide/softmax a una combinación lineal de las características TF-IDF. Otorga pesos interpretables (coeficientes positivos = palabras que indican satisfacción; negativos = quejas). Suele ganar en F1-score. |
| **Tratamiento de Stop Words** | Lista de NLTK en español modificada | **Crítico para sentimiento:** La palabra *"no"* o *"nunca"* son stop words comunes, pero eliminarlas cambia *"no me gustó la habitación"* a *"gustó la habitación"*. Se excluyen explícitamente de la lista de eliminación. |
| **Stemming vs Lematización** | Comparación empírica: NLTK `SnowballStemmer` vs spaCy `es_core_news_sm` | Se entrena el pipeline con ambos y se comparan Accuracy/F1 para justificar cuál queda en el pipeline final. |
| **N-gramas** | Comparación: `(1,1)` vs `(1,2)` | Demuestra cómo los bigramas capturan composiciones semánticas como *"muy limpio"* o *"pésima atención"*. |
| **Backend** | `FastAPI` (Python) | Alto rendimiento asíncrono, documentación automática OpenAPI Swagger (`/docs`), validaciones estrictas con `Pydantic` e integración nativa con `joblib`. |
| **Frontend** | React / Vite + Tailwind CSS | Interfaz moderna, reactiva, con visualización paso a paso del pipeline de texto y dashboard de métricas. |

---

## 3. Estructura del Repositorio Académico

```
proyecto-nlp-resenas/
├── data/
│   ├── raw/
│   │   └── resenas_alojamientos_raw.csv        # Dataset en español con reseñas y etiquetas
│   └── processed/
│       └── resenas_clean.csv                  # Dataset verificado y balanceado
├── notebooks/
│   ├── 01_eda_exploratorio.ipynb              # Distribución de clases, longitud, nubes de palabras
│   └── 02_experimentos_nlp_modelos.ipynb      # Pruebas de tokenización, stemming vs lematización
├── src/
│   ├── nlp/
│   │   ├── __init__.py
│   │   ├── normalizer.py                      # Limpieza: minúsculas, tildes, emojis, urls
│   │   ├── tokenizer.py                       # Tokenización especializada
│   │   └── stopwords_custom.py                # Stop words en español preservando negaciones
│   ├── models/
│   │   ├── __init__.py
│   │   ├── train.py                           # SCRIPT REPRODUCIBLE (1 comando: datos -> .joblib)
│   │   ├── evaluate.py                        # Métricas: Matriz de confusión, F1, Precision, Recall
│   │   └── tune.py                            # GridSearchCV para hiperparámetros (C, alpha)
│   └── artifacts/
│       ├── sentiment_pipeline.joblib          # Pipeline serializado final (TF-IDF + Modelo ganador)
│       ├── naive_bayes_baseline.joblib        # Modelo de referencia
│       └── metrics_summary.json               # Métricas comparativas para la API
├── api/
│   ├── main.py                                # Servidor FastAPI con endpoints REST
│   ├── schemas.py                             # Esquemas Pydantic para request/response
│   └── tests/
│       └── test_api.py                        # Pruebas automatizadas de endpoints
├── frontend/                                  # Interfaz web interactiva
│   ├── index.html
│   ├── src/
│   │   ├── App.tsx                            # Analizador de reseñas en vivo
│   │   ├── components/
│   │   │   ├── PipelineVisualizer.tsx         # Paso a paso del texto crudo a tokens
│   │   │   ├── BatchReviewUploader.tsx        # Carga por lote (.csv o varios textos)
│   │   │   └── MetricsDashboard.tsx           # Comparación Naive Bayes vs Logistic Regression
│   └── package.json
├── docs/
│   └── informe_tecnico.md                     # Justificación de cada decisión técnica
├── README.md                                  # Guía de instalación y ejecución en 1 comando
├── CONTRIBUCIONES.md                          # Trazabilidad individual de commits por estudiante
└── requirements.txt                           # Dependencias congeladas con versiones fijas
```

---

## 4. Plan de Implementación Paso a Paso

### Fase 1: Datos y Análisis Exploratorio (EDA)
- **Dataset:** Compilar o recolectar un dataset curado de más de 1,500 reseñas hoteleras y de hospedaje en español (ej. Booking / TripAdvisor / datasets abiertos en español de reseñas de alojamientos etiquetadas en Positivo / Negativo o calificación de 1 a 5 estrellas).
- **Notebook de EDA (`01_eda_exploratorio.ipynb`):**
  - Análisis de balance de clases (gráfico de barras).
  - Distribución de longitud de reseñas (número de caracteres y de palabras).
  - Top 20 palabras más frecuentes por clase.
  - División estratificada `train_test_split(..., test_size=0.2, random_state=42, stratify=y)`.

### Fase 2: Pipeline de Preprocesamiento de NLP
Implementación modular en `src/nlp/` con función de transformación exportable:
1. **Normalización:**
   - Conversión a minúsculas.
   - Tratamiento de tildes (normalización unicode NFKD) o conservación según impacto.
   - Eliminación de URLs (`http[s]?://...`), menciones, caracteres especiales y números.
   - Conversión/manejo de emojis comunes (ej. 😊 -> `positivo`, 😡 -> `negativo` o eliminación justificada).
2. **Tokenización:** Manejo de contracciones y puntuaciones complejas en español.
3. **Stop Words Personalizadas:**
   - Lista base: `nltk.corpus.stopwords.words('spanish')`.
   - Modificación justificada: Eliminar de la lista de exclusión palabras como `"no"`, `"ni"`, `"nunca"`, `"jamás"`, `"tampoco"` para no destruir el sentido de la negación.
4. **Comparación Experimental:**
   - Opción A: Stemming (`SnowballStemmer('spanish')`).
   - Opción B: Lematización (`spaCy` modelo `es_core_news_sm`).
   - El script ejecutará ambos y generará la tabla comparativa exigida por la rúbrica.
5. **N-gramas y TF-IDF:**
   - Vectorizador `TfidfVectorizer` con:
     - Comparación `ngram_range=(1,1)` vs `ngram_range=(1,2)`.
     - `min_df=2`, `max_df=0.95`.
     - `max_features=5000`.

### Fase 3: Modelado, Ajuste y Serialización
1. **Modelos:**
   - Modelo A: `MultinomialNB(alpha=1.0)`.
   - Modelo B: `LogisticRegression(C=1.0, max_iter=1000, random_state=42)`.
2. **Evaluación de Métricas:**
   - Accuracy, Precision macro/weighted, Recall macro/weighted, F1-score.
   - Matriz de Confusión normalizada con gráfico visual en notebook y exportable en JSON para el frontend.
   - Curva ROC-AUC si es binario, o macro ROC-AUC multiclase.
3. **Ajuste de Hiperparámetros con Validación Cruzada:**
   - `GridSearchCV(cv=5)` para ajustar `alpha` en Naive Bayes (`[0.1, 0.5, 1.0, 2.0]`) y `C` en Regresión Logística (`[0.01, 0.1, 1.0, 10.0]`).
4. **Análisis de Errores:**
   - Extracción de las 5 reseñas donde el modelo tuvo mayor incertidumbre o falló (ej. sarcasmo, reseñas mixtas: *"el desayuno rico pero la cama dura"*).
5. **Serialización:**
   - `joblib.dump(pipeline_ganador, 'src/artifacts/sentiment_pipeline.joblib')`.

### Fase 4: Backend API REST con FastAPI
- **Endpoints mínimos:**
  - `GET /health`: Estado del servicio y versión de artefactos cargados.
  - `POST /predict`: Recibe `{ "texto": "La atención fue maravillosa pero el wifi fallaba un poco" }`.
    - Responde: clase predicha (`"POSITIVO"` / `"NEGATIVO"`), distribución de probabilidades (`{ "POSITIVO": 0.88, "NEGATIVO": 0.12 }`), y el desglose paso a paso del pipeline (`texto_original`, `normalizado`, `tokens`, `sin_stopwords`, `lematizado_o_stems`).
  - `POST /predict/batch`: Procesa múltiples reseñas enviadas en un array o archivo CSV y devuelve predicciones masivas.
  - `GET /metrics`: Retorna las métricas de entrenamiento y prueba (Accuracy, Precision, Recall, F1) y la matriz de confusión comparativa.
- **Validaciones:**
  - Rechazar textos vacíos o con solo espacios.
  - Rechazar textos menores a 3 palabras significativas.
  - Límite máximo de longitud (ej. 5,000 caracteres) con mensaje de error 422 claro.
- **Pruebas Automatizadas:** `pytest api/tests/test_api.py`.

### Fase 5: Frontend Interactivo
- **Analizador de Reseña en Vivo:**
  - Input para escribir o pegar una reseña con contador de palabras.
  - Card de resultado con badge de sentimiento, medidor de confianza (probabilidad %) y tiempo de respuesta en ms.
- **Visualizador Paso a Paso del Pipeline (Exigencia Clave del Proyecto):**
  - Acordeón o diagrama interactivo que muestra la transformación del texto:
    1. Texto Original
    2. Texto Normalizado (minúsculas, sin URLs ni caracteres raros)
    3. Tokens generados
    4. Stop words filtradas (resaltando cómo se protegió la negación)
    5. Raíces o lemas resultantes
    6. Palabras con mayor peso TF-IDF en esa predicción
- **Panel Comparativo de Modelos y Métricas:**
  - Gráficos de barras con Accuracy y F1-score comparando Naive Bayes vs Regresión Logística.
  - Matriz de confusión interactiva.
- **Módulo de Carga por Lote:** Subir archivo `.csv` con reseñas de prueba y descargar reporte clasificado.

### Fase 6: Documentación y Preparación de la Defensa Individual
- **`README.md`:** Instrucciones en un solo comando para entorno virtual, instalación y levantamiento (`uvicorn` + `npm run dev`).
- **`CONTRIBUCIONES.md`:** Asignación clara de tareas por cada integrante del grupo (1 a 4 miembros) vinculada a sus commits en Git:
  - *Integrante 1 (Datos & EDA):* Dataset, exploración estadística, desbalance y limpieza inicial.
  - *Integrante 2 (NLP & Preprocesamiento):* Normalización, tokenizador, stop words, stemming vs lematización.
  - *Integrante 3 (Modelado & Evaluación):* Naive Bayes, Regresión Logística, ajuste de hiperparámetros, matriz de confusión.
  - *Integrante 4 (Backend & Frontend):* API FastAPI, validaciones, interfaz web y visualización paso a paso.
- **Guía de Defensa para "Modificación en Vivo":**
  - Cómo cambiar una stop word en `stopwords_custom.py` y ver el cambio en métricas.
  - Cómo cambiar el hiperparámetro `alpha` o `C` y reentrenar en 3 segundos.
  - Cómo agregar una validación en FastAPI (ej. longitud mínima) y commitear en vivo.

---

## 5. Plan de Verificación y Criterios de Aceptación

### Verificación Técnica
1. **Pipeline Reproducible:** Correr `python src/models/train.py` debe regenerar los modelos `.joblib` y métricas desde cero sin errores.
2. **Pruebas de Backend:** Correr `pytest` debe validar endpoints `/predict`, `/metrics`, y el rechazo de entradas inválidas.
3. **Consistencia de Predicción:** El backend y el notebook deben arrojar exactamente la misma predicción para cualquier texto dado.
4. **Frontend Funcionando:** Cargar la interfaz en el navegador y clasificar al menos 5 reseñas distintas (positivas, negativas, con negaciones complejas).
