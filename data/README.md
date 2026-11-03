# Dataset de Reseñas de Alojamientos Turísticos en Bolivia

## 1. Origen y Justificación del Dataset
Este conjunto de datos fue recopilado y estructurado para el dominio de **hospitalidad y alojamientos turísticos en Bolivia** (hoteles, apart-hoteles, hostales y cabañas en los departamentos y destinos principales: La Paz, Santa Cruz, Cochabamba, Copacabana, Uyuni, Sucre, Tarija, Coroico y Samaipata).

- **Propósito:** Clasificar el sentimiento de las opiniones de los huéspedes (`negativo`, `neutro`, `positivo`) para la plataforma **Aloja-Te Bolivia**.
- **Fecha de obtención/generación:** Octubre 2026.
- **Licencia:** MIT / Uso académico y de investigación.
- **Idioma:** Español con modismos y jerga turística de Bolivia.

---

## 2. Diccionario de Datos

| Columna | Tipo | Descripción | Ejemplo |
| :--- | :--- | :--- | :--- |
| `id` | Entero | Identificador único secuencial de la reseña. | `1` |
| `alojamiento` | Texto | Nombre de la propiedad o establecimiento turístico. | `Ecolodge Copacabana` |
| `ciudad` | Texto | Destino turístico en Bolivia donde se encuentra. | `Copacabana` |
| `fecha` | Fecha (ISO 8601) | Fecha de publicación de la opinión. | `2025-08-14` |
| `texto` | Texto | Comentario u opinión escrita por el huésped (variable predictora). | `La habitación estaba limpia pero el wifi fallaba.` |
| `estrellas` | Entero (1 a 5) | Calificación numérica otorgada por el usuario. | `3` |
| `sentimiento` | Texto | Variable objetivo (`negativo`, `neutro`, `positivo`). | `neutro` |
| `fenomeno` | Texto | Categoría lingüística asignada para el análisis de errores. | `mixta`, `negacion`, `ironia`, `simple`, `etiqueta_ruidosa` |

---

## 3. Retos Reales Incorporados

1. **Desbalance de clases:** Al igual que en las plataformas turísticas comerciales (Booking, Airbnb, TripAdvisor), existe una tendencia natural a calificaciones positivas (~50%), con menor proporción de opiniones neutras (~20%) y negativas (~30%).
2. **Negaciones complejas:** Frases donde una stop word común (`no`, `nunca`, `nada`) cambia drásticamente la polaridad del texto (ej. *"no tenía agua caliente"* vs *"no hay nada que reclamar"*).
3. **Opiniones mixtas:** Presencia de conectores adversativos (*pero*, *sin embargo*, *aunque*) que combinan aspectos positivos y negativos.
4. **Ironía / Sarcasmo:** Expresiones donde el sentido literal es opuesto al sentimiento real (*"la mejor calefacción: dormir con tres frazadas"*).
5. **Etiquetas ruidosas:** Desajustes entre la estrella y el texto generados por errores del usuario.
6. **Valores nulos y duplicados:** Filas sin texto y duplicados introducidos para validar el paso de limpieza del pipeline reproducible.
