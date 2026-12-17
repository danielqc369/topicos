"""Registro de brechas de herramientas (Tool Gaps) y agrupación no supervisada TF-IDF."""

import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from app.config import settings

_STOPWORDS = {
    "de", "la", "el", "en", "y", "a", "los", "las", "un", "una", "que", "por", "para",
    "con", "mi", "mis", "su", "sus", "ese", "esa", "del", "al", "lo", "como", "quiero",
    "puedo", "haz", "pon", "ponla", "dame", "dime", "hola", "ok",
}


def registrar_gap(
    request_id: str,
    mensaje_usuario: str,
    rol: str,
    rama: str,
    motivo: str,
    accion_faltante: str | None = None,
    entidad: str | None = None,
) -> None:
    """Guarda en logs/tool_gaps.jsonl una solicitud que falló o no tuvo tool suficiente."""
    path = settings.LOG_GAPS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "requestId": request_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mensajeUsuario": mensaje_usuario,
        "rol": rol,
        "rama": rama,
        "motivo": motivo,
        "accionFaltante": accion_faltante,
        "entidad": entidad,
    }
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def leer_gaps(limit: int = 100) -> list[dict[str, Any]]:
    path = settings.LOG_GAPS_PATH
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    items: list[dict[str, Any]] = []
    for line in lines[-limit:]:
        if not line.strip():
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return items


def _tokenizar(texto: str) -> list[str]:
    tokens = re.findall(r"[a-záéíóúñ0-9]+", (texto or "").lower())
    return [t for t in tokens if len(t) > 2 and t not in _STOPWORDS]


def _similitud_coseno(v1: dict[str, float], v2: dict[str, float]) -> float:
    if not v1 or not v2:
        return 0.0
    comun = set(v1.keys()) & set(v2.keys())
    dot = sum(v1[k] * v2[k] for k in comun)
    n1 = math.sqrt(sum(val * val for val in v1.values()))
    n2 = math.sqrt(sum(val * val for val in v2.values()))
    return dot / (n1 * n2) if (n1 > 0 and n2 > 0) else 0.0


def agrupar_gaps_no_supervisado(limit: int = 100, umbral_similitud: float = 0.25) -> list[dict[str, Any]]:
    """Clustering no supervisado (TF-IDF + similitud coseno) sobre brechas/errores del agente."""
    gaps = leer_gaps(limit)
    if not gaps:
        return []

    docs = [_tokenizar(f"{g.get('mensajeUsuario', '')} {g.get('accionFaltante', '')} {g.get('entidad', '')}") for g in gaps]
    df: Counter[str] = Counter()
    for d in docs:
        for t in set(d):
            df[t] += 1

    n_docs = len(docs)
    vectores: list[dict[str, float]] = []
    for d in docs:
        tf = Counter(d)
        vec = {t: (cnt / max(1, len(d))) * (math.log((n_docs + 1) / (df[t] + 1)) + 1.0) for t, cnt in tf.items()}
        vectores.append(vec)

    clusters: list[dict[str, Any]] = []
    for idx, gap in enumerate(gaps):
        vec = vectores[idx]
        asignado = False
        for c in clusters:
            if _similitud_coseno(vec, c["centroide"]) >= umbral_similitud:
                c["gaps"].append(gap)
                c["tokens"].update(docs[idx])
                asignado = True
                break
        if not asignado:
            clusters.append({
                "centroide": vec,
                "tokens": Counter(docs[idx]),
                "gaps": [gap],
            })

    resultado: list[dict[str, Any]] = []
    for i, c in enumerate(sorted(clusters, key=lambda x: len(x["gaps"]), reverse=True), start=1):
        top_terms = [t for t, _ in c["tokens"].most_common(4)]
        resultado.append({
            "clusterId": i,
            "temaDetectado": ", ".join(top_terms) if top_terms else "general",
            "frecuencia": len(c["gaps"]),
            "roles": sorted({str(g.get("rol", "CLIENTE")) for g in c["gaps"]}),
            "ejemplos": [g.get("mensajeUsuario") for g in c["gaps"][:4]],
            "accionesSugeridas": sorted({str(g.get("accionFaltante")) for g in c["gaps"] if g.get("accionFaltante")}),
        })
    return resultado
