"""Captura las tasas desde la API y las guarda en la base de datos.

Uso (desde la raíz del proyecto):  python -m src.fetch_rates
Es seguro ejecutarlo varias veces al día: no crea duplicados.
"""
from datetime import datetime, timezone

from src.db import DB_PATH, guardar_captura
from src.sources import SourceError, fetch_rates

if __name__ == "__main__":
    try:
        datos = fetch_rates()
    except SourceError as e:
        raise SystemExit(f"ERROR: {e}")

    capturado = datetime.now(timezone.utc).isoformat()
    fechas = guardar_captura(datos, capturado)

    print(
        f"Guardado en {DB_PATH}\n"
        f"  oficial  {datos['oficial']['promedio']:>12,.4f} Bs/USD  (fecha {fechas['oficial']})\n"
        f"  paralelo {datos['paralelo']['promedio']:>12,.4f} Bs/USD  (fecha {fechas['paralelo']})\n"
        f"  brecha   {datos['brecha_pct']:>11.2f} %"
    )
