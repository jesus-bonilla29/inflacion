"""Carga única del histórico diario desde la API (para tener datos del pasado).

Uso:  python -m src.backfill            # últimos 365 días
      python -m src.backfill --dias 90
Es seguro repetirlo: no sobrescribe lo que ya tengas guardado.
"""
import argparse
from datetime import date, datetime, timedelta, timezone

from src.db import DB_PATH, guardar_historico
from src.sources import SourceError, fetch_history

SALTO_SOSPECHOSO_PCT = 30   # un cambio diario mayor a esto merece revisión manual


def saltos_sospechosos(filas: list[dict]) -> list[tuple[str, str, float]]:
    """Pares de días consecutivos cuyo valor cambia más de SALTO_SOSPECHOSO_PCT %."""
    out = []
    for a, b in zip(filas, filas[1:]):
        cambio = (b["valor"] / a["valor"] - 1) * 100
        if abs(cambio) > SALTO_SOSPECHOSO_PCT:
            out.append((a["fecha"], b["fecha"], round(cambio, 1)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dias", type=int, default=365, help="cuántos días hacia atrás conservar")
    args = ap.parse_args()

    desde = (date.today() - timedelta(days=args.dias)).isoformat()
    ahora = datetime.now(timezone.utc).isoformat()
    print(f"Base de datos: {DB_PATH}\nConservando datos desde {desde}\n")

    for tipo in ("oficial", "paralelo"):
        try:
            filas, descartadas = fetch_history(tipo)
        except SourceError as e:
            raise SystemExit(f"ERROR ({tipo}): {e}")
        if not filas:
            print(f"[{tipo}] la API no devolvió filas válidas ({descartadas} descartadas)\n")
            continue

        total = len(filas)
        rango_api = f"{filas[0]['fecha']} -> {filas[-1]['fecha']}"
        filas = [f for f in filas if f["fecha"] >= desde]
        ins, omit = guardar_historico(filas, ahora)

        print(f"[{tipo}]")
        print(f"  la API ofrece {total} días ({rango_api}), {descartadas} filas inválidas descartadas")
        print(f"  dentro de la ventana: {len(filas)} | nuevas: {ins} | ya existían: {omit}")
        for d1, d2, c in saltos_sospechosos(filas):
            print(f"  AVISO: salto de {c:+.1f} % entre {d1} y {d2}: revisa si es real")
        print()


if __name__ == "__main__":
    main()
