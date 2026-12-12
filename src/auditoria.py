"""Auditoria del paquete de datos: estado real frente al diccionario.

Requisito A.2 del enunciado: detectar nulos, duplicados, tipos incompatibles,
categorias invalidas, valores imposibles y discrepancias entre fuentes. Aqui
NO se corrige nada; corregir es la fase 2. Separar medir de corregir es lo que
permite entregar el reporte antes/despues que exige la rubrica: el "antes" es
exactamente la salida de este modulo.

Distincion que se mantiene en todo el modulo:

  duplicado exacto   -> la fila completa aparece mas de una vez
  colision de clave  -> la clave logica se repite con valores distintos

Son problemas diferentes y se tratan distinto: el primero se elimina sin
perder informacion; el segundo obliga a decidir cual registro sobrevive. La
auditoria tiene que decir cual de los dos es, no solo "hay duplicados".
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from src import esquema
from src.carga import Paquete


@dataclass
class AuditoriaFuente:
    nombre: str
    filas: int
    claves_unicas: int
    duplicados_exactos: int
    colisiones_clave: int
    filas_con_nulo: int
    nulos: dict = field(default_factory=dict)          # columna -> conteo
    violaciones: dict = field(default_factory=dict)    # columna -> conteo
    ejemplos: dict = field(default_factory=dict)       # columna -> valores raros

    @property
    def filas_tras_deduplicar(self) -> int:
        return self.filas - self.duplicados_exactos


def auditar_fuente(df: pd.DataFrame, fuente: esquema.Fuente) -> AuditoriaFuente:
    clave = [c for c in fuente.clave if c in df.columns]

    duplicados_exactos = int(df.duplicated().sum())
    sin_duplicados = df.drop_duplicates()
    claves_unicas = int(len(sin_duplicados.drop_duplicates(subset=clave))) if clave else len(sin_duplicados)
    colisiones_clave = len(sin_duplicados) - claves_unicas

    nulos, violaciones, ejemplos = {}, {}, {}
    for col, dominio in fuente.dominios.items():
        if col not in df.columns:
            continue
        n_nulos = int(df[col].isna().sum())
        if n_nulos:
            nulos[col] = n_nulos
        mal = esquema.violaciones(dominio, df[col])
        n_mal = int(mal.sum())
        if n_mal:
            violaciones[col] = n_mal
            ejemplos[col] = sorted(df.loc[mal, col].dropna().unique().tolist())[:6]

    return AuditoriaFuente(
        nombre=fuente.nombre,
        filas=len(df),
        claves_unicas=claves_unicas,
        duplicados_exactos=duplicados_exactos,
        colisiones_clave=colisiones_clave,
        filas_con_nulo=int(df.isna().any(axis=1).sum()),
        nulos=nulos,
        violaciones=violaciones,
        ejemplos=ejemplos,
    )


def auditar_integridad(paquete: Paquete) -> dict:
    """Integridad referencial y cardinalidades entre fuentes.

    Se audita en las dos direcciones de cada relacion: huerfanos (referencias
    sin padre) y padres sin hijos. El enunciado pide reportar cualquier union
    sin correspondencia, y una union sin correspondencia puede ser de ambos
    tipos.
    """
    t = paquete.tablas
    res = {}

    def ids(nombre):
        return set(t[nombre]["partida_id"].dropna()) if nombre in t else set()

    id_games = ids("games")
    for hijo in ("pacman_states", "ghost_states", "game_events", "game_metadata"):
        id_hijo = ids(hijo)
        res[f"{hijo}_sin_partida"] = len(id_hijo - id_games)
        res[f"partidas_sin_{hijo}"] = len(id_games - id_hijo)

    # ghost_states contra pacman_states por (partida_id, turno): el diccionario
    # declara cuatro fantasmas por estado, asi que cualquier desviacion importa.
    if "ghost_states" in t and "pacman_states" in t:
        est = t["pacman_states"].drop_duplicates(subset=["partida_id", "turno"])
        gh = t["ghost_states"].drop_duplicates(subset=["partida_id", "turno", "fantasma"])
        clave_est = set(map(tuple, est[["partida_id", "turno"]].to_numpy()))
        por_estado = gh.groupby(["partida_id", "turno"]).size()
        clave_gh = set(por_estado.index)

        res["estados_sin_fantasmas"] = len(clave_est - clave_gh)
        res["fantasmas_sin_estado"] = len(clave_gh - clave_est)
        conteo = por_estado.value_counts().to_dict()
        res["distribucion_fantasmas_por_estado"] = {int(k): int(v) for k, v in conteo.items()}
        res["estados_sin_los_cuatro_fantasmas"] = int((por_estado != 4).sum())

    # Discrepancia de mapa_id entre games y pacman_states: el mismo hecho
    # declarado en dos fuentes es el lugar natural de una inconsistencia.
    if "games" in t and "pacman_states" in t:
        g = t["games"].drop_duplicates(subset=["partida_id"])[["partida_id", "mapa_id"]]
        e = t["pacman_states"].drop_duplicates(subset=["partida_id", "turno"])
        m = e.merge(g, on="partida_id", suffixes=("_estado", "_partida"), how="inner")
        res["discrepancia_mapa_id"] = int((m["mapa_id_estado"] != m["mapa_id_partida"]).sum())

    # Eventos mas alla del cierre declarado de la partida.
    if "games" in t and "game_events" in t:
        g = t["games"].drop_duplicates(subset=["partida_id"])[["partida_id", "turnos_finales"]]
        ev = t["game_events"].drop_duplicates().merge(g, on="partida_id", how="inner")
        tf = pd.to_numeric(ev["turnos_finales"], errors="coerce")
        te = pd.to_numeric(ev["turno_evento"], errors="coerce")
        res["eventos_despues_del_cierre"] = int((te > tf).fillna(False).sum())

    return res


def auditar_coordenadas(paquete: Paquete) -> dict:
    """Coordenadas contra el mapa: dentro de rango y sobre celda transitable.

    El enunciado pide expresamente validar coordenadas contra el mapa, no solo
    contra el rango numerico. Una coordenada dentro de 0-14 puede caer sobre
    una pared, y eso es un estado imposible.
    """
    t, mapas = paquete.tablas, paquete.mapas
    res = {}
    if not mapas:
        return res

    transitable = {
        mid: {(x, y)
              for y, fila in enumerate(m["filas"])
              for x, c in enumerate(fila) if c == "."}
        for mid, m in mapas.items()
    }

    def revisar(df, cx, cy, mapa_col, etiqueta):
        d = df.copy()
        d["_x"] = pd.to_numeric(d[cx], errors="coerce")
        d["_y"] = pd.to_numeric(d[cy], errors="coerce")
        presentes = d["_x"].notna() & d["_y"].notna()
        dentro = presentes & d["_x"].between(0, esquema.ANCHO_MAPA - 1) \
                           & d["_y"].between(0, esquema.ALTO_MAPA - 1)
        res[f"{etiqueta}_coordenada_nula"] = int((~presentes).sum())
        res[f"{etiqueta}_fuera_de_rango"] = int((presentes & ~dentro).sum())

        sub = d[dentro]
        if mapa_col not in sub.columns:
            return
        pared = 0
        for mid, grupo in sub.groupby(mapa_col):
            libres = transitable.get(mid)
            if libres is None:
                continue
            pares = zip(grupo["_x"].astype(int), grupo["_y"].astype(int))
            pared += sum(1 for p in pares if p not in libres)
        res[f"{etiqueta}_sobre_pared"] = int(pared)

    if "pacman_states" in t:
        revisar(t["pacman_states"].drop_duplicates(),
                "pacman_x", "pacman_y", "mapa_id", "pacman")

    if "ghost_states" in t and "pacman_states" in t:
        mapa_por_partida = (t["pacman_states"]
                            .drop_duplicates(subset=["partida_id"])[["partida_id", "mapa_id"]])
        gh = t["ghost_states"].drop_duplicates().merge(
            mapa_por_partida, on="partida_id", how="left")
        revisar(gh, "ghost_x", "ghost_y", "mapa_id", "fantasmas")

    return res


def auditar_etiqueta(paquete: Paquete) -> dict:
    """Distribucion de la etiqueta. No se modifica: solo se describe."""
    t = paquete.tablas
    if "pacman_states" not in t:
        return {}
    est = t["pacman_states"].drop_duplicates(subset=["partida_id", "turno"])
    conteo = est["pierde_vida"].value_counts(dropna=False)
    total = int(conteo.sum())
    positivos = int(conteo.get("1", 0))
    return {
        "estados": total,
        "positivos": positivos,
        "negativos": int(conteo.get("0", 0)),
        "nulos": int(est["pierde_vida"].isna().sum()),
        "tasa_positiva": round(positivos / total, 4) if total else 0.0,
        "partidas": int(est["partida_id"].nunique()),
    }


def auditar(paquete: Paquete) -> dict:
    """Auditoria completa. Devuelve un diccionario serializable."""
    return {
        "problemas_carga": [str(p) for p in paquete.problemas],
        "hashes_raw": paquete.hashes,
        "fuentes": {n: auditar_fuente(df, esquema.FUENTES[n])
                    for n, df in paquete.tablas.items()},
        "integridad": auditar_integridad(paquete),
        "coordenadas": auditar_coordenadas(paquete),
        "etiqueta": auditar_etiqueta(paquete),
    }
