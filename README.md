# Monitor de tipo de cambio e inflación (Venezuela)

Proyecto de portafolio: consume APIs de tasas de cambio, guarda el histórico en SQLite
y muestra tendencias, comparativas y alertas.

## Pregunta guía

> ¿Cuánto se separa la tasa paralela de la oficial y cómo se relaciona con la inflación mensual?
> (Reescribe esta pregunta con tus propias palabras.)

## Alcance del MVP

- País: Venezuela. Moneda: USD (tasa oficial BCV vs. paralela).
- Frecuencia de captura: diaria.
- Base de datos local: SQLite.
- Dashboard público (Streamlit).
- Alerta por email cuando la brecha supere un umbral configurable.
- Inflación: serie mensual del BCV cargada desde un CSV (fuente alternativa, con aviso).

Fuera del MVP: otras monedas, otras fuentes simultáneas, predicciones.

## Fuentes y limitaciones

- **Tasa oficial y paralela:** DolarAPI (región Venezuela). El BCV no ofrece API pública;
  DolarAPI es un servicio comunitario que copia la tasa publicada. Es una fuente no oficial.
- **Plan B:** tasa-bcv-api (paralela basada en Binance P2P).
- **Inflación:** índice mensual publicado por el BCV. Hubo una pausa en la publicación entre
  finales de 2024 y 2026, por lo que pueden existir huecos. Verificar metodología y cobertura.
- Si cambia la fuente del paralelo, la serie tiene un quiebre; por eso se guarda la columna `fuente`.

## Definiciones

- `brecha_% = (paralelo / oficial - 1) * 100`
- Se usa el campo `promedio` de cada tasa.

## Cómo ejecutar

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m src.fetch_rates      # captura y guarda en data/monitor.db
python -m src.load_inflation   # carga data/inflacion.csv
python -m src.show_db          # muestra lo guardado
python -m src.backfill         # (una sola vez) rellena el histórico pasado
```

## Automatización

Un workflow de GitHub Actions (`.github/workflows/capture.yml`) captura las tasas una vez al día
(23:00 UTC = 19:00 hora de Venezuela) y guarda `data/monitor.db` en el repositorio con un commit.
También se puede lanzar a mano desde la pestaña Actions (`workflow_dispatch`).

Reglas para no generar conflictos con la base de datos binaria:
- Antes de ejecutar nada en local, haz `git pull`.
- No hagas commit de tu `monitor.db` local después de la carga inicial; deja que lo escriba el workflow.

Nota sobre el histórico: según la documentación de DolarAPI, el histórico paralelo proviene de Yadio
y devuelve el último valor de cada día, mientras que la captura diaria es una foto a las 19:00.
Puede haber diferencias pequeñas entre ambos tramos de la serie.

## Estado

- [x] Fase 0: alcance y fuentes
- [x] Fase 1: conexión a la API
- [x] Fase 2: base de datos histórica
- [ ] Fase 3: automatización
- [ ] Fase 4: análisis
- [ ] Fase 5: dashboard
- [ ] Fase 6: alertas
- [ ] Fase 7: pruebas y despliegue
