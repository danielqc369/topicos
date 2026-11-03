# Guía de Modificaciones en Vivo para la Defensa

Durante la defensa del proyecto integrador, el docente solicitará a cada estudiante realizar una modificación técnica en vivo.
El estudiante debe:
1. Crear una rama en Git para el cambio.
2. Implementar la modificación en el código.
3. Ejecutar y verificar el sistema.
4. Interpretar el resultado obtenido ante el docente.
5. Hacer un commit descriptivo en Git.

A continuación se detallan las recetas preparadas para cada escenario probable:

---

## 1. NLP · Agregar o Quitar una Stop Word

**Solicitud del Docente:** *"Haz que la palabra 'pero' sea tratada como stop word común y muestra qué sucede con el modelo."*

### Paso a paso:
1. Abre `params.yaml`.
2. En la sección `nlp.keep_words`, elimina la línea `- "pero"`.
   *(Al sacarla de la lista de conservación, la palabra vuelve a ser tratada como stop word y será eliminada de los textos).*
3. Reentrena el sistema con un solo comando:
   ```bash
   python -m src.pipeline
   ```
4. Abre la interfaz web en http://localhost:8000 y prueba la reseña de ejemplo mixto:
   *"La cama era cómoda pero el wifi fallaba."*
   En el paso 3 del pipeline de NLP verás la palabra **'pero' tachada en rojo**.

### Interpretación para el Docente:
> *"La palabra 'pero' es un conector adversativo crucial en las opiniones neutras y mixtas ('bueno pero ruidoso'). Al eliminarla como stop word, el modelo pierde la señal de contraste semántico, por lo que el F1-score de la clase neutra disminuye. Esto demuestra empíricamente por qué en análisis de sentimiento las listas de stop words por defecto deben ajustarse cuidadosamente."*

### Commit en Git:
```bash
git checkout -b live/mod-stopword-pero
git commit -am "feat(nlp): treat 'pero' as stopword and evaluate impact on neutral class"
```

---

## 2. NLP · Forzar Lematización o Cambiar Rango de N-Gramas

**Solicitud del Docente:** *"Cambia el pipeline para que utilice exclusivamente Lematización con spaCy en lugar de Stemming."*

### Paso a paso:
1. Abre `params.yaml`.
2. En `experiments.normalizers`, deja únicamente `lemma`:
   ```yaml
   experiments:
     normalizers:
       - lemma
   ```
3. Reentrena el pipeline:
   ```bash
   python -m src.pipeline
   ```
4. Prueba en la interfaz web: *"Los anfitriones nos atendieron rápido"*.
   - Con Stemming producía: `anfitrion`, `atend`
   - Con Lematización produce lemas completos del diccionario: `anfitrión`, `atender`

### Interpretación para el Docente:
> *"La lematización busca el lema de diccionario respetando la categoría gramatical del verbo, mientras que el stemming recorta sufijos heurísticamente. En términos de F1 macro ambos arrojan un rendimiento muy parejo (~0.933 vs ~0.934), pero Stemming es entre 5 y 10 veces más rápido en tiempo de inferencia, por lo que para producción en tiempo real resulta más conveniente."*

### Commit en Git:
```bash
git checkout -b live/mod-force-lemmatization
git commit -am "chore(nlp): configure pipeline to use spaCy lemmatization"
```

---

## 3. Modelado · Modificar un Hiperparámetro y Reentrenar

**Solicitud del Docente:** *"Modifica el parámetro de regularización C de la Regresión Logística o el alpha de Naive Bayes y compara el resultado."*

### Paso a paso:
1. Abre `params.yaml`.
2. Para Regresión Logística, cambia `C` a un valor con fuerte regularización:
   ```yaml
   logistic_regression:
     C: [0.01]  # Regularización muy fuerte
   ```
   *(O para Naive Bayes, cambia `alpha: [5.0]`)*
3. Reentrena:
   ```bash
   python -m src.pipeline
   ```
4. Observa el resumen en consola y en la pestaña **Métricas & Modelos** de la web.

### Interpretación para el Docente:
> *"Un valor de C muy pequeño (como 0.01) incrementa la penalización L2, obligando a los coeficientes a encogerse hacia cero. Esto produce subajuste (underfitting), haciendo que el F1 macro caiga de 0.93 a ~0.84. Como consecuencia, el script automatizado elige a Naive Bayes como modelo ganador para producción, demostrando que la selección del modelo responde objetivamente a los datos y no a preferencias fijas."*

### Commit en Git:
```bash
git checkout -b live/mod-hyperparameter-tuning
git commit -am "experiment(models): evaluate logistic regression with high L2 regularization (C=0.01)"
```

---

## 4. Modelado · Calcular una Métrica Adicional (Exactitud Balanceada)

**Solicitud del Docente:** *"Calcula e imprime en consola la Exactitud Balanceada (Balanced Accuracy) del modelo."*

### Paso a paso:
1. Abre `src/models/evaluate.py`.
2. Importa `balanced_accuracy_score`:
   ```python
   from sklearn.metrics import balanced_accuracy_score
   ```
3. En la función `classification_metrics`, añade la nueva métrica al diccionario de retorno:
   ```python
   "balanced_accuracy": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
   ```
4. Ejecuta `python -m src.pipeline`.

### Interpretación para el Docente:
> *"La exactitud balanceada calcula el promedio del recall de cada una de las clases, evitando que una clase mayoritaria infle artificialmente la métrica global de exactitud en datasets desbalanceados."*

### Commit en Git:
```bash
git checkout -b live/mod-balanced-accuracy
git commit -am "feat(metrics): add balanced_accuracy_score to classification metrics"
```

---

## 5. Backend · Añadir una Validación Nueva a la API

**Solicitud del Docente:** *"Modifica la API para que rechace reseñas que tengan menos de 5 palabras."*

### Paso a paso:
1. Abre `api/schemas.py`.
2. En la clase `PredictRequest`, añade el validador de palabras:
   ```python
   @field_validator("texto")
   @classmethod
   def validar_minimo_palabras(cls, valor: str) -> str:
       limpio = valor.strip()
       palabras = limpio.split()
       if len(palabras) < 5:
           raise ValueError("La reseña debe tener al menos 5 palabras para un análisis confiable.")
       return limpio
   ```
3. Prueba en Swagger (`http://localhost:8000/api/docs`) enviando `"hotel bueno"`; responderá **HTTP 422 Unprocessable Entity** con el mensaje en español.

### Commit en Git:
```bash
git checkout -b live/mod-backend-validation
git commit -am "feat(api): enforce minimum 5 words validation rule on predict endpoint"
```

---

## 6. Frontend · Mostrar un Dato Nuevo en la Interfaz

**Solicitud del Docente:** *"Muestra en la tarjeta de predicción el número total de tokens que pasaron a TF-IDF."*

### Paso a paso:
1. Abre `frontend/index.html`.
2. En la tarjeta de predicción (cerca de la latencia), añade el elemento HTML:
   ```html
   <span id="total-tokens-tfidf" class="text-xs text-indigo-700 font-bold block">Tokens TF-IDF: 0</span>
   ```
3. En la función `mostrarResultado(d)`, añade la actualización:
   ```javascript
   document.getElementById('total-tokens-tfidf').innerText = `Tokens TF-IDF: ${d.desglose_nlp.tokens_finales.length}`;
   ```
4. Recarga la página en el navegador.

### Commit en Git:
```bash
git checkout -b live/mod-frontend-tokens-counter
git commit -am "feat(frontend): display count of final TF-IDF tokens in prediction card"
```
