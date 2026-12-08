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
        monkeypatch.setattr(settings, "LOG_TRACES_PATH", trazas_file)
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
