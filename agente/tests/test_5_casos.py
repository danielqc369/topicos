"""Pruebas reproducibles de los 5 casos obligatorios de parcial2.pdf para el Agente IA."""

import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

try:
    import pytest
except ImportError:  # pragma: no cover
    pytest = None  # type: ignore

AGENTE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AGENTE_ROOT))

from app.config import settings
from app.main import app


if pytest is not None:
    @pytest.fixture(autouse=True)
    def preparar_entorno_test(tmp_path, monkeypatch):
        """Aísla el archivo de trazas y configura una clave ficticia para pruebas determinísticas."""
        trazas_file = tmp_path / "trazas_test.jsonl"
        gaps_file = tmp_path / "tool_gaps_test.jsonl"
        monkeypatch.setattr(settings, "LOG_TRACES_PATH", trazas_file)
        monkeypatch.setattr(settings, "LOG_GAPS_PATH", gaps_file)
        monkeypatch.setattr(settings, "GROQ_API_KEY", "gsk_test_reproducible_key")
        yield trazas_file


def _groq_tool_call(call_id: str, name: str, arguments: dict) -> dict:
    return {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": call_id,
                            "type": "function",
                            "function": {
                                "name": name,
                                "arguments": json.dumps(arguments, ensure_ascii=False),
                            },
                        }
                    ],
                }
            }
        ]
    }


def _groq_text(content: str) -> dict:
    return {"choices": [{"message": {"role": "assistant", "content": content}}]}


def _mock_async_client_class(post_fn):
    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.post = AsyncMock(side_effect=post_fn)
    return MagicMock(return_value=mock_client)


async def _post_asgi(path: str, payload: dict) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        return await client.post(path, json=payload)


def test_caso_1_clasificador_primer_parcial(preparar_entorno_test):
    """Caso 1: Solicitud válida que usa en tiempo real el clasificador de reseñas del 1er parcial."""

    async def fake_post_clasificador(url, payload):
        return {
            "sentimiento": "positivo",
            "probabilidad": 0.94,
            "distribucion_probabilidades": {"positivo": 0.94, "neutro": 0.04, "negativo": 0.02},
            "modelo": "Regresión Logística",
            "latencia_ms": 4.2,
        }

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_1",
                "clasificar_resena",
                {"texto": "La atención fue excelente y la habitación muy limpia"},
            ),
            _groq_text(
                "La reseña se clasificó como **positivo** (94% de probabilidad) usando Regresión Logística."
            ),
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._post_json", fake_post_clasificador),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": 'Clasifica esta reseña: "La atención fue excelente y la habitación muy limpia"',
                    "rol": "ANFITRION",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["rutaSeleccionada"] == "ANALISIS_RESENAS"
    assert data["toolsEjecutadas"] == ["clasificar_resena"]
    assert data["accion"] == "RESPUESTA"
    assert "positivo" in data["mensaje"].lower()

    trazas = preparar_entorno_test.read_text(encoding="utf-8").strip().splitlines()
    assert len(trazas) >= 1
    traza = json.loads(trazas[-1])
    assert traza["rutaSeleccionada"] == "ANALISIS_RESENAS"
    assert traza["toolsEjecutadas"] == ["clasificar_resena"]
    assert traza["error"] is None


def test_caso_2_hitl_y_estado_persistente_multiturno(preparar_entorno_test):
    """Caso 2: Ruta de moderación HITL con estado persistente entre turnos y short-circuit."""
    groq_turno_1 = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_h1",
                "preparar_moderacion_resena_hitl",
                {"resena_id": "R-105", "accion": "OCULTAR_RESENA"},
            ),
            _groq_text("Por favor indícame el motivo por el cual deseas ocultar la reseña R-105."),
        ]
    )
    with patch("app.harness._llamar_groq", groq_turno_1):
        r1 = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {"mensaje": "Oculta la reseña R-105", "rol": "ADMINISTRADOR"},
            )
        )

    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["rutaSeleccionada"] == "MODERACION_RESENAS_HITL"
    assert d1["accion"] == "SOLICITAR_DATOS"
    assert d1["draftState"]["resena_id"] == "R-105"

    # Turno 2: solo pasa el motivo; el sistema fusiona ESTADO_ACTIVO y dispara short-circuit HITL
    groq_turno_2 = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_h2",
                "preparar_moderacion_resena_hitl",
                {"motivo": "Contiene lenguaje ofensivo"},
            ),
        ]
    )
    with patch("app.harness._llamar_groq", groq_turno_2):
        r2 = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "El motivo es que contiene lenguaje ofensivo",
                    "rol": "ADMINISTRADOR",
                    "draftState": d1["draftState"],
                },
            )
        )

    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["accion"] == "CONFIRMAR"
    assert d2["confirmacionPendiente"] is not None
    assert d2["confirmacionPendiente"]["tipoAccion"] == "OCULTAR_RESENA"
    assert d2["confirmacionPendiente"]["datos"]["resena_id"] == "R-105"
    assert groq_turno_2.await_count == 1  # Short-circuit: sin segunda llamada al LLM

    # Confirmar ejecución humana
    r_conf = asyncio.run(
        _post_asgi(
            "/api/copiloto/confirmar",
            {
                "tipoAccion": d2["confirmacionPendiente"]["tipoAccion"],
                "datos": d2["confirmacionPendiente"]["datos"],
                "idsSeleccionados": ["R-105"],
                "confirmado": True,
            },
        )
    )
    assert r_conf.status_code == 200
    assert r_conf.json()["ok"] is True


def test_caso_3_solicitud_incompleta(preparar_entorno_test):
    """Caso 3: Solicitud incompleta exige pedir la información faltante sin inventar resultados."""
    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call("call_inc", "clasificar_resena", {"texto": ""}),
            _groq_text("Por favor escribe el texto de la reseña que deseas analizar."),
        ]
    )

    with patch("app.harness._llamar_groq", groq_mock):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {"mensaje": "Analiza esta reseña por favor", "rol": "CLIENTE"},
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["accion"] == "SOLICITAR_DATOS"
    assert "texto" in data["mensaje"].lower() or "reseña" in data["mensaje"].lower()


def test_caso_4_fuera_de_alcance(preparar_entorno_test):
    """Caso 4: Solicitud fuera del alcance del agente."""
    resp = asyncio.run(
        _post_asgi(
            "/api/copiloto/chat",
            {"mensaje": "Dame una receta de salteñas y el clima de hoy", "rol": "CLIENTE"},
        )
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["rutaSeleccionada"] == "FUERA_DE_ALCANCE"
    assert data["accion"] == "FUERA_DE_ALCANCE"
    assert data["toolsEjecutadas"] == []


def test_caso_5_fallo_servicio_prediccion(preparar_entorno_test):
    """Caso 5: Fallo del servicio de predicción devuelve respuesta clara y registra error en el log."""

    async def fake_post_error(url, payload):
        raise httpx.ConnectError("Connection refused", request=httpx.Request("POST", url))

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_err",
                "clasificar_resena",
                {"texto": "El cuarto estaba frío y sin agua caliente"},
            ),
            _groq_text(
                "En este momento el servicio de clasificación de reseñas no está disponible. Intenta más tarde."
            ),
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._post_json", fake_post_error),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": 'Clasifica la reseña: "El cuarto estaba frío y sin agua caliente"',
                    "rol": "ANFITRION",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["accion"] == "ERROR"
    assert "no está disponible" in data["mensaje"].lower()

    trazas = preparar_entorno_test.read_text(encoding="utf-8").strip().splitlines()
    traza = json.loads(trazas[-1])
    assert traza["error"] is not None
    assert "No se pudo conectar" in traza["error"]


def test_caso_6_lote_casas_mantenimiento_hitl(preparar_entorno_test):
    """Flujo Anfitrión: cambiar propiedades tipo CASA a SUSPENDIDO con checklist HITL."""

    async def fake_get_json(url, token=None):
        return [
            {"idAlojamiento": "a-1", "titulo": "Casa Las Palmas", "tipoPropiedad": "CASA", "estadoPublicacion": "PUBLICADO"},
            {"idAlojamiento": "a-2", "titulo": "Hotel Central", "tipoPropiedad": "HOTEL", "estadoPublicacion": "PUBLICADO"},
        ]

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_lote",
                "cambiar_estado_alojamientos_lote_hitl",
                {"tipoPropiedad": "CASA", "estadoDestino": "SUSPENDIDO"},
            )
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._get_json", fake_get_json),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "Cambia mis propiedades tipo casa a en mantenimiento",
                    "rol": "ANFITRION",
                    "userId": "anf-123",
                    "token": "jwt-demo",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["rutaSeleccionada"] == "GESTION_ALOJAMIENTOS"
    assert data["accion"] == "CONFIRMAR"
    assert data["confirmacionPendiente"]["modoTarjeta"] == "CHECKLIST"
    assert len(data["confirmacionPendiente"]["items"]) == 1
    assert data["confirmacionPendiente"]["items"][0]["id"] == "a-1"


def test_caso_7_generar_reporte_pdf(preparar_entorno_test):
    """Flujo Reporte PDF: genera PDF real en base64 con short-circuit."""

    async def fake_get_json(url, token=None):
        return [
            {"idAlojamiento": "a-1", "titulo": "Casa Las Palmas", "tipoPropiedad": "CASA", "ciudad": "Santa Cruz", "estadoPublicacion": "PUBLICADO", "precioBaseNoche": 250}
        ]

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call("call_pdf", "generar_reporte_pdf", {"tipoReporte": "ALOJAMIENTOS"})
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._get_json", fake_get_json),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "Genera un reporte PDF de alojamientos",
                    "rol": "ADMINISTRADOR",
                    "userId": "adm-1",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["rutaSeleccionada"] == "REPORTES_PDF"
    assert data["accion"] == "REPORTE_PDF"
    assert data["reporteGenerado"] is not None
    assert len(data["reporteGenerado"]["pdfBase64"]) > 100
    assert groq_mock.await_count == 1  # Short-circuit sin segunda llamada al LLM


def test_caso_8_formulario_crear_alojamiento_hitl(preparar_entorno_test):
    """Flujo Anfitrión: crear alojamiento abre formulario editable HITL."""
    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_form",
                "proponer_crear_editar_alojamiento_hitl",
                {"titulo": "Cabaña Samaipata", "tipoPropiedad": "CASA", "ciudad": "Samaipata", "precioBaseNoche": 320},
            )
        ]
    )

    with patch("app.harness._llamar_groq", groq_mock):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "Crea un alojamiento llamado Cabaña Samaipata en Samaipata a 320 BOB",
                    "rol": "ANFITRION",
                    "userId": "anf-123",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["accion"] == "CONFIRMAR"
    assert data["confirmacionPendiente"]["modoTarjeta"] == "FORMULARIO_ALOJAMIENTO"
    assert data["confirmacionPendiente"]["datos"]["titulo"] == "Cabaña Samaipata"


def test_caso_9_ajuste_precio_lote_hitl(preparar_entorno_test):
    """Flujo Anfitrión: aumentar 5% a casas de Santa Cruz con checklist seleccionable HITL."""

    async def fake_get_json(url, token=None):
        return [
            {"idAlojamiento": "c-1", "titulo": "Casa Cabaña", "tipoPropiedad": "CASA", "ciudad": "Santa Cruz", "departamento": "Santa Cruz", "precioBaseNoche": 250},
            {"idAlojamiento": "c-2", "titulo": "Hotel Central", "tipoPropiedad": "HOTEL", "ciudad": "Santa Cruz", "departamento": "Santa Cruz", "precioBaseNoche": 400},
            {"idAlojamiento": "c-3", "titulo": "Casa Sopocachi", "tipoPropiedad": "CASA", "ciudad": "La Paz", "departamento": "La Paz", "precioBaseNoche": 300},
        ]

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_pct",
                "proponer_ajuste_precio_lote_hitl",
                {"departamento": "Santa Cruz", "tipoPropiedad": "CASA", "porcentaje": 5},
            )
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._get_json", fake_get_json),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "A mis casas de Santa Cruz auméntales 5% de precio por noche",
                    "rol": "ANFITRION",
                    "userId": "anf-123",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["accion"] == "CONFIRMAR"
    assert data["confirmacionPendiente"]["tipoAccion"] == "AJUSTAR_PRECIO_LOTE"
    assert len(data["confirmacionPendiente"]["items"]) == 1
    assert data["confirmacionPendiente"]["items"][0]["id"] == "c-1"
    assert "262.50" in data["confirmacionPendiente"]["items"][0]["subtitulo"]


def test_caso_10_ranking_resenas_mis_propiedades(preparar_entorno_test):
    """Flujo Anfitrión: saber cuál de sus propiedades tiene más comentarios negativos."""

    async def fake_get_json(url, token=None):
        if "/anfitrion/" in url:
            return [
                {"idAlojamiento": "p-1", "titulo": "Casa Norte", "ciudad": "La Paz", "tipoPropiedad": "CASA"},
                {"idAlojamiento": "p-2", "titulo": "Casa Sur", "ciudad": "Santa Cruz", "tipoPropiedad": "CASA"},
            ]
        if "/p-1/" in url:
            return [{"comentario": "Todo limpio", "sentimientoNlp": "POSITIVO", "puntuacionGeneral": 5}]
        if "/p-2/" in url:
            return [
                {"comentario": "Mala atención", "sentimientoNlp": "NEGATIVO", "puntuacionGeneral": 2},
                {"comentario": "Habitación sucia", "sentimientoNlp": "NEGATIVO", "puntuacionGeneral": 1},
            ]
        return []

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call("call_rank", "analizar_resenas_mis_propiedades", {"orden": "MAS_NEGATIVAS"}),
            _groq_text("Tu propiedad con más comentarios negativos es Casa Sur (2 negativas)."),
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._get_json", fake_get_json),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "¿Cuál de mis propiedades tiene más comentarios negativos?",
                    "rol": "ANFITRION",
                    "userId": "anf-123",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["rutaSeleccionada"] == "ANALISIS_RESENAS"
    assert data["toolsEjecutadas"] == ["analizar_resenas_mis_propiedades"]
    assert "casa sur" in data["mensaje"].lower()


def test_caso_11_rbac_cliente_no_recibe_tools_admin():
    """RBAC estricto: un CLIENTE nunca recibe tools de ADMINISTRADOR ni ANFITRION."""
    from app.tool_registry import obtener_tools_por_rama

    tools_admin_para_cliente = obtener_tools_por_rama("GESTION_USUARIOS", "CLIENTE")
    nombres_admin_cliente = [t["function"]["name"] for t in tools_admin_para_cliente]
    assert "consultar_usuarios" not in nombres_admin_cliente
    assert "gestionar_usuario_hitl" not in nombres_admin_cliente
    assert "consultar_metricas_plataforma" not in nombres_admin_cliente
    assert "editar_perfil_hitl" in nombres_admin_cliente
    tools_gestion_para_cliente = obtener_tools_por_rama("GESTION_ALOJAMIENTOS", "CLIENTE")
    nombres = [t["function"]["name"] for t in tools_gestion_para_cliente]
    assert "proponer_ajuste_precio_lote_hitl" not in nombres
    assert "cambiar_estado_alojamientos_lote_hitl" not in nombres


def test_caso_12_normalizacion_cotoca_santa_cruz_y_precio_unidades(preparar_entorno_test):
    """Cotoca se normaliza a Santa Cruz, modalidad HOTEL_HOSTAL a HOTEL y precio desde unidades."""

    async def fake_get_json(url, token=None):
        return [
            {
                "idAlojamiento": "aloj-cotoca-1",
                "titulo": "Casa Colonial",
                "ciudad": "Cotoca",
                "departamento": "Santa Cruz",
                "modalidad": "HOTEL_HOSTAL",
                "estadoPublicacion": "PUBLICADO",
                "unidades": [{"idUnidad": "u1", "nombre": "Suite", "precioNoche": 280.0}],
            }
        ]

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_buscar",
                "buscar_alojamientos",
                {"tipoPropiedad": "HOTEL", "departamento": "Santa Cruz", "soloMios": True, "agruparPorDepartamento": True},
            ),
            _groq_text("Tienes 1 hotel en Santa Cruz: Casa Colonial (Cotoca), desde 280 BOB."),
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._get_json", fake_get_json),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "¿Cuántas casas u hoteles tengo en cada departamento?",
                    "rol": "ANFITRION",
                    "userId": "anf-123",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["toolsEjecutadas"] == ["buscar_alojamientos"]
    assert "santa cruz" in data["mensaje"].lower()


def test_caso_13_arbol_4_tipos_y_expansion_dinamica(preparar_entorno_test):
    """El árbol distingue los 4 tipos, los 3 roles y expande tools dinámicamente vía solicitar_mas_tools."""
    from app.tool_registry import ARBOL_TOOLS_POR_TIPO, TOOLS_POR_ROL, expandir_tools_desde_arbol

    assert set(ARBOL_TOOLS_POR_TIPO.keys()) == {"READ_ONLY", "HITL", "EXPORTACION", "IMPORTACION"}
    assert "consultar_usuarios" in TOOLS_POR_ROL["ADMINISTRADOR"]
    assert "consultar_usuarios" not in TOOLS_POR_ROL["ANFITRION"]
    assert "exportar_datos_csv" in TOOLS_POR_ROL["ANFITRION"]
    assert "exportar_datos_csv" not in TOOLS_POR_ROL["CLIENTE"]

    inicial = [{"type": "function", "function": {"name": "buscar_alojamientos"}}]
    expandidas, agregadas = expandir_tools_desde_arbol("EXPORTACION", None, "ANFITRION", inicial)
    assert "generar_reporte_pdf" in agregadas
    assert "exportar_datos_csv" in agregadas
    assert len(expandidas) >= 3


def test_caso_14_actualizar_horarios_lote_hitl(preparar_entorno_test):
    """Actualización en lote de horarioEntrada y horarioSalida en Santa Cruz con checklist HITL."""

    async def fake_get_json(url, token=None):
        return [
            {
                "idAlojamiento": "scz-1",
                "titulo": "Casa Colonial",
                "ciudad": "Cotoca",
                "departamento": "Santa Cruz",
                "modalidad": "HOTEL_HOSTAL",
                "estadoPublicacion": "PUBLICADO",
            }
        ]

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_sched",
                "actualizar_propiedades_lote_hitl",
                {"departamento": "Santa Cruz", "horarioEntrada": "08:00", "horarioSalida": "22:00"},
            )
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._get_json", fake_get_json),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "a todas mis propiedades de Santa Cruz la hora de check in que sea de 8am y de checkout 10pm",
                    "rol": "ANFITRION",
                    "userId": "anf-123",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["accion"] == "CONFIRMAR"
    assert data["confirmacionPendiente"]["tipoAccion"] == "ACTUALIZAR_PROPIEDADES_LOTE"
    assert data["confirmacionPendiente"]["modoTarjeta"] == "CHECKLIST"
    assert len(data["confirmacionPendiente"]["items"]) == 1


def test_caso_15_foto_precargada_homonimos_checklist(preparar_entorno_test):
    """Foto precargada + 2 propiedades llamadas igual -> checklist HITL para elegir cuál."""

    async def fake_get_json(url, token=None):
        return [
            {"idAlojamiento": "cb-1", "titulo": "Casa Bonita", "ciudad": "Cotoca", "departamento": "Santa Cruz", "modalidad": "CASA_DEPARTAMENTO"},
            {"idAlojamiento": "cb-2", "titulo": "Casa Bonita", "ciudad": "Warnes", "departamento": "Santa Cruz", "modalidad": "HOTEL_HOSTAL"},
        ]

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_foto",
                "actualizar_foto_alojamiento_hitl",
                {"destino": "ALOJAMIENTO", "titulo": "Casa Bonita", "departamento": "Santa Cruz"},
            )
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._get_json", fake_get_json),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "esta foto ponla en mi propiedad de Santa Cruz llamada Casa Bonita",
                    "rol": "ANFITRION",
                    "userId": "anf-123",
                    "imagenDataUrl": "data:image/png;base64,AAAA",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["accion"] == "CONFIRMAR"
    assert data["confirmacionPendiente"]["tipoAccion"] == "ACTUALIZAR_FOTO_LOTE"
    assert data["confirmacionPendiente"]["modoTarjeta"] == "CHECKLIST"
    assert len(data["confirmacionPendiente"]["items"]) == 2


def test_caso_16_foto_hotel_y_habitaciones_y_confirmacion_real(preparar_entorno_test):
    """Sin nombre exacto: lista portada del hotel + habitaciones en checklist y sube la foto al confirmar."""

    async def fake_get_json(url, token=None):
        if "/unidades/" in url:
            return {"idUnidad": "hab-1", "nombre": "Suite 101", "precioNoche": 450, "fotografias": []}
        return [
            {
                "idAlojamiento": "scz-hotel-1",
                "titulo": "Casa Colonial",
                "ciudad": "Cotoca",
                "departamento": "Santa Cruz",
                "modalidad": "HOTEL_HOSTAL",
                "fotografias": [],
                "unidades": [{"idUnidad": "hab-1", "nombre": "Suite 101", "precioNoche": 450, "fotografias": []}],
            }
        ]

    llamadas_req = []

    async def fake_request_json(method, url, payload=None, token=None):
        llamadas_req.append((method, url, payload))
        return {"ok": True}

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_foto_hotel",
                "actualizar_foto_alojamiento_hitl",
                {
                    "destino": "ALOJAMIENTO",
                    "tipoPropiedad": "HOTEL",
                    "departamento": "Santa Cruz",
                    "imagenUrl": "https://ejemplo.com/hotel.jpg",
                },
            )
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._get_json", fake_get_json),
        patch("app.tools_executor._request_json", fake_request_json),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "a mi hotel de santa cruz pon esta foto https://ejemplo.com/hotel.jpg",
                    "rol": "ANFITRION",
                    "userId": "anf-123",
                },
            )
        )
        assert resp.status_code == 200
        data = resp.json()
        items = data["confirmacionPendiente"]["items"]
        assert any(i["id"] == "aloj:scz-hotel-1" for i in items)
        assert any(i["id"] == "unidad:hab-1" for i in items)

        resp_conf = asyncio.run(
            _post_asgi(
                "/api/copiloto/confirmar",
                {
                    "tipoAccion": "ACTUALIZAR_FOTO_LOTE",
                    "datos": data["confirmacionPendiente"]["datos"],
                    "idsSeleccionados": ["aloj:scz-hotel-1", "unidad:hab-1"],
                    "confirmado": True,
                    "rol": "ANFITRION",
                    "userId": "anf-123",
                },
            )
        )
        assert resp_conf.status_code == 200
        assert resp_conf.json()["resultado"]["ok"] is True
        assert any(m == "POST" and "/alojamientos/scz-hotel-1/fotografias" in u for m, u, _ in llamadas_req)
        assert any(m == "PUT" and "/unidades/hab-1" in u for m, u, _ in llamadas_req)


def test_caso_17_propiedades_publicadas_y_mismatch_casa_vs_hotel(preparar_entorno_test):
    """'cuantas propiedades tengo publicadas' no cae en FUERA_DE_ALCANCE y mismatch CASA/HOTEL informa propiedades disponibles."""
    from app.router_ramas import clasificar_rama

    assert clasificar_rama("cuantas propiedades tengo publicadas") == "GESTION_ALOJAMIENTOS"

    async def fake_get_json(url, token=None):
        return [
            {
                "idAlojamiento": "scz-1",
                "titulo": "Casa Colonial",
                "ciudad": "Cotoca",
                "departamento": "Santa Cruz",
                "modalidad": "HOTEL_HOSTAL",
                "estadoPublicacion": "PUBLICADO",
                "unidades": [{"idUnidad": "u1", "precioNoche": 450}],
            }
        ]

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_aj",
                "proponer_ajuste_precio_lote_hitl",
                {"departamento": "Santa Cruz", "tipoPropiedad": "CASA", "porcentaje": 5},
            ),
            _groq_text("No tienes propiedades de tipo CASA en Santa Cruz; tu propiedad allí es un HOTEL (Casa Colonial)."),
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._get_json", fake_get_json),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "A mis casas de Santa Cruz auméntales 5% de precio por noche",
                    "rol": "ANFITRION",
                    "userId": "anf-123",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["accion"] == "RESPUESTA"
    assert "hotel" in data["mensaje"].lower()


def test_caso_18_tiene_portada_adjunta_sin_base64_fuerza_hitl(preparar_entorno_test):
    """Flujo FICCT: /chat recibe solo tienePortadaAdjunta=True (sin base64), guarda en draftState, fuerza tool y devuelve HITL."""

    async def fake_get_json(url, token=None):
        return [
            {
                "idAlojamiento": "scz-1",
                "titulo": "Casa Colonial",
                "ciudad": "Cotoca",
                "departamento": "Santa Cruz",
                "modalidad": "HOTEL_HOSTAL",
                "fotografias": [],
                "unidades": [],
            }
        ]

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_adj",
                "actualizar_foto_alojamiento_hitl",
                {"destino": "ALOJAMIENTO", "departamento": "Santa Cruz"},
            )
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._get_json", fake_get_json),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "ponle esta portada a mi hotel de Santa Cruz",
                    "rol": "ANFITRION",
                    "userId": "anf-123",
                    "tienePortadaAdjunta": True,
                    "nombrePortadaAdjunta": "fachada_hotel.jpg",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["accion"] == "CONFIRMAR"
    assert data["draftState"]["tienePortadaAdjunta"] is True
    assert data["draftState"]["nombrePortadaAdjunta"] == "fachada_hotel.jpg"
    assert data["confirmacionPendiente"]["tipoAccion"] == "ACTUALIZAR_FOTO_LOTE"
    assert "imagenDataUrl" not in data["confirmacionPendiente"]["datos"]
    # Verificar que se forzó tool_choice="required"
    assert groq_mock.call_args.kwargs.get("tool_choice") == "required"


def test_caso_19_foto_habitacion_suite_en_hoteles_rizor_sur_y_norte(preparar_entorno_test):
    """2 hoteles homónimos ('Rizor del Sur' y 'Rizor del Norte') con 'Suite Presidencial' -> checklist exacto de habitaciones."""

    async def fake_get_json(url, token=None):
        return [
            {
                "idAlojamiento": "rizor-sur",
                "titulo": "Hotel Rizor del Sur",
                "ciudad": "Cotoca",
                "departamento": "Santa Cruz",
                "modalidad": "HOTEL_HOSTAL",
                "unidades": [
                    {"idUnidad": "u-sur-suite", "nombre": "Suite Presidencial", "precioNoche": 600, "fotografias": []},
                    {"idUnidad": "u-sur-est", "nombre": "Habitación Estándar", "precioNoche": 250, "fotografias": []},
                ],
            },
            {
                "idAlojamiento": "rizor-norte",
                "titulo": "Hotel Rizor del Norte",
                "ciudad": "Cotoca",
                "departamento": "Santa Cruz",
                "modalidad": "HOTEL_HOSTAL",
                "unidades": [
                    {"idUnidad": "u-norte-suite", "nombre": "Suite Presidencial", "precioNoche": 650, "fotografias": []},
                ],
            },
        ]

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_rizor",
                "actualizar_foto_alojamiento_hitl",
                {
                    "destino": "HABITACION",
                    "titulo": "Rizor",
                    "ciudad": "Cotoca",
                    "nombreHabitacion": "Suite Presidencial",
                },
            )
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._get_json", fake_get_json),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "agregala en la habitacion suite presidencial de mi hotel Rizor que esta en Cotoca",
                    "rol": "ANFITRION",
                    "userId": "anf-123",
                    "tienePortadaAdjunta": True,
                    "nombrePortadaAdjunta": "suite.jpg",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["accion"] == "CONFIRMAR"
    items = data["confirmacionPendiente"]["items"]
    assert len(items) == 2
    assert {i["id"] for i in items} == {"unidad:u-sur-suite", "unidad:u-norte-suite"}
    assert all(i["seleccionado"] is False for i in items)


def test_caso_20_buscar_habitaciones_y_moderar_lote_admin(preparar_entorno_test):
    """Verifica buscar_habitaciones_propiedades y moderar_alojamientos_lote_admin_hitl."""
    from app.config import settings as cfg

    assert cfg.MAX_ITERACIONES >= 6

    async def fake_get_json(url, token=None):
        return [
            {
                "idAlojamiento": "aloj-pend-1",
                "titulo": "Hotel Rizor del Sur",
                "ciudad": "Cotoca",
                "departamento": "Santa Cruz",
                "modalidad": "HOTEL_HOSTAL",
                "estadoPublicacion": "PENDIENTE",
                "unidades": [{"idUnidad": "u-1", "nombre": "Suite", "precioNoche": 500, "capacidadHuespedes": 4}],
            }
        ]

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call(
                "call_mod_lote",
                "moderar_alojamientos_lote_admin_hitl",
                {"estadoActual": "PENDIENTE", "departamento": "Santa Cruz", "accion": "ACEPTAR"},
            )
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._get_json", fake_get_json),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "Aprueba en lote los alojamientos pendientes de Santa Cruz",
                    "rol": "ADMINISTRADOR",
                    "userId": "adm-1",
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["accion"] == "CONFIRMAR"
    assert data["confirmacionPendiente"]["tipoAccion"] == "MODERAR_ALOJAMIENTOS_LOTE_ADMIN"
    assert len(data["confirmacionPendiente"]["items"]) == 1


def test_caso_21_gap_tracker_y_clustering_no_supervisado(preparar_entorno_test):
    """Registra brechas de tools (tool_gaps) y las agrupa de forma no supervisada vía TF-IDF."""
    from app.gap_tracker import agrupar_gaps_no_supervisado, registrar_gap

    registrar_gap("req1", "crea un cupon de descuento 20%", "ANFITRION", "GESTION_ALOJAMIENTOS", "FALTA_TOOL", "CREAR_CUPON", "CUPONES")
    registrar_gap("req2", "quiero generar cupones de descuento para clientes", "ANFITRION", "GESTION_ALOJAMIENTOS", "FALTA_TOOL", "CREAR_CUPON", "CUPONES")
    registrar_gap("req3", "exporta liquidaciones en excel xlsx", "ADMINISTRADOR", "REPORTES_PDF", "FALTA_TOOL", "EXPORTAR_XLSX", "FINANZAS")

    clusters = agrupar_gaps_no_supervisado()
    assert len(clusters) >= 2
    assert clusters[0]["frecuencia"] == 2
    assert "CREAR_CUPON" in clusters[0]["accionesSugeridas"]


def test_caso_22_gestionar_fotos_existentes_principal_y_eliminar(preparar_entorno_test):
    """Permite poner la 4ta foto (o 'esa foto' en draftState) como portada principal y eliminar con miniatura HITL."""

    async def fake_get_json(url, token=None):
        if "/fotografias" in url:
            return [
                {"idFotografia": "f1", "url": "https://s3/1.jpg", "orden": 1},
                {"idFotografia": "f2", "url": "https://s3/2.jpg", "orden": 2},
                {"idFotografia": "f3", "url": "https://s3/3.jpg", "orden": 3},
                {"idFotografia": "f4", "url": "https://s3/4.jpg", "orden": 4},
            ]
        return [{"idAlojamiento": "scz-1", "titulo": "Casa Colonial", "ciudad": "Cotoca", "departamento": "Santa Cruz", "modalidad": "HOTEL_HOSTAL"}]

    groq_mock = AsyncMock(
        side_effect=[
            _groq_tool_call("call_prin", "gestionar_fotos_existentes_hitl", {"accion": "PONER_PRINCIPAL", "posicion": 4}),
        ]
    )

    with (
        patch("app.harness._llamar_groq", groq_mock),
        patch("app.tools_executor._get_json", fake_get_json),
    ):
        resp = asyncio.run(
            _post_asgi(
                "/api/copiloto/chat",
                {
                    "mensaje": "la 4foto de ese hotel, ponla como portada principal",
                    "rol": "ANFITRION",
                    "userId": "anf-123",
                    "draftState": {"ultimaPropiedadId": "scz-1", "ultimaPropiedadTitulo": "Casa Colonial"},
                },
            )
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["accion"] == "CONFIRMAR"
    assert data["confirmacionPendiente"]["tipoAccion"] == "PONER_PRINCIPAL_FOTO"
    items = data["confirmacionPendiente"]["items"]
    assert len(items) == 4
    assert items[3]["seleccionado"] is True
    assert items[3]["imagenUrl"] == "https://s3/4.jpg"


def test_caso_23_reporte_generativo_harness_sql(preparar_entorno_test):
    """El endpoint /api/copiloto/reporte-generativo traduce consultas específicas a SQL exacto."""
    mock_resp = MagicMock()
    mock_resp.is_success = True
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": '{"sql": "SELECT titulo, departamento, cantidadHabitaciones, precioBaseNoche FROM alojamientos WHERE tipoPropiedad = \'HOTEL\';"}'
                }
            }
        ]
    }

    from app.main import ReporteGenerativoRequest, generar_sql_reporte_harness

    with patch("app.main.httpx.AsyncClient", _mock_async_client_class(AsyncMock(return_value=mock_resp))):
        data = asyncio.run(
            generar_sql_reporte_harness(
                ReporteGenerativoRequest(
                    query="quiero ver mis propiedades de tipo hotel, solo nombre, departamento, cantidad de habitaciones y precio por noche",
                    schema_text="Tabla: alojamientos\nColumnas: titulo, departamento, tipoPropiedad, cantidadHabitaciones, precioBaseNoche",
                    role="ANFITRION",
                )
            )
        )

    assert data["status"] == "ok"
    assert "titulo, departamento, cantidadHabitaciones, precioBaseNoche" in data["sql"]
    assert "tipoPropiedad = 'HOTEL'" in data["sql"]


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        trazas_path = Path(tmp) / "trazas_test.jsonl"
        settings.LOG_TRACES_PATH = trazas_path
        settings.GROQ_API_KEY = "gsk_test_reproducible_key"
        casos = [
            test_caso_1_clasificador_primer_parcial,
            test_caso_2_hitl_y_estado_persistente_multiturno,
            test_caso_3_solicitud_incompleta,
            test_caso_4_fuera_de_alcance,
            test_caso_5_fallo_servicio_prediccion,
        ]
        for fn in casos:
            fn(trazas_path)
            print(f"[PASS] {fn.__name__}")
        print("\n5/5 casos reproducibles de parcial2.pdf verificados con éxito.")
