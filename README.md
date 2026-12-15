# Spotify AI Trend Intelligence Pipeline

Pipeline en Python que ingiere los charts históricos de Spotify (dataset público
de Kaggle), los limpia, valida, tipa y guarda en SQLite, como base para análisis
de tendencias y generación de insights con IA.

> Proyecto de aprendizaje orientado a roles de **Python Automation Developer**,
> **Integration Developer** y **Junior Backend Python Developer**.

> **¿Estás empezando?** Mira primero [`version_basica/`](version_basica/): es el
> mismo pipeline en un solo archivo, usando solo funciones y diccionarios.

## Estado actual: Etapa 1 — Ingesta confiable

```
CSV crudo ──► limpieza ──► validación ──┬─► normalización ──► chart_entries   (SQLite)
                                        └─► rechazado      ──► rejected_records
                         cada ejecución queda registrada en ──► ingestion_runs
```

| Etapa | Módulo | Pregunta que responde | Entrada → Salida |
|---|---|---|---|
| Lectura | `reader.py` | ¿Qué dice el archivo? | CSV → `dict` de strings, en lotes |
| Limpieza | `cleaning.py` | ¿Hay ruido cosmético? | `dict` → `dict` (sin espacios, vacío = `None`, casing canónico) |
| Validación | `validation.py` | ¿Se puede confiar en este registro? | `dict` → lista de errores |
| Normalización | `normalization.py` | ¿Cuál es su tipo real? | `dict` → `ChartEntry` (`int`, `date`, `Enum`) |
| Almacenamiento | `storage.py` | ¿Dónde vive y cómo evito duplicados? | `ChartEntry` → fila SQL |
| Orquestación | `pipeline.py` | ¿Cómo se encadena, cuenta y registra? | — |

### Decisiones de diseño (y por qué)

- **Limpieza ≠ validación ≠ normalización.** Limpiar nunca descarta datos;
  validar nunca modifica datos; normalizar asume que el dato ya es válido.
  Cada función es pura y se prueba sola.
- **Validación y normalización comparten parseo** (`parsing.py`). Si no, la
  validación podría aceptar `"210943.0"` y la normalización fallar con él.
- **La validación reporta todos los errores**, no solo el primero, y los
  registros rechazados se guardan con su número de línea y motivo. Nada se
  pierde en silencio.
- **Reglas del dominio real:** `viral50` no trae `streams` (en `top200` es
  obligatorio); el rank máximo es 200 ó 50 según el chart; Kaggle exportó
  `streams` como float (`"253019.0"`).
- **Idempotencia:** `UNIQUE (chart_date, region, chart, rank)` + `INSERT OR IGNORE`.
  Re-ejecutar la misma carga no duplica filas; el reporte cuenta los duplicados.
- **Streaming por lotes:** el dataset completo tiene ~26 M filas (~3.5 GB). Se
  lee con un generador y se guarda en lotes, **una transacción por lote**.
- **Auditoría:** `ingestion_runs` guarda cada ejecución (`success`/`failed`)
  con sus métricas: la base para automatizar la ingesta más adelante.
- **Sin dependencias externas** en runtime: solo la librería estándar.

## Uso

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Probar con la muestra incluida (tiene registros válidos, inválidos y duplicados)
spotify-pipeline ingest data/sample_charts.csv --db data/charts.db --log-level DEBUG
spotify-pipeline summary --db data/charts.db

# Correr los tests
pytest
```

Sin instalar el paquete también funciona: `PYTHONPATH=src python -m spotify_pipeline ...`

### Con el dataset real

1. Descargar `charts.csv` de [Spotify Charts (Kaggle)](https://www.kaggle.com/datasets/dhruvildave/spotify-charts)
   y dejarlo en `data/` (está en `.gitignore`).
2. Cargar solo lo necesario para comparar Colombia vs Global:

```bash
spotify-pipeline ingest data/charts.csv --db data/charts.db \
    --region Colombia --region Global --chart top200 \
    --log-file logs/ingest.log
```

### Consultas para empezar a explorar

```sql
-- Canciones con más días en el #1 en Colombia
SELECT title, artist, COUNT(*) AS dias_en_1
  FROM chart_entries
 WHERE region = 'Colombia' AND chart = 'top200' AND rank = 1
 GROUP BY title, artist
 ORDER BY dias_en_1 DESC
 LIMIT 10;

-- ¿Por qué se rechazaron registros en la última carga?
SELECT line_number, errors_json
  FROM rejected_records
 WHERE run_id = (SELECT MAX(id) FROM ingestion_runs);

-- Historial de cargas
SELECT id, source, status, rows_read, rows_inserted, rows_rejected, started_at
  FROM ingestion_runs ORDER BY id DESC;
```

## Estructura

```
src/spotify_pipeline/
├── models.py          # RawRecord, ChartEntry, enums Chart/Trend
├── parsing.py         # parse_int / parse_date compartidos
├── reader.py          # lectura en streaming + batched()
├── cleaning.py        # etapa 1
├── validation.py      # etapa 2
├── normalization.py   # etapa 3
├── storage.py         # etapa 4: SQLite (ChartRepository)
├── pipeline.py        # orquestación + PipelineReport
├── logging_config.py
└── cli.py             # comandos ingest / summary
tests/                 # un archivo de tests por etapa + end-to-end
data/sample_charts.csv # 14 filas con casos buenos y malos a propósito
```

## Roadmap

- [x] **1. Ingesta confiable:** limpieza, validación, normalización, SQLite,
      lotes, idempotencia, logging, manejo de errores, pytest.
- [ ] **2. SQL y análisis:** módulo `analytics.py` con consultas de tendencias
      (días en el top, velocidad de subida, permanencia, artistas dominantes),
      window functions (`LAG`, `RANK`) sobre SQLite.
- [ ] **3. Colombia vs Global:** qué canciones llegan primero a cada chart,
      cuánto tardan en cruzar, qué artistas son locales vs globales.
- [ ] **4. Automatización:** ingesta incremental (solo fechas nuevas), carpeta
      de entrada vigilada, programación con cron / GitHub Actions, alertas si
      la tasa de rechazos sube.
- [ ] **5. IA aplicada:** enviar métricas agregadas a un LLM (Claude API) para
      generar un reporte en lenguaje natural de tendencias semanales.
- [ ] **6. API:** exponer consultas e insights con FastAPI.
- [ ] **7. PostgreSQL:** reemplazar `ChartRepository` por una implementación
      sobre Postgres (el resto del pipeline no debería cambiar).
