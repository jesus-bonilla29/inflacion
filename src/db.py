"""Capa de base de datos (SQLite). Es el único módulo que escribe SQL."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Se puede cambiar la ruta con la variable de entorno MONITOR_DB (útil para pruebas)
DB_PATH = Path(os.environ.get("MONITOR_DB", ROOT / "data" / "monitor.db"))

# Venezuela usa UTC-4 todo el año (sin horario de verano), así que un desfase fijo
# evita depender de la base de zonas horarias (que en Windows exige instalar 'tzdata').
VET = timezone(timedelta(hours=-4))

SCHEMA = """
-- Una fila por (tipo, fuente, día). Si vuelves a capturar el mismo día, se actualiza.
CREATE TABLE IF NOT EXISTS tasas (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo          TEXT NOT NULL CHECK (tipo IN ('oficial', 'paralelo')),
    fuente        TEXT NOT NULL,
    fecha         TEXT NOT NULL,             -- YYYY-MM-DD, hora de Venezuela
    valor         REAL NOT NULL CHECK (valor > 0),   -- Bs por USD (campo 'promedio')
    fecha_fuente  TEXT,                      -- tal como la entrega la API (trazabilidad)
    capturado_utc TEXT NOT NULL,             -- cuándo la guardamos nosotros
    UNIQUE (tipo, fuente, fecha)
);

-- Índice mensual de precios. 'periodo' es 'YYYY-MM'.
CREATE TABLE IF NOT EXISTS inflacion (
    periodo         TEXT PRIMARY KEY
                    CHECK (periodo GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    indice          REAL NOT NULL CHECK (indice > 0),
    var_mensual_pct REAL,                    -- opcional: la variación publicada
    fuente          TEXT NOT NULL,
    cargado_utc     TEXT NOT NULL
);

-- La brecha NO se guarda: es un dato derivado y se calcula siempre desde las tasas.
CREATE VIEW IF NOT EXISTS brecha_diaria AS
SELECT o.fecha,
       o.valor AS oficial,
       p.valor AS paralelo,
       ROUND((p.valor / o.valor - 1) * 100, 2) AS brecha_pct
FROM tasas o
JOIN tasas p ON p.fecha = o.fecha AND p.fuente = o.fuente AND p.tipo = 'paralelo'
WHERE o.tipo = 'oficial';
"""

UPSERT_TASA = """
INSERT INTO tasas (tipo, fuente, fecha, valor, fecha_fuente, capturado_utc)
VALUES (?, ?, ?, ?, ?, ?)
ON CONFLICT (tipo, fuente, fecha) DO UPDATE SET
    valor         = excluded.valor,
    fecha_fuente  = excluded.fecha_fuente,
    capturado_utc = excluded.capturado_utc
"""

UPSERT_INFLACION = """
INSERT INTO inflacion (periodo, indice, var_mensual_pct, fuente, cargado_utc)
VALUES (?, ?, ?, ?, ?)
ON CONFLICT (periodo) DO UPDATE SET
    indice          = excluded.indice,
    var_mensual_pct = excluded.var_mensual_pct,
    fuente          = excluded.fuente,
    cargado_utc     = excluded.cargado_utc
"""


# El histórico NO sobrescribe: si ya hay una captura propia de ese día, se respeta.
INSERT_HISTORICO = """
INSERT INTO tasas (tipo, fuente, fecha, valor, fecha_fuente, capturado_utc)
VALUES (?, ?, ?, ?, ?, ?)
ON CONFLICT (tipo, fuente, fecha) DO NOTHING
"""


@contextmanager
def conectar():
    """Abre la BD, crea el esquema si falta y hace commit/rollback automático."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)           # idempotente: usa IF NOT EXISTS
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def a_fecha_vet(fecha_fuente: str | None, capturado_utc: str) -> str:
    """Devuelve el día (YYYY-MM-DD) en hora de Venezuela.

    Usa la fecha que trae la fuente; si falta o es ilegible, usa la de captura.
    """
    for candidato in (fecha_fuente, capturado_utc):
        if not candidato:
            continue
        try:
            # 'Z' no lo entiende fromisoformat en Python < 3.11
            dt = datetime.fromisoformat(candidato.replace("Z", "+00:00"))
        except ValueError:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(VET).date().isoformat()
    raise ValueError("No se pudo determinar la fecha de la captura")


def guardar_captura(datos: dict, capturado_utc: str) -> dict:
    """Guarda oficial y paralelo en UNA transacción: o entran las dos o ninguna."""
    fechas = {}
    with conectar() as conn:
        for tipo in ("oficial", "paralelo"):
            t = datos[tipo]
            fecha = a_fecha_vet(t.get("fecha_fuente"), capturado_utc)
            conn.execute(
                UPSERT_TASA,
                (tipo, t["fuente"], fecha, t["promedio"], t.get("fecha_fuente"), capturado_utc),
            )
            fechas[tipo] = fecha
    return fechas


def guardar_historico(filas: list[dict], cargado_utc: str) -> tuple[int, int]:
    """Inserta histórico sin pisar datos existentes. Devuelve (insertadas, omitidas)."""
    insertadas = 0
    with conectar() as conn:
        for f in filas:
            cur = conn.execute(
                INSERT_HISTORICO,
                (f["tipo"], f["fuente"], f["fecha"], f["valor"], f["fecha"], cargado_utc),
            )
            insertadas += cur.rowcount
    return insertadas, len(filas) - insertadas


def guardar_inflacion(filas: list[dict], cargado_utc: str) -> int:
    """Inserta o actualiza filas de inflación. Devuelve cuántas procesó."""
    with conectar() as conn:
        for f in filas:
            conn.execute(
                UPSERT_INFLACION,
                (f["periodo"], f["indice"], f.get("var_mensual_pct"), f["fuente"], cargado_utc),
            )
    return len(filas)
