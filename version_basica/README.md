# Versión básica

Esta carpeta es el **mismo pipeline** que `src/spotify_pipeline/`, escrito solo con
lo fundamental de Python: funciones, diccionarios, listas, `if`, `for`,
`try/except`, `csv` y `sqlite3`. Sin clases, sin dataclasses, sin enums, sin
type hints.

Te conviene empezar por aquí y, cuando la entiendas completa, pasar a la versión
avanzada para ver cómo se reorganiza lo mismo a medida que el proyecto crece.

## Qué hace (y dónde)

| Paso | Función en `pipeline_basico.py` |
|---|---|
| 1. Leer el CSV | `procesar_archivo` (con `csv.DictReader`) |
| 2. Limpiar | `limpiar_texto`, `limpiar_registro` |
| 3. Validar | `validar_registro` → devuelve una lista de errores |
| 4. Convertir tipos | `convertir_tipos` (con `texto_a_entero` y `texto_a_fecha`) |
| 5. Guardar en SQLite | `crear_tablas`, `guardar_cancion`, `guardar_rechazo` |
| Evitar duplicados | `UNIQUE (date, region, chart, rank)` + `INSERT OR IGNORE` |
| Procesar por lotes | `commit()` cada `TAMANO_LOTE` filas |
| Logging | `logging.info` / `logging.warning` |
| Manejo de errores | `try / except / finally` + `rollback()` |

## Cómo usarlo

```bash
cd version_basica
python pipeline_basico.py ../data/sample_charts.csv
pytest
```

Se crea `charts_basico.db`. Para mirarla por dentro puedes usar
[DB Browser for SQLite](https://sqlitebrowser.org/) o:

```bash
python -c "import sqlite3; c = sqlite3.connect('charts_basico.db'); print(c.execute('SELECT * FROM rechazados').fetchall())"
```

## Básica vs. avanzada: qué cambia

| Básica | Avanzada | Por qué cambiarlo después |
|---|---|---|
| Un solo archivo | Un módulo por paso | Cuando el archivo pasa de ~300 líneas cuesta encontrar las cosas |
| Diccionarios | `ChartEntry` (dataclass) + `Enum` | El editor te avisa si escribes mal un campo |
| `commit()` cada N filas | Lotes con `batched()` y una transacción por lote | Contar insertadas/duplicadas por lote |
| Solo tabla de rechazos | Además tabla `ingestion_runs` | Auditar cada ejecución (clave para automatizar) |
| `sys.argv` | `argparse` con subcomandos y filtros | Opciones como `--region Colombia` |
| Rank siempre 1-200 | Límite según el chart (200 ó 50) | Reglas de negocio más precisas |

## Ejercicios para practicar

1. Agrega una validación: `url` debe empezar con `https://open.spotify.com/`.
2. Agrega un parámetro para procesar solo una región (por ejemplo, `Colombia`).
3. Escribe una función `top_canciones(conexion, region)` que devuelva las 10
   canciones con más días en el puesto 1, y un test para ella.
4. Cuenta cuántas veces aparece cada tipo de error en `rechazados`.
