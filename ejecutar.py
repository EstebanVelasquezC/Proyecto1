"""Punto de entrada por linea de comandos de GhostPredict.

Uso:
    python ejecutar.py fase1     carga, auditoria e integracion
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

from src import auditoria as aud          # noqa: E402
from src import carga, integracion, reportes   # noqa: E402


def cargar_config(ruta: Path) -> dict:
    return yaml.safe_load(ruta.read_text(encoding="utf-8"))


def fase1(cfg: dict) -> int:
    t0 = time.perf_counter()
    rutas = cfg["rutas"]

    print("[1/4] Cargando el paquete de desarrollo...")
    paquete = carga.cargar_paquete(RAIZ / rutas["raw"])
    for p in paquete.problemas:
        print(f"      aviso: {p}")
    if not paquete.tablas:
        print("ERROR: ninguna fuente cargo. Revise data/raw/.")
        return 1
    for nombre, df in paquete.tablas.items():
        print(f"      {nombre}: {len(df):,} filas x {len(df.columns)} columnas")

    print("[2/4] Auditando fuentes, integridad y coordenadas...")
    reporte_aud = aud.auditar(paquete)

    print("[3/4] Integrando a un estado por fila...")
    dataset, reporte_int = integracion.integrar(paquete)
    print(f"      dataset integrado: {len(dataset):,} filas x {len(dataset.columns)} columnas")

    destino = RAIZ / rutas["interim"] / "estados_integrados.parquet"
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        dataset.to_parquet(destino, index=False)
    except Exception:
        destino = destino.with_suffix(".csv")
        dataset.to_csv(destino, index=False, encoding="utf-8")
    print(f"      guardado en {destino.relative_to(RAIZ)}")

    print("[4/4] Escribiendo reportes...")
    salidas = reportes.escribir(reporte_aud, reporte_int, RAIZ / rutas["reportes"])
    for k, v in salidas.items():
        print(f"      {k}: {Path(v).relative_to(RAIZ)}")

    print(f"\nFase 1 completada en {time.perf_counter() - t0:.1f} s")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="GhostPredict - OLC2 Proyecto 1")
    ap.add_argument("etapa", choices=["fase1"])
    ap.add_argument("--config", default="config/config.yaml")
    args = ap.parse_args()

    cfg = cargar_config(RAIZ / args.config)
    return {"fase1": fase1}[args.etapa](cfg)


if __name__ == "__main__":
    raise SystemExit(main())
