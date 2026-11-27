"""Capa de fuentes: único lugar que conoce la API externa."""
from datetime import date

import requests

BASE_URL = "https://ve.dolarapi.com/v1"   # verifica la URL en dolarapi.com/docs/venezuela
TIMEOUT = 10                               # nunca hagas una petición sin timeout
FUENTE = "dolarapi"


class SourceError(Exception):
    """Fallo al obtener o validar datos de la fuente."""


def _get_json(path: str, timeout: int = TIMEOUT) -> dict | list:
    url = f"{BASE_URL}{path}"
    try:
        resp = requests.get(url, timeout=timeout)
        resp.raise_for_status()          # lanza error en 4xx/5xx
        return resp.json()
    except (requests.RequestException, ValueError) as e:
        raise SourceError(f"Fallo consultando {url}: {e}") from e


def _normalizar(raw: dict, tipo: str) -> dict:
    """Convierte la respuesta cruda a nuestro formato interno y la valida."""
    promedio = raw.get("promedio")
    if not isinstance(promedio, (int, float)) or promedio <= 0:
        raise SourceError(f"Valor inválido para {tipo}: {raw}")
    return {
        "tipo": tipo,                     # 'oficial' | 'paralelo'
        "compra": raw.get("compra"),      # puede venir nulo; no lo exigimos
        "venta": raw.get("venta"),
        "promedio": float(promedio),
        "fecha_fuente": raw.get("fechaActualizacion"),
        "fuente": FUENTE,
    }


def fetch_rates() -> dict:
    """Devuelve oficial, paralelo y brecha porcentual: (paralelo / oficial - 1) * 100."""
    oficial = _normalizar(_get_json("/dolares/oficial"), "oficial")
    paralelo = _normalizar(_get_json("/dolares/paralelo"), "paralelo")
    brecha = (paralelo["promedio"] / oficial["promedio"] - 1) * 100
    return {"oficial": oficial, "paralelo": paralelo, "brecha_pct": round(brecha, 2)}


def normalizar_historico(datos, tipo: str) -> tuple[list[dict], int]:
    """Valida el histórico crudo. Devuelve (filas_válidas, cantidad_descartada).

    Función pura (sin red) para poder probarla con datos de ejemplo.
    """
    if not isinstance(datos, list):
        raise SourceError(f"Se esperaba una lista y llegó {type(datos).__name__}")
    filas, descartadas = [], 0
    for item in datos:
        try:
            fecha = date.fromisoformat(str(item.get("fecha"))[:10]).isoformat()
            valor = item.get("promedio")
            if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor <= 0:
                raise ValueError("promedio inválido")
        except (ValueError, AttributeError, TypeError):
            descartadas += 1
            continue
        # Ignoramos el campo 'fuente' de la API (en la doc de ejemplo dice 'oficial' para ambos)
        # y usamos nuestra constante, para que la clave única (tipo, fuente, fecha) sea coherente.
        filas.append({"tipo": tipo, "fecha": fecha, "valor": float(valor), "fuente": FUENTE})
    filas.sort(key=lambda f: f["fecha"])
    return filas, descartadas


def fetch_history(tipo: str) -> tuple[list[dict], int]:
    """Histórico diario (último valor de cada día) de 'oficial' o 'paralelo'."""
    if tipo not in ("oficial", "paralelo"):
        raise ValueError("tipo debe ser 'oficial' o 'paralelo'")
    return normalizar_historico(_get_json(f"/historicos/dolares/{tipo}", timeout=30), tipo)
