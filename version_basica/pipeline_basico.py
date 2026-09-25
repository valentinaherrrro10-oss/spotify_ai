"""
Spotify AI Trend Intelligence Pipeline - VERSIÓN BÁSICA

Este script hace 5 pasos con cada fila del CSV:

    1. Leer       -> la fila llega como diccionario de textos
    2. Limpiar    -> quitar espacios, convertir "" en None
    3. Validar    -> revisar que los datos tengan sentido
    4. Convertir  -> pasar textos a números y fechas
    5. Guardar    -> insertar en una base de datos SQLite

Cómo usarlo:
    python pipeline_basico.py ../data/sample_charts.csv
"""

import csv
import logging
import sqlite3
import sys
from datetime import datetime

# ---------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------

BASE_DE_DATOS = "charts_basico.db"
TAMANO_LOTE = 1000  # cada cuántas filas guardamos (commit) en la base

CAMPOS_OBLIGATORIOS = ["title", "artist", "rank", "date", "region", "chart", "trend"]
CHARTS_VALIDOS = ["top200", "viral50"]
TRENDS_VALIDOS = ["SAME_POSITION", "MOVE_UP", "MOVE_DOWN", "NEW_ENTRY"]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)


# ---------------------------------------------------------------------
# Paso 2: LIMPIAR
# Solo arregla detalles de forma. No decide si el dato es bueno o malo.
# ---------------------------------------------------------------------

def limpiar_texto(valor):
    """Quita espacios al inicio/final y convierte los textos vacíos en None."""
    if valor is None:
        return None
    valor = valor.strip()
    if valor == "":
        return None
    return valor


def limpiar_registro(registro):
    """Devuelve un diccionario NUEVO con todos los campos limpios."""
    limpio = {}
    for campo in ["title", "artist", "rank", "date", "region", "chart", "trend", "streams", "url"]:
        limpio[campo] = limpiar_texto(registro.get(campo))

    # chart siempre en minúsculas y trend siempre en mayúsculas
    if limpio["chart"] is not None:
        limpio["chart"] = limpio["chart"].lower()
    if limpio["trend"] is not None:
        limpio["trend"] = limpio["trend"].upper()

    return limpio


# ---------------------------------------------------------------------
# Funciones de ayuda para convertir texto -> número / fecha
# Las usan tanto la validación como la conversión, así nunca se contradicen.
# ---------------------------------------------------------------------

def texto_a_entero(texto):
    """Convierte "253019" o "253019.0" en 253019. Si no se puede, lanza ValueError."""
    if texto.endswith(".0"):
        texto = texto[:-2]
    return int(texto)  # int("abc") o int("1.5") lanzan ValueError


def texto_a_fecha(texto):
    """Convierte "2017-01-01" en una fecha. Si no se puede, lanza ValueError."""
    return datetime.strptime(texto, "%Y-%m-%d").date()


# ---------------------------------------------------------------------
# Paso 3: VALIDAR
# Devuelve una lista de errores. Si la lista está vacía, el registro es válido.
# ---------------------------------------------------------------------

def validar_registro(registro):
    errores = []

    # ¿Faltan campos obligatorios?
    for campo in CAMPOS_OBLIGATORIOS:
        if registro[campo] is None:
            errores.append(campo + ": está vacío")

    # ¿chart y trend tienen valores conocidos?
    if registro["chart"] is not None and registro["chart"] not in CHARTS_VALIDOS:
        errores.append("chart: valor desconocido " + registro["chart"])

    if registro["trend"] is not None and registro["trend"] not in TRENDS_VALIDOS:
        errores.append("trend: valor desconocido " + registro["trend"])

    # ¿rank es un número entre 1 y 200?
    if registro["rank"] is not None:
        try:
            rank = texto_a_entero(registro["rank"])
            if rank < 1 or rank > 200:
                errores.append("rank: fuera de rango (" + registro["rank"] + ")")
        except ValueError:
            errores.append("rank: no es un número (" + registro["rank"] + ")")

    # ¿date es una fecha real con formato YYYY-MM-DD?
    if registro["date"] is not None:
        try:
            texto_a_fecha(registro["date"])
        except ValueError:
            errores.append("date: fecha inválida (" + registro["date"] + ")")

    # streams: obligatorio en top200; en viral50 Spotify no lo publica.
    if registro["streams"] is None:
        if registro["chart"] == "top200":
            errores.append("streams: obligatorio en top200")
    else:
        try:
            if texto_a_entero(registro["streams"]) < 0:
                errores.append("streams: no puede ser negativo")
        except ValueError:
            errores.append("streams: no es un número (" + registro["streams"] + ")")

    return errores


# ---------------------------------------------------------------------
# Paso 4: CONVERTIR TIPOS
# Solo se llama con registros que ya pasaron la validación.
# ---------------------------------------------------------------------

def convertir_tipos(registro):
    convertido = dict(registro)  # copia, para no modificar el original
    convertido["rank"] = texto_a_entero(registro["rank"])
    convertido["date"] = texto_a_fecha(registro["date"]).isoformat()  # SQLite guarda fechas como texto
    if registro["streams"] is not None:
        convertido["streams"] = texto_a_entero(registro["streams"])
    return convertido


# ---------------------------------------------------------------------
# Paso 5: GUARDAR en SQLite
# ---------------------------------------------------------------------

def crear_tablas(conexion):
    # UNIQUE evita duplicados: no puede haber dos canciones en el mismo
    # puesto, del mismo chart, en la misma región y el mismo día.
    conexion.execute("""
        CREATE TABLE IF NOT EXISTS canciones (
            id       INTEGER PRIMARY KEY,
            title    TEXT NOT NULL,
            artist   TEXT NOT NULL,
            rank     INTEGER NOT NULL,
            date     TEXT NOT NULL,
            region   TEXT NOT NULL,
            chart    TEXT NOT NULL,
            trend    TEXT NOT NULL,
            streams  INTEGER,
            url      TEXT,
            UNIQUE (date, region, chart, rank)
        )
    """)
    # Aquí guardamos lo que no pasó la validación, para poder revisarlo.
    conexion.execute("""
        CREATE TABLE IF NOT EXISTS rechazados (
            id       INTEGER PRIMARY KEY,
            linea    INTEGER,
            errores  TEXT
        )
    """)
    conexion.commit()


def guardar_cancion(conexion, registro):
    """Inserta una canción. Devuelve True si era nueva, False si ya existía."""
    cursor = conexion.execute(
        """
        INSERT OR IGNORE INTO canciones
            (title, artist, rank, date, region, chart, trend, streams, url)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            registro["title"], registro["artist"], registro["rank"], registro["date"],
            registro["region"], registro["chart"], registro["trend"],
            registro["streams"], registro["url"],
        ),
    )
    # rowcount = 1 si se insertó, 0 si INSERT OR IGNORE la ignoró por duplicada
    return cursor.rowcount == 1


def guardar_rechazo(conexion, linea, errores):
    conexion.execute(
        "INSERT INTO rechazados (linea, errores) VALUES (?, ?)",
        (linea, "; ".join(errores)),
    )


# ---------------------------------------------------------------------
# Programa principal: une todos los pasos
# ---------------------------------------------------------------------

def procesar_archivo(ruta_csv, ruta_db=BASE_DE_DATOS):
    """Procesa el CSV completo y devuelve un diccionario con el resumen."""
    resumen = {"leidas": 0, "insertadas": 0, "duplicadas": 0, "rechazadas": 0}

    conexion = sqlite3.connect(ruta_db)
    crear_tablas(conexion)

    try:
        with open(ruta_csv, encoding="utf-8", newline="") as archivo:
            lector = csv.DictReader(archivo)

            # linea empieza en 2 porque la línea 1 del archivo es la cabecera
            for linea, fila in enumerate(lector, start=2):
                resumen["leidas"] += 1

                limpio = limpiar_registro(fila)
                errores = validar_registro(limpio)

                if errores:
                    resumen["rechazadas"] += 1
                    guardar_rechazo(conexion, linea, errores)
                    logging.warning("Línea %s rechazada: %s", linea, "; ".join(errores))
                    continue  # pasamos a la siguiente fila

                registro = convertir_tipos(limpio)
                if guardar_cancion(conexion, registro):
                    resumen["insertadas"] += 1
                else:
                    resumen["duplicadas"] += 1

                # Procesamiento por lotes: confirmamos cada TAMANO_LOTE filas
                # en vez de una por una (mucho más rápido con archivos grandes).
                if resumen["leidas"] % TAMANO_LOTE == 0:
                    conexion.commit()
                    logging.info("Lote guardado: %s filas leídas", resumen["leidas"])

        conexion.commit()  # guardamos el último lote (el que quedó incompleto)
    except Exception:
        conexion.rollback()  # si algo falla, deshacemos el lote a medias
        logging.exception("Error procesando %s", ruta_csv)
        raise
    finally:
        conexion.close()  # se ejecuta siempre, haya error o no

    logging.info("Resumen: %s", resumen)
    return resumen


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python pipeline_basico.py ruta/al/archivo.csv")
        sys.exit(1)

    try:
        procesar_archivo(sys.argv[1])
    except FileNotFoundError:
        print("No encontré el archivo:", sys.argv[1])
        sys.exit(1)
