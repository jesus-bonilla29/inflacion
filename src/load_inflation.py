"""Carga el CSV mensual de inflación en la base de datos.

Uso:  python -m src.load_inflation [ruta_al_csv]
Por defecto lee data/inflacion.csv. Columnas: periodo,indice,var_mensual_pct,fuente
"""
import csv
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.db import ROOT, guardar_inflacion

CSV_DEFECTO = ROOT / "data" / "inflacion.csv"
PERIODO_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _numero(texto: str, decimal_coma: bool) -> float:
    if decimal_coma:
        texto = texto.replace(",", ".")
    return float(texto)


def leer_csv(ruta: Path) -> list[dict]:
    # utf-8-sig: Excel en Windows añade un BOM que si no, contamina el 1er nombre de columna
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        primera = f.readline()
        f.seek(0)
        # Excel en español guarda con ';' (y coma decimal); otros programas usan ','
        punto_y_coma = primera.count(";") > primera.count(",")
        lector = csv.DictReader(f, delimiter=";" if punto_y_coma else ",")

        filas = []
        for n, crudo in enumerate(lector, start=2):      # línea 1 = encabezado
            r = {k.strip(): (v or "").strip() for k, v in crudo.items() if k}
            if not any(r.values()):
                continue                                   # línea vacía
            try:
                if not PERIODO_RE.match(r.get("periodo", "")):
                    raise ValueError("periodo debe ser YYYY-MM")
                indice = _numero(r["indice"], punto_y_coma)
                if indice <= 0:
                    raise ValueError("indice debe ser > 0")
                var = r.get("var_mensual_pct", "")
                fuente = r.get("fuente", "")
                if not fuente:
                    raise ValueError("falta la fuente")
                filas.append({
                    "periodo": r["periodo"],
                    "indice": indice,
                    "var_mensual_pct": _numero(var, punto_y_coma) if var else None,
                    "fuente": fuente,
                })
            except (KeyError, ValueError) as e:
                raise SystemExit(f"Línea {n} del CSV inválida: {e}  -> {r}")
        return filas


if __name__ == "__main__":
    ruta = Path(sys.argv[1]) if len(sys.argv) > 1 else CSV_DEFECTO
    filas = leer_csv(ruta)
    n = guardar_inflacion(filas, datetime.now(timezone.utc).isoformat())
    print(f"{n} filas de inflación cargadas desde {ruta}")
