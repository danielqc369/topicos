# Aloja-Te Bolivia · Clasificador de Reseñas (1er Parcial) & Agente IA Copiloto (2do Parcial)

> **Repositorio principal del software completo (microservicios y portales web/móvil):**
> **[https://github.com/Dxnxxl369/Aloja-Te](https://github.com/Dxnxxl369/Aloja-Te)**
>
> **¿Qué es este repositorio (`danielqc369/topicos`)?**
> Este repositorio contiene el **módulo de Inteligencia Artificial y Procesamiento de Lenguaje Natural (1er Parcial)** junto con su **evolución como Agente IA / Copiloto (2do Parcial, carpeta [`agente/`](agente/))**, diseñado como **complemento inteligente** que se conecta vía REST al ecosistema de microservicios de **Aloja-Te Bolivia**.

---

## 1. Sobre la Plataforma Aloja-Te Bolivia

**Aloja-Te** es una plataforma digital de reservas y gestión de alojamientos turísticos en Bolivia (casas, cabañas y hoteles con habitaciones) construida con arquitectura de microservicios:

- **MS-01 Usuarios y Alojamientos** (Spring Boot / PostgreSQL) — Gestión de usuarios, propiedades, habitaciones, fotografías, moderación y valoraciones.
- **MS-02 Reservas y Estadías** (NestJS / DynamoDB) — Reservas, disponibilidad, check-in con PIN de 6 dígitos y check-out.
- **MS-03 Comercial y Financiero** (Laravel DDD / SQLite-Postgres) — Pagos (QR/Transferencia), comisiones y liquidaciones a anfitriones.
- **MS-04 IA y Copiloto** (FastAPI) — Servicio de NLP de reseñas, moderación visual y reportes generativos.
- **API Gateway** (Node.js/Express `:8080`) y **Portales Web / Móvil** (`portal-clientes`, `portal-anfitrion`, `portal-admin`, `app-movil`).

El código fuente completo de los microservicios y frontends se encuentra en:
**[https://github.com/Dxnxxl369/Aloja-Te](https://github.com/Dxnxxl369/Aloja-Te)**

---

## 2. Cómo Funciona el Agente IA (`agente/`) — Complemento del 2do Parcial

La carpeta [`agente/`](agente/) implementa un **Agente IA conversacional con Harness propio** (FastAPI en `:8010` + Groq LLM `openai/gpt-oss-120b`) integrado en los tres portales de Aloja-Te (`CLIENTE`, `ANFITRION` y `ADMINISTRADOR`).

### Patrones Agénticos Implementados (`parcial2.pdf`)

| Patrón | Implementación en `agente/` | Rol en el flujo |
| :--- | :--- | :--- |
| **Patrón 7 · Router y especialistas** | [`agente/app/router_ramas.py`](agente/app/router_ramas.py) | Clasifica cada solicitud en 7 ramas (`ANALISIS_RESENAS`, `GESTION_ALOJAMIENTOS`, `GESTION_USUARIOS`, `RESERVAS_OPERACION`, `MODERACION_RESENAS_HITL`, `REPORTES_PDF`, `FUERA_DE_ALCANCE`) y carga solo el `System Prompt` y herramientas de esa especialidad. |
| **Patrón 1 · Tool use** | [`agente/app/tool_registry.py`](agente/app/tool_registry.py) y [`agente/app/tools_executor.py`](agente/app/tools_executor.py) | Expone **42 herramientas operativas** tipadas con JSON Schema (organizadas en árbol: `READ_ONLY`, `HITL`, `EXPORTACION`, `IMPORTACION`) conectadas al clasificador NLP del 1er Parcial, al Gateway (`:8080`) y a MS-04 (`:3004`). |
| **Patrón 3 · ReAct** | [`agente/app/harness.py`](agente/app/harness.py) | Bucle de hasta **6 paradas** (`MAX_ITERACIONES = 6`) que alterna razonamiento del LLM, llamada a herramientas (incluida `solicitar_mas_tools` para expandir ramas bajo demanda) y observación de resultados reales o faltantes (`falta_info=True`). |
| **Patrón 9 · Human in the loop (HITL)** | [`agente/app/main.py`](agente/app/main.py) (`/api/copiloto/confirmar`) | Pausa cualquier acción de escritura (lotes CSV, ajuste de precios, fotos/portada, creación/edición, moderación) mediante tarjetas interactivas (`CHECKLIST`, `FORMULARIO_ALOJAMIENTO`, `CONFIRMACION_SIMPLE`) hasta que el usuario confirme o cancele. |

### Árbol de Herramientas y Control por Rol (RBAC)
Para no saturar la ventana de contexto del modelo, el `System Prompt` recibe únicamente la raíz del árbol (`solicitar_mas_tools`) y las herramientas iniciales de la rama activa:
- **`READ_ONLY` (19 tools):** consultas en tiempo real de alojamientos, habitaciones, reseñas NLP, reservas, disponibilidad, finanzas, usuarios y auditoría.
- **`HITL` (18 tools):** acciones con confirmación previa del usuario (precios en lote, fotos/portada, unidades, reservas, moderación).
- **`EXPORTACION` (2 tools):** `generar_reporte_pdf` (con selección estricta de columnas y enlace directo `?q=` al módulo de Reportes) y `exportar_datos_csv`.
- **`IMPORTACION` (3 tools):** `importar_alojamientos_lote_hitl`, `importar_tarifas_csv_hitl` y `clasificar_resenas_lote_importadas`.
- **RBAC:** `CLIENTE` (16 tools) · `ANFITRION` (33 tools) · `ADMINISTRADOR` (42 tools).

### Diagramas y Justificación Técnica
En [`diagramas/`](diagramas/) se encuentran los diagramas de flujo y arquitectura del agente:
- [`diagramas/figura1_flujo_patrones_agente.png`](diagramas/figura1_flujo_patrones_agente.png) — Flujo completo de patrón a patrón.
- [`diagramas/figura2_casos_de_uso_patrones.png`](diagramas/figura2_casos_de_uso_patrones.png) — Recorrido de los 5 escenarios de prueba.
- [`diagramas/JUSTIFICACION_PATRONES.md`](diagramas/JUSTIFICACION_PATRONES.md) — Justificación de cada patrón elegido.
- [`diagramas/06_catalogo_todas_las_tools.png`](diagramas/06_catalogo_todas_las_tools.png) y [`diagramas/07_arbol_tools_jerarquico.png`](diagramas/07_arbol_tools_jerarquico.png) — Catálogo y árbol jerárquico de las 42 herramientas.

---

## 3. Cómo Ejecutar el Agente (`agente/`) y sus Pruebas

1. **Crear entorno virtual e instalar dependencias:**
   ```bash
   cd agente
   python -m venv .venv
   # En Windows PowerShell: .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. **Configurar variables de entorno:**
   Copia `agente/.env.example` a `agente/.env` y coloca tu `GROQ_API_KEY`.
3. **Levantar el servidor del Agente (`:8010`):**
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8010 --reload
   ```
4. **Ejecutar la suite de pruebas del agente:**
   ```bash
   pytest -v tests/test_5_casos.py
   ```

---

## 4. Módulo Base del 1er Parcial — Clasificador Supervisado de Reseñas NLP

El servicio de clasificación supervisada (`negativo`, `neutro`, `positivo`) utilizado por el agente en `clasificar_resena` y `analizar_resenas_alojamiento` se encuentra en este mismo repositorio:

| Capa | Qué incluye | Ubicación |
| :--- | :--- | :--- |
| **1. Datos y EDA** | 3.230 reseñas de alojamientos en Bolivia (`negativo`, `neutro`, `positivo`). | `data/raw/`, `src/data/` |
| **2. Pipeline de NLP** | Normalización, preservación de negaciones, Stemming vs Lematización y TF-IDF. | `src/nlp/` |
| **3. Modelos de ML** | Naive Bayes Multinomial y Regresión Logística con CV 5-Folds (`F1 Macro: 0.9203`). | `src/models/` |
| **4. Pipeline Reproducible** | Entrenamiento en un comando (`python -m src.pipeline` → `artifacts/model.joblib`). | `src/pipeline.py` |
| **5. API y Demo Web** | FastAPI (`/api/predict`, `/api/batch`, `/api/metrics`, `/api/health`) en `:8000`. | `api/`, `frontend/` |

```bash
pip install -r requirements.txt
python -m src.pipeline
uvicorn api.main:app --port 8000 --reload
```
