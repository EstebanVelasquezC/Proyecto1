"""Traduccion de DICCIONARIO.md a estructuras verificables por codigo.

Este modulo es la unica fuente de verdad sobre que columnas se esperan y que
dominio deberia cumplir cada una. Se mantiene aparte de la carga y de la
auditoria para que ambas comparen contra la misma definicion y para que, si el
diccionario cambia, solo se edite un archivo.

El enunciado advierte que los archivos de desarrollo incumplen estos dominios
deliberadamente. Por eso aqui se declara lo ESPERADO: las desviaciones son el
hallazgo de la auditoria, no un error de este modulo.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

ANCHO_MAPA = 15
ALTO_MAPA = 13
TURNO_MAX = 179          # turnos etiquetables: 0-179
TURNO_EVENTO_MAX = 180   # los eventos llegan hasta el cierre de la partida
VENTANA_ETIQUETA = 10

DIRECCIONES = ("N", "S", "O", "E")
FANTASMAS = ("Blinky", "Pinky", "Inky", "Clyde")
MAPAS = ("M01", "M02", "M03", "M04", "M05")


# --------------------------------------------------------------------------
# Dominios
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Dominio:
    """Dominio esperado de una columna.

    tipo:
      categorico  -> el valor debe estar en `valores` (comparacion exacta,
                     sensible a mayusculas y espacios: por eso " EVASIVO "
                     se reporta como violacion y no se normaliza en silencio)
      entero      -> entero, opcionalmente dentro de [minimo, maximo]
      decimal     -> numero real, opcionalmente dentro de [minimo, maximo]
      conjunto_num-> numero real que debe pertenecer a `valores`
      libre       -> sin dominio verificable (texto arbitrario)
    """

    tipo: str
    valores: tuple = field(default=())
    minimo: float | None = None
    maximo: float | None = None
    permite_centinela: tuple = field(default=())
    nota: str = ""


def _es_entero(texto: str) -> bool:
    t = texto.strip()
    if not t:
        return False
    if t[0] in "+-":
        t = t[1:]
    return t.isdigit()


def violaciones(dominio: Dominio, serie: pd.Series) -> pd.Series:
    """Mascara booleana: True donde el valor NO cumple el dominio.

    Los nulos se excluyen (se contabilizan aparte); mezclarlos escondería
    cuantos valores presentes son invalidos.
    """
    presentes = serie.notna()
    mal = pd.Series(False, index=serie.index)

    if dominio.tipo == "libre":
        return mal

    if dominio.tipo == "categorico":
        mal[presentes] = ~serie[presentes].isin(dominio.valores)
        return mal

    texto = serie[presentes].astype(str)

    if dominio.tipo == "entero":
        formato_ok = texto.map(_es_entero)
        num = pd.to_numeric(texto.where(formato_ok), errors="coerce")
        fuera = pd.Series(False, index=texto.index)
        if dominio.minimo is not None:
            fuera |= num < dominio.minimo
        if dominio.maximo is not None:
            fuera |= num > dominio.maximo
        if dominio.permite_centinela:
            fuera &= ~num.isin(dominio.permite_centinela)
        mal[presentes] = (~formato_ok) | fuera.fillna(False)
        return mal

    num = pd.to_numeric(texto, errors="coerce")
    formato_ok = num.notna()
    fuera = pd.Series(False, index=texto.index)
    if dominio.tipo == "conjunto_num":
        fuera = ~num.round(10).isin([round(v, 10) for v in dominio.valores])
    else:
        if dominio.minimo is not None:
            fuera |= num < dominio.minimo
        if dominio.maximo is not None:
            fuera |= num > dominio.maximo
    mal[presentes] = (~formato_ok) | fuera.fillna(False)
    return mal


_ENT = lambda lo=None, hi=None, **kw: Dominio("entero", minimo=lo, maximo=hi, **kw)
_CAT = lambda *vals, **kw: Dominio("categorico", valores=tuple(vals), **kw)


# --------------------------------------------------------------------------
# Esquema por fuente
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Fuente:
    nombre: str
    archivo: str
    clave: tuple          # clave logica segun el diccionario
    dominios: dict        # columna -> Dominio

    @property
    def columnas(self) -> tuple:
        return tuple(self.dominios.keys())


GAMES = Fuente(
    nombre="games",
    archivo="games.csv",
    clave=("partida_id",),
    dominios={
        "partida_id": _ENT(1),
        "mapa_id": _CAT(*MAPAS),
        "estrategia": _CAT("aleatorio", "recolector", "evasivo", "hibrido"),
        "prob_mov_fantasma": Dominio("conjunto_num", valores=(0.50, 0.70, 0.90)),
        "agresividad": Dominio("conjunto_num", valores=(0.55, 0.75, 0.95)),
        "vidas_iniciales": _ENT(3, 3),
        # Campos finales: se cargan para auditarlos, pero quedan PROHIBIDOS
        # como entrada del modelo (seccion B.3 del enunciado).
        "turnos_finales": _ENT(1, 180, nota="campo final: prohibido como predictor"),
        "puntuacion_final": _ENT(0, nota="campo final: prohibido como predictor"),
        "vidas_finales": _ENT(0, 3, nota="campo final: prohibido como predictor"),
        "resultado_final": _CAT("derrota", "victoria", "limite",
                                nota="campo final: prohibido como predictor"),
        "semilla_simulacion": _ENT(nota="metadato tecnico: no es predictor"),
    },
)

PACMAN_STATES = Fuente(
    nombre="pacman_states",
    archivo="pacman_states.csv",
    clave=("partida_id", "turno"),
    dominios={
        "partida_id": _ENT(1),
        "turno": _ENT(0, TURNO_MAX),
        "mapa_id": _CAT(*MAPAS),
        "pacman_x": _ENT(0, ANCHO_MAPA - 1),
        "pacman_y": _ENT(0, ALTO_MAPA - 1),
        "direccion": _CAT(*DIRECCIONES),
        "vidas": _ENT(1, 3),
        "puntuacion": _ENT(0),
        "comida_restante": _ENT(0),
        "pildoras_restantes": _ENT(0, 4),
        "tiempo_poder": _ENT(0, 13),
        # -1 es centinela documentado ("no queda comida"), no un error.
        "dist_comida": _ENT(0, permite_centinela=(-1,),
                            nota="-1 significa que no queda comida"),
        "dist_pildora": _ENT(0, permite_centinela=(-1,),
                             nota="-1 significa que no quedan pildoras"),
        "movimientos_validos": _ENT(1, 4),
        "dist_min_registrada": _ENT(0),
        "fantasmas_cercanos": _ENT(0, 4),
        "poder_activo": _CAT("0", "1"),
        "pierde_vida": _CAT("0", "1", nota="ETIQUETA: no se modifica ni se deriva"),
    },
)

GHOST_STATES = Fuente(
    nombre="ghost_states",
    archivo="ghost_states.csv",
    clave=("partida_id", "turno", "fantasma"),
    dominios={
        "partida_id": _ENT(1),
        "turno": _ENT(0, TURNO_MAX),
        "fantasma": _CAT(*FANTASMAS),
        "ghost_x": _ENT(0, ANCHO_MAPA - 1),
        "ghost_y": _ENT(0, ALTO_MAPA - 1),
        "direccion_fantasma": _CAT(*DIRECCIONES),
        "estado_fantasma": _CAT("normal", "vulnerable"),
    },
)

GAME_EVENTS = Fuente(
    nombre="game_events",
    archivo="game_events.csv",
    clave=("partida_id", "evento_id"),
    dominios={
        "partida_id": _ENT(1),
        "turno_evento": _ENT(1, TURNO_EVENTO_MAX),
        "evento_id": _ENT(1),
        "evento": _CAT("comida", "poder", "fantasma_comido", "muerte", "victoria"),
        "actor": _CAT("Pacman", *FANTASMAS),
        "valor": _ENT(),
    },
)

GAME_METADATA = Fuente(
    nombre="game_metadata",
    archivo="game_metadata.csv",
    clave=("partida_id",),
    dominios={
        "partida_id": _ENT(1),
        # El diccionario declara que nada de esto afecta las transiciones del
        # juego. Se integra para descartarlo con evidencia, no por intuicion.
        "tema_visual": _CAT("azul", "clasico", "neon"),
        "volumen": _ENT(0, 100),
        "resolucion": _CAT("720p", "1080p", "1440p"),
        "control": _CAT("teclado", "mando"),
        "codigo_sesion": _ENT(100000, 999999),
        "ruido_aleatorio": Dominio("decimal", minimo=0.0, maximo=1.0),
        "idioma": _CAT("es", "en", "pt"),
    },
)

FUENTES = {f.nombre: f for f in (GAMES, PACMAN_STATES, GHOST_STATES,
                                 GAME_EVENTS, GAME_METADATA)}

ARCHIVO_MAPAS = "maze_layouts.json"

# Columnas que nunca pueden alimentar al modelo. La prueba test_fuga.py de la
# fase 2 falla si cualquiera de estas llega a la matriz de entrada.
COLUMNAS_PROHIBIDAS = (
    "pierde_vida",
    "turnos_finales",
    "puntuacion_final",
    "vidas_finales",
    "resultado_final",
    "semilla_simulacion",
)
