"""Pruebas de carga y validacion estructural (fase 1).

Cubren las dos exigencias del requisito A: que la estructura se valide contra
el diccionario y que un archivo defectuoso se reporte sin interrumpir la
aplicacion.
"""

import json

import pandas as pd
import pytest

from src import esquema
from src.carga import cargar_csv, cargar_paquete, hashes_raw


def test_las_seis_entradas_cargan(paquete):
    assert paquete.completo
    assert set(paquete.tablas) == set(esquema.FUENTES)
    assert len(paquete.mapas) == len(esquema.MAPAS)


def test_sin_problemas_estructurales(paquete):
    assert paquete.problemas == [], [str(p) for p in paquete.problemas]


def test_columnas_coinciden_con_el_diccionario(paquete):
    for nombre, df in paquete.tablas.items():
        assert list(df.columns) == list(esquema.FUENTES[nombre].columnas)


def test_todo_se_lee_como_texto(paquete):
    """Si pandas infiriera tipos, los valores alterados dejarian de ser
    observables: "0.50" pasaria a 0.5 y "6 bloques" forzaria object con
    coercion silenciosa en el resto de la columna."""
    for df in paquete.tablas.values():
        for col in df.columns:
            assert pd.api.types.is_string_dtype(df[col]), col


def test_mapas_son_de_15x13_y_conexos_en_formato(paquete):
    for mid, mapa in paquete.mapas.items():
        assert len(mapa["filas"]) == esquema.ALTO_MAPA
        assert {len(f) for f in mapa["filas"]} == {esquema.ANCHO_MAPA}
        assert {c for f in mapa["filas"] for c in f} <= {"#", "."}
        assert len(mapa["pildoras"]) == 4
        assert set(mapa["inicio_fantasmas"]) == set(esquema.FANTASMAS)


def test_directorio_ausente_no_lanza(tmp_path):
    p = cargar_paquete(tmp_path / "no_existe")
    assert p.tablas == {}
    assert any(x.tipo == "archivo_ausente" for x in p.problemas)


def test_archivos_ausentes_se_reportan_todos(tmp_path):
    p = cargar_paquete(tmp_path)
    assert p.tablas == {}
    ausentes = {x.fuente for x in p.problemas if x.tipo == "archivo_ausente"}
    assert ausentes == set(esquema.FUENTES) | {"maze_layouts"}


def test_columna_faltante_se_reporta(tmp_path):
    df = pd.DataFrame({c: ["1"] for c in esquema.GAMES.columnas})
    df.drop(columns=["estrategia"]).to_csv(tmp_path / "games.csv", index=False)
    out, problemas = cargar_csv(tmp_path, esquema.GAMES)
    assert out is not None          # falta una columna no clave: usable con aviso
    assert any(x.tipo == "columnas_faltantes" for x in problemas)


def test_clave_faltante_invalida_la_fuente(tmp_path):
    df = pd.DataFrame({c: ["1"] for c in esquema.GAMES.columnas})
    df.drop(columns=["partida_id"]).to_csv(tmp_path / "games.csv", index=False)
    out, problemas = cargar_csv(tmp_path, esquema.GAMES)
    assert out is None
    assert any("clave logica" in x.detalle for x in problemas)


def test_json_corrupto_se_reporta(tmp_path):
    for f in esquema.FUENTES.values():
        pd.DataFrame({c: ["1"] for c in f.columnas}).to_csv(tmp_path / f.archivo, index=False)
    (tmp_path / esquema.ARCHIVO_MAPAS).write_text("{ esto no es json", encoding="utf-8")
    p = cargar_paquete(tmp_path)
    assert p.mapas == {}
    assert any(x.tipo == "json_invalido" for x in p.problemas)


def test_mapa_con_dimensiones_malas_se_reporta(tmp_path):
    for f in esquema.FUENTES.values():
        pd.DataFrame({c: ["1"] for c in f.columnas}).to_csv(tmp_path / f.archivo, index=False)
    malo = {"version": 1, "coordenadas": "xy", "mapas": [{
        "mapa_id": "M01", "ancho": 15, "alto": 13,
        "filas": ["#" * 15] * 12,          # 12 filas en lugar de 13
        "inicio_pacman": [1, 1],
        "inicio_fantasmas": {f: [1, 1] for f in esquema.FANTASMAS},
        "pildoras": [[1, 1]] * 4}]}
    (tmp_path / esquema.ARCHIVO_MAPAS).write_text(json.dumps(malo), encoding="utf-8")
    p = cargar_paquete(tmp_path)
    assert "M01" not in p.mapas
    assert any(x.tipo == "mapa_invalido" for x in p.problemas)


def test_hashes_cubren_todos_los_archivos(dir_raw):
    h = hashes_raw(dir_raw)
    assert esquema.ARCHIVO_MAPAS in h
    for f in esquema.FUENTES.values():
        assert f.archivo in h
        assert len(h[f.archivo]) == 64


def test_hashes_son_estables(dir_raw):
    assert hashes_raw(dir_raw) == hashes_raw(dir_raw)
