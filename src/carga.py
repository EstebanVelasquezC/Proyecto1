"""Carga masiva del paquete de desarrollo con validacion estructural.

Requisito A del enunciado: la aplicacion debe permitir la carga masiva de los
CSV UTF-8 y del JSON, conservar una copia sin modificaciones de los archivos
de entrada, validar su estructura y reportar errores de carga.

Dos decisiones de diseno que se sostienen en la auditoria:

1. Todo CSV se lee con dtype=str. Si se dejara inferir el tipo, pandas
   convertiria "0.50" en 0.5 y mezclaria enteros con texto en las columnas
   alteradas, de modo que el estado original dejaria de ser observable. Leer
   como texto mantiene la fase 1 (auditar) separada de la fase 2 (limpiar):
   aqui nada se corrige, solo se mide.

2. Un archivo defectuoso no interrumpe la carga. Cada problema se acumula en
   una lista de ProblemaCarga y se reporta; la aplicacion sigue con las
   fuentes que si cargaron. El enunciado pide reportar los errores de carga,
   no abortar ante el primero.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from src import esquema


@dataclass
class ProblemaCarga:
    fuente: str
    tipo: str      # archivo_ausente | archivo_vacio | error_parseo |
                   # columnas_faltantes | columnas_extra | orden_columnas |
                   # json_invalido | mapa_invalido
    detalle: str

    def __str__(self) -> str:
        return f"[{self.fuente}] {self.tipo}: {self.detalle}"


@dataclass
class Paquete:
    """Resultado de la carga. `tablas` solo contiene fuentes que cargaron."""

    tablas: dict = field(default_factory=dict)
    mapas: dict = field(default_factory=dict)
    problemas: list = field(default_factory=list)
    hashes: dict = field(default_factory=dict)

    @property
    def completo(self) -> bool:
        return (set(self.tablas) == set(esquema.FUENTES)
                and len(self.mapas) == len(esquema.MAPAS))


def sha256_archivo(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as fh:
        for bloque in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def hashes_raw(dir_raw: Path) -> dict:
    """Huella de cada archivo de entrada.

    Es la prueba verificable de que la copia de data/raw/ no se modifico. Se
    registra en la bitacora al inicio y se vuelve a calcular antes de entregar.
    """
    return {r.name: sha256_archivo(r)
            for r in sorted(Path(dir_raw).iterdir()) if r.is_file()}


def cargar_csv(dir_raw: Path, fuente: esquema.Fuente) -> tuple:
    """Lee una fuente CSV y valida su estructura. Devuelve (df | None, problemas)."""
    problemas = []
    ruta = Path(dir_raw) / fuente.archivo

    if not ruta.exists():
        problemas.append(ProblemaCarga(fuente.nombre, "archivo_ausente", str(ruta)))
        return None, problemas

    try:
        df = pd.read_csv(ruta, dtype=str, encoding="utf-8")
    except pd.errors.EmptyDataError:
        problemas.append(ProblemaCarga(fuente.nombre, "archivo_vacio",
                                       "el archivo no tiene contenido"))
        return None, problemas
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        problemas.append(ProblemaCarga(fuente.nombre, "error_parseo", str(exc)))
        return None, problemas

    esperadas = list(fuente.columnas)
    recibidas = list(df.columns)

    faltantes = [c for c in esperadas if c not in recibidas]
    extra = [c for c in recibidas if c not in esperadas]
    if faltantes:
        problemas.append(ProblemaCarga(fuente.nombre, "columnas_faltantes",
                                       ", ".join(faltantes)))
    if extra:
        problemas.append(ProblemaCarga(fuente.nombre, "columnas_extra",
                                       ", ".join(extra)))
    if not faltantes and not extra and recibidas != esperadas:
        problemas.append(ProblemaCarga(
            fuente.nombre, "orden_columnas",
            f"orden recibido {recibidas} difiere del diccionario"))

    if len(df) == 0:
        problemas.append(ProblemaCarga(fuente.nombre, "archivo_vacio",
                                       "cabecera presente, cero filas"))

    # Si falta una columna clave la fuente no es utilizable: se reporta y se
    # descarta, porque sin clave no hay trazabilidad ni integracion posible.
    if any(c in faltantes for c in fuente.clave):
        problemas.append(ProblemaCarga(
            fuente.nombre, "columnas_faltantes",
            f"falta parte de la clave logica {fuente.clave}: fuente inutilizable"))
        return None, problemas

    return df, problemas


def cargar_mapas(dir_raw: Path) -> tuple:
    """Lee maze_layouts.json y valida cada mapa contra el diccionario."""
    problemas = []
    ruta = Path(dir_raw) / esquema.ARCHIVO_MAPAS

    if not ruta.exists():
        problemas.append(ProblemaCarga("maze_layouts", "archivo_ausente", str(ruta)))
        return {}, problemas

    try:
        bruto = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        problemas.append(ProblemaCarga("maze_layouts", "json_invalido", str(exc)))
        return {}, problemas

    if not isinstance(bruto, dict) or "mapas" not in bruto:
        problemas.append(ProblemaCarga("maze_layouts", "json_invalido",
                                       "falta la clave 'mapas'"))
        return {}, problemas

    mapas = {}
    for i, mapa in enumerate(bruto.get("mapas", [])):
        mid = mapa.get("mapa_id", f"<sin id #{i}>")
        fallas = []

        filas = mapa.get("filas")
        if not isinstance(filas, list) or len(filas) != esquema.ALTO_MAPA:
            fallas.append(f"se esperaban {esquema.ALTO_MAPA} filas, "
                          f"llegaron {len(filas) if isinstance(filas, list) else 'nada'}")
        else:
            anchos = {len(f) for f in filas}
            if anchos != {esquema.ANCHO_MAPA}:
                fallas.append(f"anchos de fila irregulares: {sorted(anchos)}")
            invalidos = {c for f in filas for c in f} - {"#", "."}
            if invalidos:
                fallas.append(f"caracteres no reconocidos: {sorted(invalidos)}")

        if mapa.get("ancho") != esquema.ANCHO_MAPA or mapa.get("alto") != esquema.ALTO_MAPA:
            fallas.append(f"ancho/alto declarados {mapa.get('ancho')}x{mapa.get('alto')}")

        pildoras = mapa.get("pildoras")
        if not isinstance(pildoras, list) or len(pildoras) != 4:
            fallas.append("se esperaban cuatro pildoras")

        inicio_f = mapa.get("inicio_fantasmas")
        if not isinstance(inicio_f, dict) or set(inicio_f) != set(esquema.FANTASMAS):
            fallas.append("inicio_fantasmas no cubre los cuatro fantasmas")

        if mapa.get("inicio_pacman") is None:
            fallas.append("falta inicio_pacman")

        if fallas:
            problemas.append(ProblemaCarga("maze_layouts", "mapa_invalido",
                                           f"{mid}: " + "; ".join(fallas)))
        else:
            mapas[mid] = mapa

    faltantes = [m for m in esquema.MAPAS if m not in mapas]
    if faltantes:
        problemas.append(ProblemaCarga("maze_layouts", "mapa_invalido",
                                       f"mapas ausentes o invalidos: {faltantes}"))
    return mapas, problemas


def cargar_paquete(dir_raw: str | Path) -> Paquete:
    """Carga masiva de las seis entradas. Nunca lanza por un archivo malo."""
    dir_raw = Path(dir_raw)
    paquete = Paquete()

    if not dir_raw.exists():
        paquete.problemas.append(ProblemaCarga(
            "paquete", "archivo_ausente", f"no existe el directorio {dir_raw}"))
        return paquete

    paquete.hashes = hashes_raw(dir_raw)

    for nombre, fuente in esquema.FUENTES.items():
        df, problemas = cargar_csv(dir_raw, fuente)
        paquete.problemas.extend(problemas)
        if df is not None:
            paquete.tablas[nombre] = df

    mapas, problemas = cargar_mapas(dir_raw)
    paquete.mapas = mapas
    paquete.problemas.extend(problemas)

    return paquete
