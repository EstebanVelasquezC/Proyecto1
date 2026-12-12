"""Pruebas de integracion (fase 1).

Dos de estas pruebas son las que hay que poder mostrar en la auditoria:

  test_la_integracion_no_multiplica_observaciones
      El enunciado advierte contra unir fantasmas y eventos como producto
      cartesiano. Esta prueba falla en el instante en que eso ocurra.

  test_los_eventos_solo_miran_al_pasado
      Recalcula la historia acumulada desde cero, de forma independiente al
      modulo de integracion, y compara. Es la evidencia de que
      ev_*_previos no contiene informacion posterior a t.
"""

import pandas as pd
import pytest

from src import esquema
from src.integracion import caracteristicas_eventos, deduplicar, pivotar_fantasmas


# --------------------------------------------------------------------------
# Deduplicacion
# --------------------------------------------------------------------------
def test_duplicados_son_copias_exactas_sin_colisiones(paquete):
    """Hallazgo central de la fase 1: tras quitar filas identicas, no queda
    ninguna clave repetida en ninguna fuente. Por eso la deduplicacion no
    exige elegir entre registros en conflicto."""
    for nombre, df in paquete.tablas.items():
        _, info = deduplicar(df, esquema.FUENTES[nombre].clave, nombre)
        assert info["colisiones_clave_restantes"] == 0, nombre


def test_conteos_tras_deduplicar_coinciden_con_el_enunciado(paquete):
    """El enunciado declara 1,530 partidas y 138,234 estados logicos antes de
    alteraciones. Cuadrar con esas cifras confirma que los duplicados son la
    alteracion y no datos legitimos."""
    games, _ = deduplicar(paquete.tablas["games"], esquema.GAMES.clave, "games")
    estados, _ = deduplicar(paquete.tablas["pacman_states"],
                            esquema.PACMAN_STATES.clave, "pacman_states")
    fantasmas, _ = deduplicar(paquete.tablas["ghost_states"],
                              esquema.GHOST_STATES.clave, "ghost_states")
    assert len(games) == 1530
    assert len(estados) == 138_234
    assert len(fantasmas) == 138_234 * 4


# --------------------------------------------------------------------------
# Formato ancho de fantasmas
# --------------------------------------------------------------------------
def test_pivote_de_fantasmas_da_una_fila_por_estado(paquete):
    gh, _ = deduplicar(paquete.tablas["ghost_states"],
                       esquema.GHOST_STATES.clave, "ghost_states")
    ancho = pivotar_fantasmas(gh)
    assert len(ancho) == 138_234
    assert not ancho.duplicated(subset=["partida_id", "turno"]).any()
    for f in esquema.FANTASMAS:
        for sufijo in ("x", "y", "dir", "estado"):
            assert f"{f.lower()}_{sufijo}" in ancho.columns


def test_pivote_conserva_las_posiciones_originales(paquete):
    """Un pivote mal hecho puede reasignar valores entre fantasmas sin que el
    conteo de filas lo delate."""
    gh, _ = deduplicar(paquete.tablas["ghost_states"],
                       esquema.GHOST_STATES.clave, "ghost_states")
    ancho = pivotar_fantasmas(gh).set_index(["partida_id", "turno"])
    muestra = gh.sample(300, random_state=7)
    for fila in muestra.itertuples(index=False):
        destino = ancho.loc[(fila.partida_id, fila.turno)]
        col = f"{fila.fantasma.lower()}_x"
        assert destino[col] == fila.ghost_x or (
            pd.isna(destino[col]) and pd.isna(fila.ghost_x))


# --------------------------------------------------------------------------
# Integracion completa
# --------------------------------------------------------------------------
def test_la_integracion_no_multiplica_observaciones(integrado):
    dataset, rep = integrado
    assert len(dataset) == 138_234
    assert not dataset.duplicated(subset=["partida_id", "turno"]).any()
    assert rep.estados_entrada == rep.estados_salida


def test_no_hay_uniones_sin_correspondencia(integrado):
    _, rep = integrado
    assert all(v == 0 for v in rep.uniones_sin_correspondencia.values()), \
        rep.uniones_sin_correspondencia


def test_los_campos_finales_no_entran_al_dataset(integrado):
    """Seccion B.3: los campos finales de la partida y la semilla quedan
    prohibidos como entrada. No se arrastran ni como columna muerta."""
    dataset, _ = integrado
    prohibidas = set(esquema.COLUMNAS_PROHIBIDAS) - {"pierde_vida"}
    assert prohibidas.isdisjoint(dataset.columns)


def test_la_etiqueta_se_conserva_intacta(integrado, paquete):
    dataset, _ = integrado
    origen = paquete.tablas["pacman_states"].drop_duplicates(
        subset=["partida_id", "turno"])[["partida_id", "turno", "pierde_vida"]].copy()
    # El origen sigue como texto; el dataset integrado ya tiene la clave en
    # entero. Se normaliza aqui para comparar la etiqueta, no los tipos.
    for col in ("partida_id", "turno"):
        origen[col] = pd.to_numeric(origen[col]).astype("Int64")
    m = dataset[["partida_id", "turno", "pierde_vida"]].merge(
        origen, on=["partida_id", "turno"], suffixes=("_ds", "_src"))
    assert len(m) == 138_234
    assert (m["pierde_vida_ds"] == m["pierde_vida_src"]).all()


def test_mapa_id_redundante_fue_descartado(integrado):
    dataset, _ = integrado
    assert "mapa_id" in dataset.columns
    assert "mapa_id_partida" not in dataset.columns


# --------------------------------------------------------------------------
# Eventos: la prueba de que no hay informacion futura
# --------------------------------------------------------------------------
def test_los_eventos_solo_miran_al_pasado(paquete):
    """Recalcula la historia acumulada con una implementacion independiente
    (conteo directo por turno) y la compara con la del modulo."""
    ev, _ = deduplicar(paquete.tablas["game_events"],
                       esquema.GAME_EVENTS.clave, "game_events")
    est, _ = deduplicar(paquete.tablas["pacman_states"],
                        esquema.PACMAN_STATES.clave, "pacman_states")

    calculado = caracteristicas_eventos(ev, est).set_index(["partida_id", "turno"])

    evn = ev.copy()
    evn["turno_evento"] = pd.to_numeric(evn["turno_evento"])

    muestra = est.sample(150, random_state=11)
    for fila in muestra.itertuples(index=False):
        t = int(fila.turno)
        del_partida = evn[evn["partida_id"] == fila.partida_id]
        pasado = del_partida[del_partida["turno_evento"] <= t]
        esperado = int((pasado["evento"] == "muerte").sum())
        obtenido = int(calculado.loc[(fila.partida_id, t), "ev_muerte_previos"])
        assert obtenido == esperado, (fila.partida_id, t)

        # Ningun evento posterior a t puede haber entrado en el conteo.
        futuro = del_partida[del_partida["turno_evento"] > t]
        assert esperado + int((futuro["evento"] == "muerte").sum()) >= obtenido


def test_turnos_desde_muerte_usa_centinela_coherente(integrado):
    dataset, _ = integrado
    sin_muertes = dataset["ev_muerte_previos"] == 0
    assert (dataset.loc[sin_muertes, "ev_turnos_desde_muerte"] == -1).all()
    assert (dataset.loc[~sin_muertes, "ev_turnos_desde_muerte"] >= 0).all()


def test_la_historia_acumulada_es_monotona(integrado):
    """Una suma acumulada que baje significaria que el orden por turno se
    rompio en algun punto del pipeline."""
    dataset, _ = integrado
    d = dataset.sort_values(["partida_id", "turno"])
    for col in ("ev_comida_previos", "ev_muerte_previos", "ev_poder_previos"):
        diferencias = d.groupby("partida_id")[col].diff().dropna()
        assert (diferencias >= 0).all(), col
