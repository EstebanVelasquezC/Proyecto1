import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from src.carga import cargar_paquete        # noqa: E402
from src.integracion import integrar        # noqa: E402


@pytest.fixture(scope="session")
def dir_raw():
    return RAIZ / "data" / "raw"


@pytest.fixture(scope="session")
def paquete(dir_raw):
    return cargar_paquete(dir_raw)


@pytest.fixture(scope="session")
def integrado(paquete):
    return integrar(paquete)
