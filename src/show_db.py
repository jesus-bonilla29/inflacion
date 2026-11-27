"""Muestra el contenido de la base de datos para comprobar que todo se guardó bien.

Uso:  python -m src.show_db
"""
from src.db import DB_PATH, conectar

if __name__ == "__main__":
    print(f"Base de datos: {DB_PATH}")
    with conectar() as conn:
        n = conn.execute("SELECT COUNT(*) FROM tasas").fetchone()[0]
        print(f"\nTasas guardadas: {n} filas")
        for r in conn.execute(
            "SELECT fecha, tipo, fuente, valor FROM tasas ORDER BY fecha DESC, tipo LIMIT 10"
        ):
            print(f"  {r['fecha']}  {r['tipo']:<8}  {r['fuente']:<10}  {r['valor']:>12,.4f}")

        print("\nBrecha diaria (vista):")
        for r in conn.execute("SELECT * FROM brecha_diaria ORDER BY fecha DESC LIMIT 10"):
            print(f"  {r['fecha']}  oficial {r['oficial']:>10,.2f}  "
                  f"paralelo {r['paralelo']:>10,.2f}  brecha {r['brecha_pct']:>6.2f} %")

        print("\nInflación:")
        filas = conn.execute(
            "SELECT periodo, indice, var_mensual_pct, fuente FROM inflacion "
            "ORDER BY periodo DESC LIMIT 12"
        ).fetchall()
        if not filas:
            print("  (vacía: ejecuta python -m src.load_inflation)")
        for r in filas:
            var = f"{r['var_mensual_pct']:.1f} %" if r["var_mensual_pct"] is not None else "-"
            print(f"  {r['periodo']}  índice {r['indice']:.0f}  var.mensual {var}  [{r['fuente']}]")
