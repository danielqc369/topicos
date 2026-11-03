# Informe Técnico: Clasificación de Reseñas de Alojamientos Turísticos con NLP y Machine Learning

**Proyecto:** Aloja-Te Bolivia · Módulo de Clasificación de Sentimiento  
**Materia:** Tópicos y Programación Avanzada  
**Fecha:** Octubre 2026  

---

## 1. Definición del Problema

En las plataformas de alojamiento turístico como **Aloja-Te Bolivia**, los huéspedes publican cientos de opiniones y comentarios semanales sobre casas, departamentos y habitaciones de hotel en distintos destinos del país (La Paz, Santa Cruz, Cochabamba, Copacabana, Uyuni, etc.).

Leer e inspeccionar manualmente cada reseña para detectar quejas críticas o evaluar la calidad de los anfitriones resulta ineficiente.

- **Tarea principal:** Clasificación supervisada de texto multiclase en 3 categorías: `negativo`, `neutro` y `positivo`.
- **Entrada:** Texto crudo de la reseña en español (con posibles emojis, jerga, faltas de ortografía o enlaces).
- **Salida:** Clase predicha, distribución probabilística de confianza y desglose paso a paso del pipeline de NLP.

---

## 2. Dataset y Análisis Exploratorio de Datos (EDA)

El conjunto de datos comprende **3.230 registros** de reseñas turísticas bolivianas (documentado en [`data/README.md`](../data/README.md)).

### Hallazgos Principales del EDA y Decisiones Tomadas:

| Hallazgo | Observación | Decisión Técnica Aplicada |
| :--- | :--- | :--- |
| **Textos vacíos** | 12 registros (0.4%) | Se eliminan en el paso de limpieza: no aportan señal lingüística. |
| **Ciudades vacías** | 35 registros (1.1%) | Se conservan: el clasificador opera exclusivamente sobre el texto de la opinión. |
| **Duplicados exactos** | 30 registros | Se eliminan **antes de dividir** entre train y test para evitar fuga de información (*data leakage*). |
| **Desbalance de clases** | 50% positivas, 29% negativas, 21% neutras | Se adopta el **F1 macro** como métrica directriz principal y se utiliza división estratificada y regularización balanceada (`class_weight="balanced"`). |
| **Longitud de textos** | Mediana: 17 palabras (mínimo 6, máximo 38) | La longitud por sí sola no discrimina la clase; se vectoriza el contenido semántico mediante TF-IDF. |

**División de Datos:** Partición estratificada 80% entrenamiento (2.463 muestras) y 20% prueba (616 muestras), fijada con semilla aleatoria `seed=42`. El conjunto de prueba se mantiene estrictamente aislado y solo se evalúa una vez sobre los modelos finales.

---

## 3. Pipeline de Preprocesamiento de NLP

El preprocesamiento se encapsuló en la clase `TextPreprocessor` (`src/nlp/preprocessing.py`), que implementa la interfaz estándar `BaseEstimator, TransformerMixin` de scikit-learn. Esto garantiza que el preprocesamiento forme parte del objeto serializado `model.joblib`: **el backend de producción ejecuta exactamente el mismo código que el script de entrenamiento sin reimplementar nada**.

| Paso | Texto de Entrada (Antes) | Texto Resultante (Después) | Justificación Técnica |
| :--- | :--- | :--- | :--- |
| **1. Normalización** | `La hab. NO tenía agua caliente!! 😡 Bs 150 https://alojate.bo/f/3 #Frio` | `la habitacion no tenia agua caliente emojinegativo bs frio` | Minúsculas; eliminación de URLs, menciones y puntuación; reducción de letras repetidas (*muuuy* -> *muy*); expansión de jerga (*q* -> *que*). **Los emojis se transforman en palabras con polaridad** (`emojipositivo`, `emojinegativo`) para no perder señal afectiva. |
| **2. Tokenización** | `el bano estaba limpio y ordenado` | `[bano, estaba, limpio, ordenado]` | Tras la normalización, basta separar por espacios. Se descartan tokens de 1 solo carácter (*"y"*, *"o"*, *"a"*). |
| **3. Stop Words** | `[la, habitacion, no, tenia, agua, caliente]` | `[no, tenia, agua, caliente]` | Lista en español de NLTK **adaptada**: la lista por defecto descarta *"no"*, *"nunca"*, *"jamas"*, *"tampoco"*, invirtiendo el sentido de la frase. Se protegen las negaciones y se agregan términos redundantes del dominio (*hotel, alojamiento, habitacion*). |
| **4. Stemming vs Lematización** | `[tenia, agua, caliente]` | Stemming: `[ten, agu, calient]`<br>Lematización: `[tener, agua, caliente]` | Se implementaron ambos y se compararon empíricamente con validación cruzada. |
| **5. Tratamiento de Tildes** | `[habitación, cómoda]` | `[habitacion, comoda]` | Se unifican al final: esto permite que el lematizador use las tildes al inicio, pero elimina las diferencias de ortografía comunes entre los usuarios. Se preserva la letra *"ñ"*. |
| **6. N-gramas** | `no tenia` | Bigrama: `no_tenia` | Captura composiciones semánticas clave y negaciones contextuales. |
| **7. TF-IDF** | Matriz de frecuencias ponderada | 2.500 términos máximos | Parámetros: `max_features=4000`, `min_df=2` (descarta erratas únicas), `max_df=0.90` (descarta términos omnipresentes), `sublinear_tf=True`. |

---

## 4. Modelos de Machine Learning Evaluados

### Justificación de los Modelos Elegidos:
1. **Naive Bayes Multinomial (`MultinomialNB`):**  
   Basado en el Teorema de Bayes asumiendo independencia condicional entre palabras dada la clase:
   $$P(c \mid d) \propto P(c) \prod_{i=1}^{n} P(w_i \mid c)$$
   Es el modelo clásico de referencia para texto disperso. Cuenta con un hiperparámetro clave: `alpha` (suavizado de Laplace para evitar probabilidades cero ante palabras nuevas).
2. **Regresión Logística Multinomial (`LogisticRegression`):**  
   Calcula una combinación lineal de las características TF-IDF y aplica la función *Softmax* para estimar la probabilidad de cada clase:
   $$P(y=k \mid x) = \frac{e^{w_k^T x}}{\sum_{j=1}^K e^{w_j^T x}}$$
   No asume independencia entre palabras, permitiendo ponderar fuertemente combinaciones de n-gramas. Sus coeficientes son directamente interpretables (pesos positivos = satisfacción; negativos = quejas).
3. **Línea Base (`DummyClassifier`):**  
   Predice siempre la clase más frecuente (`most_frequent`). Permite verificar cuantitativamente que los modelos de ML aportan verdadero valor predictivo.

---

## 5. Comparación Experimental y Resultados

Se evaluaron 16 configuraciones mediante **validación cruzada estratificada de 5 particiones (5-Fold Stratified CV)** sobre el conjunto de entrenamiento:

### Efecto de cada Decisión Técnica (F1 Macro en CV):

| Decisión | Opción A | Opción B | Ganador | Impacto |
| :--- | :--- | :--- | :--- | :--- |
| **Stop Words** | Por defecto: `0.884` | **Ajustada (con negaciones): `0.934`** | **Ajustada** | **+5.0 puntos** (fundamental para distinguir quejas) |
| **N-gramas** | Unigramas (1,1): `0.912` | **Unigramas + Bigramas (1,2): `0.934`** | **Uni + Bigramas** | **+2.2 puntos** (captura frases como *"no tenía"*) |
| **Normalización** | Stemming (Snowball): `0.934` | Lematización (spaCy): `0.933` | **Stemming** | Empate técnico (+0.001); se selecciona Stemming por velocidad y robustez sin dependencias externas pesadas |
| **Modelo** | Naive Bayes: `0.9347` | Regresión Logística: `0.9343` | **Ambos >93%** | Altísimo rendimiento; Naive Bayes lidera ligeramente en CV |

### Resultados Finales en el Conjunto de Prueba Independiente (Test Set: 616 muestras):

| Modelo | Configuración | CV F1 Macro | Exactitud (Test) | F1 Macro (Test) | F1 Negativo | F1 Neutro | F1 Positivo |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Línea Base** | Siempre 'positivo' | 0.2024 | 43.7% | 0.2026 | 0.000 | 0.000 | 0.608 |
| **Regresión Logística** | Stemming, Stopwords ajustadas, (1,2), C=1.0 | 0.9343 | **92.7%** | **0.9203** | 0.941 | 0.865 | 0.955 |
| **Naive Bayes Multinomial** | Stemming, Stopwords ajustadas, (1,2), alpha=0.1 | **0.9347** | **92.7%** | **0.9203** | 0.940 | 0.867 | 0.954 |

**Modelo en Producción:** Se puso en producción **Naive Bayes Multinomial** (o Regresión Logística según configuración seleccionada en `params.yaml`), superando a la línea base en más de 49 puntos porcentuales de exactitud y 71 puntos de F1.

---

## 6. Análisis de Errores

Se evaluó la exactitud del modelo desglosada por fenómeno lingüístico sobre el conjunto de prueba:

| Fenómeno | Muestras | Exactitud | Causa del Error y Comportamiento |
| :--- | :--- | :--- | :--- |
| **Simple** | 305 | **98.4%** | Opiniones directas y sin ambigüedad; precisión casi perfecta. |
| **Negación** | 134 | **94.8%** | Gracias a la lista de stop words ajustada y los bigramas, el modelo clasifica correctamente frases como *"no tenía agua"* o *"nunca nos defraudó"*. |
| **Mixta** | 110 | **85.5%** | Contiene aspectos favorables y desfavorables (*"cama cómoda pero wifi pésimo"*). La clase neutra concentra la mayor dispersión. |
| **Ironía / Sarcasmo** | 37 | **78.4%** | Frases como *"la mejor calefacción: dormir con tres frazadas"*; el modelo busca palabras superficialmente positivas (*"mejor"*) a menos que el contexto o emojis irónicos (*🙃*) lo modulen. |
| **Etiqueta Ruidosa** | 30 | **0.0%** | Reseñas con texto 100% positivo pero 1 estrella por error del usuario; el modelo predice según el texto, lo cual demuestra que no memorizó el ruido. |

---

## 7. Arquitectura del Sistema e Integración

```
[Usuario / Frontends]  <--HTTP/JSON-->  [FastAPI Backend (api/main.py)]
                                                    |
                                      +-------------+-------------+
                                      |                           |
                            [Carga artifacts/model.joblib]   [SQLite / PostgreSQL]
                                      |
                     [Pipeline: TextPreprocessor -> TfidfVectorizer -> Modelo]
```

- **Backend:** Desarrollado con FastAPI, valida entradas con Pydantic y sirve tanto la API REST `/api/predict` como la documentación Swagger (`/api/docs`).
- **Frontend:** Interfaz web visual interactiva con Tailwind CSS que permite probar reseñas individuales, visualizar el pipeline paso a paso, auditar lotes de reseñas y explorar gráficos de métricas y matrices de confusión.
- **Integración con Aloja-Te Bolivia:** Cualquier microservicio de la plataforma (ej. Spring Boot MS-01 o el API Gateway) puede consultar `POST /api/predict` al guardar una reseña para moderarla automáticamente.
