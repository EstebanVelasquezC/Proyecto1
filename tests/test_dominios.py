"""Pruebas del validador de dominios.

La auditoria entera se apoya en `esquema.violaciones`. Si esa funcion se
equivoca, todo el reporte antes/despues queda invalidado, asi que se prueba
cada caso que aparece realmente en los datos.
"""

import pandas as pd

from src import esquema


def _mal(dominio, valores):
    return esquema.violaciones(dominio, pd.Series(valores)).tolist()


def test_categorico_es_sensible_a_espacios_y_mayusculas():
    d = esquema.GAMES.dominios["estrategia"]
    assert _mal(d, ["evasivo", " EVASIVO ", "EVASIVO", "evasivo "]) == \
        [False, True, True, True]


def test_nulos_no_cuentan_como_violacion():
    d = esquema.PACMAN_STATES.dominios["vidas"]
    assert _mal(d, [None, "2"]) == [False, False]


def test_sufijo_de_texto_en_numero_es_violacion():
    d = esquema.PACMAN_STATES.dominios["tiempo_poder"]
    assert _mal(d, ["5", "5 turnos", "0 turnos"]) == [False, True, True]


def test_centinela_menos_uno_es_valido_en_dist_comida():
    """El enunciado avisa que -1 significa "no queda comida" y no es un error.
    Confundirlo con un valor imposible seria imputar un hecho real."""
    d = esquema.PACMAN_STATES.dominios["dist_comida"]
    assert _mal(d, ["-1", "0", "7", "-2"]) == [False, False, False, True]


def test_centinela_con_sufijo_sigue_siendo_violacion():
    """-1 es valido; "-1 bloques" no lo es: el valor es correcto pero el
    formato no, y hay que corregirlo antes de poder leerlo como centinela."""
    d = esquema.PACMAN_STATES.dominios["dist_pildora"]
    assert _mal(d, ["-1", "-1 bloques"]) == [False, True]


def test_valores_imposibles_fuera_de_rango():
    assert _mal(esquema.PACMAN_STATES.dominios["pacman_x"], ["0", "14", "999"]) == \
        [False, False, True]
    assert _mal(esquema.PACMAN_STATES.dominios["vidas"], ["1", "3", "-5"]) == \
        [False, False, True]
    assert _mal(esquema.PACMAN_STATES.dominios["movimientos_validos"], ["4", "8"]) == \
        [False, True]


def test_conjunto_numerico_rechaza_valor_fuera_del_conjunto():
    d = esquema.GAMES.dominios["prob_mov_fantasma"]
    assert _mal(d, ["0.5", "0.70", "0.9", "1.5", "0.6"]) == \
        [False, False, False, True, True]


def test_booleano_textual_es_violacion():
    d = esquema.PACMAN_STATES.dominios["poder_activo"]
    assert _mal(d, ["0", "1", "Si", "No"]) == [False, False, True, True]


def test_la_etiqueta_solo_admite_cero_y_uno():
    d = esquema.PACMAN_STATES.dominios["pierde_vida"]
    assert _mal(d, ["0", "1", "2", ""]) == [False, False, True, True]
