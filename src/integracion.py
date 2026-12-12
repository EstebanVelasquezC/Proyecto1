"""Integracion de las seis fuentes en un estado por fila.

Requisito A.1 del enunciado. Tres reglas que condicionan todo el modulo:

  - Deduplicar ANTES de combinar. Si se une primero, cada duplicado de
    ghost_states se multiplica por cada duplicado de pacman_states y el
    conteo final deja de tener sentido.
  - Los cuatro fantasmas pasan a un estado por fila (formato ancho). Unirlos
    en formato largo multiplicaria por cuatro las observaciones.
  - Los eventos se agregan de forma acumulativa hasta t. El enunciado
    advierte expresamente contra unir fantasmas y eventos como producto
    cartesiano, que es lo que ocurre si se hacen dos merge seguidos sobre
    (partida_id, turno) con tablas de distinta granularidad.

Nada se limpia aqui. La integracion trabaja sobre los valores tal como
llegaron; corregirlos es la fase 2. Lo unico que se elimina son duplicados
exactos, porque una fila identica repetida no aporta informacion y su
eliminacion no exige ningun criterio discutible.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from src import esquema
from src.carga import Paquete

# Atributos de partida observables desde el inicio. Se excluyen a proposito
# los campos finales (turnos_finales, puntuacion_final, vidas_finales,
# resultado_final) y la semilla: el enunciado los prohibe como entrada y no
# tiene sentido arrastrarlos hasta el dataset de modelado.
COLUMNAS_PARTIDA = ("partida_id", "mapa_id", "estrategia",
                    "prob_mov_fantasma", "agresividad", "vidas_iniciales")

EVENTOS = ("comida", "poder", "fantasma_comido", "muerte", "victoria")


@dataclass
class ReporteIntegracion:
    deduplicacion: dict = field(default_factory=dict)
    estados_entrada: int = 0
    estados_salida: int = 0
    estados_descartados: int = 0
    uniones_sin_correspondencia: dict = field(default_factory=dict)
    nulos_heredados: dict = field(default_factory=dict)
    columnas: int = 0
    notas: list = field(default_factory=list)


def deduplicar(df: pd.DataFrame, clave: tuple, nombre: str) -> tuple:
    """Elimina duplicados exactos y reporta si queda alguna clave repetida.

    Una colision de clave que sobreviva a la deduplicacion exacta es un
    problema distinto: dos registros que dicen cosas diferentes del mismo
    hecho. Este modulo no elige entre ellos, lo reporta para que la decision
    quede documentada en la fase 2.
    """
    n0 = len(df)
    out = df.drop_duplicates()
    exactos = n0 - len(out)

    presentes = [c for c in clave if c in out.columns]
    colisiones = int(out.duplicated(subset=presentes).sum()) if presentes else 0

    info = {"filas_entrada": n0, "duplicados_exactos": exactos,
            "filas_salida": len(out), "colisiones_clave_restantes": colisiones}
    return out, info


def pivotar_fantasmas(ghosts: pd.DataFrame) -> pd.DataFrame:
    """Cuatro filas por estado -> una fila por estado con columnas por fantasma.

    Se usa pivot sobre la identidad del fantasma. Si una identidad faltara en
    algun estado, su columna queda nula y el imputador de la fase 2 lo trata;
    no se inventa una posicion.
    """
    g = ghosts.copy()
    g["fantasma"] = g["fantasma"].astype(str)

    piezas = []
    for col, sufijo in (("ghost_x", "x"), ("ghost_y", "y"),
                        ("direccion_fantasma", "dir"), ("estado_fantasma", "estado")):
        ancho = g.pivot_table(index=["partida_id", "turno"], columns="fantasma",
                              values=col, aggfunc="first")
        ancho.columns = [f"{f.lower()}_{sufijo}" for f in ancho.columns]
        piezas.append(ancho)

    return pd.concat(piezas, axis=1).reset_index()


def caracteristicas_eventos(eventos: pd.DataFrame, estados: pd.DataFrame) -> pd.DataFrame:
    """Historia acumulada de eventos hasta t, sin multiplicar observaciones.

    LEEME.md: "Los eventos con turno_evento <= t ya sucedieron cuando se
    observa el estado t". Por eso la suma acumulada hasta t inclusive es
    informacion observable y legitima.

    Conviene dejar claro por que `ev_muertes_previas` no es fuga, porque a
    primera vista lo parece: la etiqueta mira hacia adelante, de t+1 a t+10;
    esta variable mira hacia atras, de 0 a t. No comparten ni un turno.
    """
    ev = eventos.copy()
    ev["turno_evento"] = pd.to_numeric(ev["turno_evento"], errors="coerce")
    ev = ev.dropna(subset=["turno_evento"])
    ev["turno_evento"] = ev["turno_evento"].astype(int)

    conteos = (ev.assign(n=1)
                 .pivot_table(index=["partida_id", "turno_evento"], columns="evento",
                              values="n", aggfunc="sum", fill_value=0)
                 .reset_index())
    for e in EVENTOS:
        if e not in conteos.columns:
            conteos[e] = 0

    # Rejilla completa de turnos por partida, para que la suma acumulada quede
    # definida tambien en los turnos sin eventos (que no tienen fila propia).
    est = estados[["partida_id", "turno"]].copy()
    est["turno"] = pd.to_numeric(est["turno"], errors="coerce")
    est = est.dropna(subset=["turno"])
    est["turno"] = est["turno"].astype(int)

    topes = est.groupby("partida_id")["turno"].max()
    if len(conteos):
        topes = topes.combine(
            conteos.groupby("partida_id")["turno_evento"].max(),
            max, fill_value=0)

    rejilla = (topes.rename("tope").reset_index()
               .assign(turno=lambda d: d["tope"].astype(int).map(lambda t: range(t + 1)))
               .explode("turno")[["partida_id", "turno"]])
    rejilla["turno"] = rejilla["turno"].astype(int)

    rejilla = rejilla.merge(
        conteos.rename(columns={"turno_evento": "turno"}),
        on=["partida_id", "turno"], how="left")
    rejilla[list(EVENTOS)] = rejilla[list(EVENTOS)].fillna(0).astype(int)
    rejilla = rejilla.sort_values(["partida_id", "turno"])

    acum = rejilla.groupby("partida_id")[list(EVENTOS)].cumsum()
    for e in EVENTOS:
        rejilla[f"ev_{e}_previos"] = acum[e]

    # Turnos transcurridos desde la ultima muerte: -1 si no ha habido ninguna.
    # Se rellena con -1 ANTES del cummax: con NaN, cummax deja NaN en los
    # turnos sin muerte y la variable sale vacia incluso en partidas que ya
    # registraron muertes.
    turno_muerte = rejilla["turno"].where(rejilla["muerte"] > 0, -1)
    ultima = turno_muerte.groupby(rejilla["partida_id"]).cummax()
    rejilla["ev_turnos_desde_muerte"] = (rejilla["turno"] - ultima).where(ultima >= 0, -1).astype(int)

    salida = [c for c in rejilla.columns if c.startswith("ev_")]
    return rejilla[["partida_id", "turno"] + salida]


def integrar(paquete: Paquete) -> tuple:
    """Devuelve (dataset integrado, ReporteIntegracion)."""
    rep = ReporteIntegracion()
    limpias = {}

    for nombre, df in paquete.tablas.items():
        fuente = esquema.FUENTES[nombre]
        dedup, info = deduplicar(df, fuente.clave, nombre)
        limpias[nombre] = dedup
        rep.deduplicacion[nombre] = info

    # Unica conversion de tipo de la fase 1, y es deliberada: las columnas de
    # la clave logica (partida_id, turno, evento_id) pasan a entero. La
    # auditoria confirma que no tienen nulos ni violaciones de dominio en
    # ninguna fuente, y la clave debe ser comparable y ordenable para unir y
    # para acumular eventos por turno. Todo lo demas sigue como texto hasta la
    # fase 2. La conversion se verifica: si perdiera un solo valor, falla.
    for nombre, df in limpias.items():
        for col in ("partida_id", "turno", "evento_id"):
            if col not in df.columns:
                continue
            convertido = pd.to_numeric(df[col], errors="coerce").astype("Int64")
            perdidos = int(convertido.isna().sum() - df[col].isna().sum())
            if perdidos:
                raise ValueError(
                    f"{nombre}.{col}: {perdidos} valores de la clave no son enteros; "
                    "no se puede normalizar la clave sin decidir que hacer con ellos")
            df[col] = convertido
        limpias[nombre] = df
    rep.notas.append(
        "Las columnas de clave (partida_id, turno, evento_id) se convierten a "
        "entero en esta fase porque la auditoria confirma 0 nulos y 0 violaciones "
        "en ellas, y la clave debe ser ordenable para acumular eventos. El resto "
        "de las columnas permanece como texto: convertirlas exigiria decidir antes "
        "que hacer con los valores alterados, y eso es fase 2.")

    estados = limpias["pacman_states"]
    rep.estados_entrada = len(estados)

    # Espina dorsal: un estado por fila, clave (partida_id, turno).
    base = estados.copy()

    # Cada union se hace con indicator para poder distinguir "la clave no tuvo
    # correspondencia" de "la correspondencia existe pero el valor es nulo".
    # Son dos problemas distintos y confundirlos invalidaria el reporte.
    sin_corresp = {}

    def unir(izq, der, on, etiqueta, validate):
        res = izq.merge(der, on=on, how="left", validate=validate, indicator="_u")
        sin_corresp[etiqueta] = int((res["_u"] != "both").sum())
        return res.drop(columns="_u")

    partidas = limpias["games"][[c for c in COLUMNAS_PARTIDA
                                 if c in limpias["games"].columns]]
    # mapa_id vive en games y en pacman_states. La auditoria confirma que
    # coinciden en los 138,234 estados, asi que se conserva el de la espina
    # dorsal y se descarta la copia: es una de las columnas redundantes que
    # advierte el enunciado. La verificacion se repite aqui y falla si deja
    # de cumplirse, para no descartar informacion a ciegas.
    comprobacion = base[["partida_id", "mapa_id"]].merge(
        partidas[["partida_id", "mapa_id"]], on="partida_id",
        how="left", suffixes=("_estado", "_partida"))
    discrepancias = int((comprobacion["mapa_id_estado"]
                         != comprobacion["mapa_id_partida"]).sum())
    if discrepancias:
        raise ValueError(
            f"mapa_id discrepa entre games y pacman_states en {discrepancias} "
            "estados: hay que resolver la inconsistencia antes de descartar la columna")
    partidas = partidas.drop(columns=["mapa_id"])
    rep.notas.append(
        "mapa_id estaba duplicado en games y en pacman_states y coincide en los "
        f"{len(base):,} estados (0 discrepancias). Se conserva el de pacman_states "
        "y se descarta la copia de games por redundante.")

    base = unir(base, partidas, "partida_id", "sin_atributos_de_partida", "many_to_one")

    fantasmas = pivotar_fantasmas(limpias["ghost_states"])
    base = unir(base, fantasmas, ["partida_id", "turno"], "sin_fantasmas", "one_to_one")

    meta = limpias["game_metadata"]
    base = unir(base, meta, "partida_id", "sin_metadatos", "many_to_one")

    ev = caracteristicas_eventos(limpias["game_events"], estados)
    ev["turno"] = ev["turno"].astype("Int64")
    base = unir(base, ev, ["partida_id", "turno"], "sin_historia_de_eventos", "one_to_one")

    rep.uniones_sin_correspondencia = sin_corresp
    # Nulos heredados: la clave si tuvo correspondencia, pero el valor de
    # origen venia vacio. Es trabajo de la fase 2, no un fallo de integracion.
    rep.nulos_heredados = {
        c: int(base[c].isna().sum())
        for c in base.columns if base[c].isna().any()
    }

    rep.estados_salida = len(base)
    rep.estados_descartados = rep.estados_entrada - rep.estados_salida
    rep.columnas = len(base.columns)
    rep.notas.append(
        "En esta fase no se descarta ningun estado por calidad: descartar exige "
        "un criterio de limpieza, que corresponde a la fase 2. Lo unico eliminado "
        "son duplicados exactos de fila.")
    rep.notas.append(
        "Los campos finales de partida (turnos_finales, puntuacion_final, "
        "vidas_finales, resultado_final) y semilla_simulacion no se incorporan: "
        "estan prohibidos como entrada y arrastrarlos solo crearia riesgo de fuga.")

    return base, rep
