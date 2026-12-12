"""Generacion de reportes de auditoria e integracion en Markdown y CSV.

El reporte se genera por codigo a partir de los datos, no se escribe a mano:
asi el "antes" del reporte antes/despues que exige la rubrica es reproducible
y vuelve a salir igual si se repite la corrida.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src import esquema


def tabla_fuentes(auditoria: dict) -> pd.DataFrame:
    filas = []
    for nombre, a in auditoria["fuentes"].items():
        filas.append({
            "fuente": nombre,
            "clave_logica": " + ".join(esquema.FUENTES[nombre].clave),
            "filas": a.filas,
            "duplicados_exactos": a.duplicados_exactos,
            "filas_tras_deduplicar": a.filas_tras_deduplicar,
            "claves_unicas": a.claves_unicas,
            "colisiones_clave": a.colisiones_clave,
            "columnas_con_nulos": len(a.nulos),
            "nulos_totales": sum(a.nulos.values()),
            "columnas_con_violaciones": len(a.violaciones),
            "violaciones_totales": sum(a.violaciones.values()),
        })
    return pd.DataFrame(filas)


def tabla_columnas(auditoria: dict) -> pd.DataFrame:
    filas = []
    for nombre, a in auditoria["fuentes"].items():
        dominios = esquema.FUENTES[nombre].dominios
        for col in dominios:
            nulos = a.nulos.get(col, 0)
            viol = a.violaciones.get(col, 0)
            if not nulos and not viol:
                continue
            filas.append({
                "fuente": nombre,
                "columna": col,
                "nulos": nulos,
                "violaciones_dominio": viol,
                "valores_invalidos_observados": "; ".join(
                    str(v) for v in a.ejemplos.get(col, [])),
                "dominio_esperado": _describir(dominios[col]),
                "nota": dominios[col].nota,
            })
    return pd.DataFrame(filas)


def _describir(d: esquema.Dominio) -> str:
    if d.tipo == "categorico":
        return "{" + ", ".join(map(str, d.valores)) + "}"
    if d.tipo == "conjunto_num":
        return "{" + ", ".join(f"{v:g}" for v in d.valores) + "}"
    if d.tipo == "libre":
        return "texto libre"
    rango = {"entero": "entero", "decimal": "decimal"}[d.tipo]
    if d.minimo is not None and d.maximo is not None:
        rango += f" en [{d.minimo:g}, {d.maximo:g}]"
    elif d.minimo is not None:
        rango += f" >= {d.minimo:g}"
    elif d.maximo is not None:
        rango += f" <= {d.maximo:g}"
    if d.permite_centinela:
        rango += f" (centinela permitido: {', '.join(map(str, d.permite_centinela))})"
    return rango


def _md_tabla(df: pd.DataFrame) -> str:
    if df.empty:
        return "_sin hallazgos_\n"
    enc = "| " + " | ".join(df.columns) + " |"
    sep = "| " + " | ".join("---" for _ in df.columns) + " |"
    cuerpo = ["| " + " | ".join(
        f"{v:,}" if isinstance(v, (int,)) and not isinstance(v, bool) else str(v)
        for v in fila) + " |" for fila in df.itertuples(index=False)]
    return "\n".join([enc, sep, *cuerpo]) + "\n"


def _md_pares(d: dict) -> str:
    if not d:
        return "_sin hallazgos_\n"
    lineas = ["| indicador | valor |", "| --- | --- |"]
    for k, v in d.items():
        v = f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) else str(v)
        lineas.append(f"| {k} | {v} |")
    return "\n".join(lineas) + "\n"


def reporte_markdown(auditoria: dict, integracion) -> str:
    et = auditoria["etiqueta"]
    p = ["# Reporte de auditoria e integracion - Fase 1",
         "",
         "Generado por `python ejecutar.py fase1`. Mide el estado de los datos tal",
         "como llegaron; ninguna correccion se aplica en esta fase.",
         "",
         "## 1. Carga y validacion estructural",
         ""]

    if auditoria["problemas_carga"]:
        p.append("Problemas detectados durante la carga:\n")
        p += [f"- {x}" for x in auditoria["problemas_carga"]]
    else:
        p.append("Las seis entradas cargaron sin problemas estructurales: todas las "
                 "columnas del diccionario estan presentes, en el orden declarado, y "
                 "los cinco mapas cumplen 15 x 13 con caracteres validos, cuatro "
                 "pildoras y las cuatro posiciones iniciales de fantasma.")
    p += ["", "### Huella SHA-256 de los archivos de entrada", "",
          "Prueba verificable de que la copia de `data/raw/` no se modifico.", ""]
    p.append(_md_tabla(pd.DataFrame(
        [{"archivo": k, "sha256": v} for k, v in auditoria["hashes_raw"].items()])))

    p += ["## 2. Auditoria por fuente", "", _md_tabla(tabla_fuentes(auditoria))]
    p += ["## 3. Nulos y violaciones de dominio, por columna", "",
          "Solo se listan las columnas con hallazgos. Los nulos se cuentan aparte de",
          "las violaciones: un valor ausente y un valor imposible exigen decisiones",
          "distintas en la fase 2.", "",
          _md_tabla(tabla_columnas(auditoria))]

    p += ["## 4. Integridad referencial y cardinalidades", "",
          _md_pares(auditoria["integridad"])]
    p += ["## 5. Coordenadas contra el mapa", "",
          "Se valida el rango numerico y, por separado, que la celda sea transitable.", "",
          _md_pares(auditoria["coordenadas"])]

    p += ["## 6. Variable objetivo", "",
          f"- Estados etiquetados: {et['estados']:,} en {et['partidas']:,} partidas",
          f"- Positivos (`pierde_vida = 1`): {et['positivos']:,}",
          f"- Negativos: {et['negativos']:,}",
          f"- Nulos en la etiqueta: {et['nulos']:,}",
          f"- Tasa positiva: {et['tasa_positiva']:.2%}",
          "",
          "El desbalance es moderado. Un clasificador base de clase mayoritaria",
          f"alcanzaria {1 - et['tasa_positiva']:.2%} de Accuracy sin aprender nada,",
          "que es la referencia contra la que hay que leer cualquier metrica.", ""]

    p += ["## 7. Integracion", "",
          _md_tabla(pd.DataFrame([
              {"fuente": n, **i} for n, i in integracion.deduplicacion.items()])),
          f"- Estados de entrada: {integracion.estados_entrada:,}",
          f"- Estados de salida: {integracion.estados_salida:,}",
          f"- Estados descartados: {integracion.estados_descartados:,}",
          f"- Columnas del dataset integrado: {integracion.columnas}",
          "", "### Uniones sin correspondencia", "",
          _md_pares(integracion.uniones_sin_correspondencia),
          "### Nulos heredados tras la integracion", "",
          "La clave tuvo correspondencia pero el valor de origen venia vacio.", "",
          _md_pares(integracion.nulos_heredados),
          "### Notas de integracion", ""]
    p += [f"- {n}" for n in integracion.notas]
    return "\n".join(p) + "\n"


def escribir(auditoria: dict, integracion, dir_reportes: str | Path) -> dict:
    d = Path(dir_reportes)
    d.mkdir(parents=True, exist_ok=True)

    salidas = {}
    (d / "fase1_auditoria.md").write_text(
        reporte_markdown(auditoria, integracion), encoding="utf-8")
    salidas["markdown"] = d / "fase1_auditoria.md"

    tabla_fuentes(auditoria).to_csv(d / "fase1_auditoria_fuentes.csv",
                                    index=False, encoding="utf-8")
    salidas["csv_fuentes"] = d / "fase1_auditoria_fuentes.csv"

    tabla_columnas(auditoria).to_csv(d / "fase1_auditoria_columnas.csv",
                                     index=False, encoding="utf-8")
    salidas["csv_columnas"] = d / "fase1_auditoria_columnas.csv"

    return salidas
