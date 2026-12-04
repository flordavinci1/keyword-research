"""Cliente mínimo para la API de DataForSEO (v3).

No depende de Streamlit: recibe las credenciales como parámetro y devuelve
estructuras simples (pandas / dict). Los errores se levantan como DataForSEOError
con un mensaje legible.

Precio de referencia (diciembre 2026, verificá en dataforseo.com/pricing):
- Labs (suggestions / overview): US$0.012 por consulta + US$0.00012 por resultado
"""

from __future__ import annotations

import requests
import pandas as pd

BASE_URL = "https://api.dataforseo.com/v3"

# Códigos de ubicación de Google (los mismos que usa Google Ads).
LOCATION_CODES = {
    "AR": 2032,
    "ES": 2724,
    "MX": 2484,
    "CL": 2152,
    "CO": 2170,
    "PE": 2604,
    "UY": 2858,
    "US": 2840,
    "BR": 2076,
}

INTENCIONES = {
    "informational": "📘 Informacional",
    "navigational": "🧭 Navegacional",
    "commercial": "🛒 Comercial (investigación)",
    "transactional": "💳 Transaccional",
}

MENSAJES_ERROR = {
    40100: "Credenciales de DataForSEO inválidas.",
    40200: "La cuenta de DataForSEO no tiene saldo suficiente.",
    40202: "Se alcanzó el límite de consultas de DataForSEO. Probá en un minuto.",
    40501: "DataForSEO no tiene datos para esa combinación de país e idioma.",
}


class DataForSEOError(Exception):
    pass


def _post(endpoint: str, task: dict, auth: tuple[str, str]) -> tuple[dict | None, float]:
    """Hace un POST live con una sola tarea. Devuelve (result[0] o None, costo USD)."""
    try:
        r = requests.post(f"{BASE_URL}/{endpoint}", json=[task], auth=auth, timeout=60)
    except requests.RequestException as e:
        raise DataForSEOError(f"No se pudo conectar con DataForSEO: {e}") from e

    if r.status_code == 401:
        raise DataForSEOError(MENSAJES_ERROR[40100])
    try:
        data = r.json()
    except ValueError as e:
        raise DataForSEOError(f"Respuesta inesperada de DataForSEO (HTTP {r.status_code}).") from e

    if data.get("status_code") != 20000:
        code = data.get("status_code")
        raise DataForSEOError(MENSAJES_ERROR.get(code, f"DataForSEO: {data.get('status_message')} ({code})"))

    tarea = (data.get("tasks") or [{}])[0]
    if tarea.get("status_code") != 20000:
        code = tarea.get("status_code")
        raise DataForSEOError(MENSAJES_ERROR.get(code, f"DataForSEO: {tarea.get('status_message')} ({code})"))

    result = tarea.get("result") or []
    return (result[0] if result else None), float(tarea.get("cost") or 0)


def _ubicacion(task: dict, region: str, language: str, requiere_ubicacion: bool = False) -> dict:
    if region in LOCATION_CODES:
        task["location_code"] = LOCATION_CODES[region]
    elif requiere_ubicacion:
        raise DataForSEOError("Este dato de DataForSEO necesita un país; elegí uno en lugar de 'Global'.")
    task["language_code"] = language
    return task


def _serie_mensual(monthly) -> list[int]:
    """monthly_searches -> lista de volúmenes en orden cronológico (para sparklines)."""
    if not monthly:
        return []
    ordenado = sorted(monthly, key=lambda m: (m.get("year", 0), m.get("month", 0)))
    return [m.get("search_volume") or 0 for m in ordenado]


def _fila(item: dict) -> dict:
    info = item.get("keyword_info") or {}
    props = item.get("keyword_properties") or {}
    intent = (item.get("search_intent_info") or {}).get("main_intent")
    return {
        "Palabra clave": item.get("keyword"),
        "Volumen": info.get("search_volume"),
        "KD": props.get("keyword_difficulty"),
        "CPC (USD)": info.get("cpc"),
        "Competencia": info.get("competition_level") or "",
        "Intención": INTENCIONES.get(intent),
        "Tendencia 12m": _serie_mensual(info.get("monthly_searches"))[-12:],
    }


COLUMNAS = ["Palabra clave", "Volumen", "KD", "CPC (USD)", "Competencia", "Intención", "Tendencia 12m"]


def keyword_suggestions(keyword: str, region: str, language: str, auth, limit: int = 50) -> dict:
    """Ideas long tail que contienen la semilla, con métricas. Incluye datos de la semilla."""
    task = _ubicacion(
        {
            "keyword": keyword,
            "include_seed_keyword": True,
            "limit": limit,
            "order_by": ["keyword_info.search_volume,desc"],
        },
        region, language,
    )
    result, costo = _post("dataforseo_labs/google/keyword_suggestions/live", task, auth)
    result = result or {}
    items = result.get("items") or []
    semilla = result.get("seed_keyword_data")
    return {
        "semilla": _fila(semilla) if semilla else None,
        "ideas": pd.DataFrame([_fila(i) for i in items], columns=COLUMNAS),
        "costo": costo,
    }


def keyword_overview(keywords: list[str], region: str, language: str, auth) -> dict:
    """Métricas para una lista de palabras clave (hasta 700). Omite las que no están en la base."""
    validas = []
    for k in dict.fromkeys(k.strip().lower() for k in keywords):
        if k and len(k) <= 80 and len(k.split()) <= 10:
            validas.append(k)
    validas = validas[:700]
    if not validas:
        return {"metricas": pd.DataFrame(columns=COLUMNAS), "costo": 0.0}

    task = _ubicacion({"keywords": validas}, region, language, requiere_ubicacion=True)
    result, costo = _post("dataforseo_labs/google/keyword_overview/live", task, auth)
    items = (result or {}).get("items") or []
    return {"metricas": pd.DataFrame([_fila(i) for i in items], columns=COLUMNAS), "costo": costo}
