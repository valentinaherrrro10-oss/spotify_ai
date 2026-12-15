"""
Tests de la versión básica.  Ejecutar desde esta carpeta con:  pytest
"""

import sqlite3
from pathlib import Path

import pytest

from pipeline_basico import (
    convertir_tipos,
    limpiar_registro,
    limpiar_texto,
    procesar_archivo,
    validar_registro,
)

MUESTRA = Path(__file__).parent.parent / "data" / "sample_charts.csv"


def registro_valido():
    return {
        "title": "Chantaje (feat. Maluma)",
        "rank": "1",
        "date": "2017-01-01",
        "artist": "Shakira",
        "url": "https://open.spotify.com/track/abc",
        "region": "Argentina",
        "chart": "top200",
        "trend": "SAME_POSITION",
        "streams": "253019",
    }


# --- Limpieza ---------------------------------------------------------

def test_limpiar_texto():
    assert limpiar_texto("  Shakira  ") == "Shakira"
    assert limpiar_texto("   ") is None
    assert limpiar_texto(None) is None


def test_limpiar_registro_arregla_mayusculas():
    fila = registro_valido()
    fila["chart"] = "TOP200"
    fila["trend"] = "move_up"
    limpio = limpiar_registro(fila)
    assert limpio["chart"] == "top200"
    assert limpio["trend"] == "MOVE_UP"


# --- Validación -------------------------------------------------------

def test_registro_valido_no_tiene_errores():
    assert validar_registro(limpiar_registro(registro_valido())) == []


def test_titulo_vacio_es_error():
    fila = registro_valido()
    fila["title"] = ""
    assert validar_registro(limpiar_registro(fila)) == ["title: está vacío"]


def test_rank_no_numerico_es_error():
    fila = registro_valido()
    fila["rank"] = "abc"
    errores = validar_registro(limpiar_registro(fila))
    assert "rank: no es un número (abc)" in errores


def test_fecha_imposible_es_error():
    fila = registro_valido()
    fila["date"] = "2017-13-45"
    errores = validar_registro(limpiar_registro(fila))
    assert len(errores) == 1
    assert errores[0].startswith("date:")


def test_streams_obligatorio_solo_en_top200():
    fila = registro_valido()
    fila["streams"] = ""
    assert validar_registro(limpiar_registro(fila)) == ["streams: obligatorio en top200"]

    fila["chart"] = "viral50"
    assert validar_registro(limpiar_registro(fila)) == []


# --- Conversión de tipos ----------------------------------------------

def test_convertir_tipos():
    fila = registro_valido()
    fila["streams"] = "253019.0"
    registro = convertir_tipos(limpiar_registro(fila))
    assert registro["rank"] == 1
    assert registro["streams"] == 253019
    assert registro["date"] == "2017-01-01"


# --- Pipeline completo ------------------------------------------------

def test_procesar_muestra(tmp_path):
    db = tmp_path / "test.db"
    resumen = procesar_archivo(MUESTRA, db)

    assert resumen == {"leidas": 14, "insertadas": 8, "duplicadas": 1, "rechazadas": 5}

    conexion = sqlite3.connect(db)
    total = conexion.execute("SELECT COUNT(*) FROM canciones").fetchone()[0]
    rechazados = conexion.execute("SELECT COUNT(*) FROM rechazados").fetchone()[0]
    conexion.close()
    assert total == 8
    assert rechazados == 5


def test_procesar_dos_veces_no_duplica(tmp_path):
    db = tmp_path / "test.db"
    procesar_archivo(MUESTRA, db)
    segunda = procesar_archivo(MUESTRA, db)

    assert segunda["insertadas"] == 0
    assert segunda["duplicadas"] == 9


def test_archivo_inexistente(tmp_path):
    with pytest.raises(FileNotFoundError):
        procesar_archivo(tmp_path / "no_existe.csv", tmp_path / "test.db")
