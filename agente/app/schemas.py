"""Contratos Pydantic para el Agente IA, RBAC, HITL, Reportes PDF, Estado Activo y Trazas."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class HistorialMensaje(BaseModel):
    remitente: Literal["USUARIO", "COPILOTO"]
    texto: str


class ConfirmacionItem(BaseModel):
    id: str
    titulo: str
    subtitulo: Optional[str] = None
    imagenUrl: Optional[str] = None
    seleccionado: bool = True


class ConfirmacionPendiente(BaseModel):
    tipoAccion: str
    modoTarjeta: Literal["CONFIRMACION_SIMPLE", "FORMULARIO_ALOJAMIENTO", "CHECKLIST"] = "CONFIRMACION_SIMPLE"
    titulo: str
    detalle: str
    datos: dict[str, Any] = Field(default_factory=dict)
    items: list[ConfirmacionItem] = Field(default_factory=list)


class ReporteGenerado(BaseModel):
    titulo: str
    resumen: str
    nombreArchivo: str
    filename: Optional[str] = None
    pdfBase64: str
    rutaReportes: Optional[str] = None
    totalRegistros: int = 0


class ChatRequest(BaseModel):
    mensaje: str = Field(..., min_length=1, max_length=4000)
    rol: Literal["CLIENTE", "ANFITRION", "ADMINISTRADOR"] = "CLIENTE"
    rutaActual: str = "/"
    userId: Optional[str] = None
    usuarioId: Optional[str] = None
    token: Optional[str] = None
    imagenDataUrl: Optional[str] = None
    tienePortadaAdjunta: bool = False
    nombrePortadaAdjunta: Optional[str] = None
    historial: list[HistorialMensaje] = Field(default_factory=list)
    draftState: dict[str, Any] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    requestId: str
    mensaje: str
    accion: Literal[
        "RESPUESTA",
        "CONFIRMAR",
        "REPORTE_PDF",
        "SOLICITAR_DATOS",
        "FUERA_DE_ALCANCE",
        "ERROR",
    ] = "RESPUESTA"
    rutaSeleccionada: str
    toolsEjecutadas: list[str] = Field(default_factory=list)
    confirmacionPendiente: Optional[ConfirmacionPendiente] = None
    reporteGenerado: Optional[ReporteGenerado] = None
    draftState: dict[str, Any] = Field(default_factory=dict)


class ConfirmarRequest(BaseModel):
    tipoAccion: str
    datos: dict[str, Any] = Field(default_factory=dict)
    idsSeleccionados: list[str] = Field(default_factory=list)
    confirmado: bool = True
    userId: Optional[str] = None
    rol: Literal["CLIENTE", "ANFITRION", "ADMINISTRADOR"] = "CLIENTE"
    token: Optional[str] = None
    imagenDataUrl: Optional[str] = None


class ConfirmarResponse(BaseModel):
    requestId: str
    ok: bool
    mensaje: str
    resultado: dict[str, Any] = Field(default_factory=dict)


class TraceEntry(BaseModel):
    requestId: str
    timestamp: str
    mensajeUsuario: str
    rol: str
    rutaSeleccionada: str
    toolsEjecutadas: list[str] = Field(default_factory=list)
    argumentos: list[dict[str, Any]] = Field(default_factory=list)
    resultadoTool: list[Any] = Field(default_factory=list)
    error: Optional[str] = None
    respuestaFinal: str
