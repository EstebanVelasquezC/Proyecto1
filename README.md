# GhostPredict

Predicción de riesgo en un entorno inspirado en Pac-Man. Clasificación binaria
supervisada: dado el estado observado de una partida en el turno `t`, estimar
si Pac-Man perderá al menos una vida entre `t+1` y `t+10`.

Esteban Velásquez — Carné 202200387
Organización de Lenguajes y Compiladores 2 · Proyecto 1 · Escuela de Vacaciones diciembre 2026

## Requisitos

- Python 3.12 o superior
- Sin GPU, sin hardware adicional, sin APIs externas ni servicios de pago
- Probado en Windows 11 y en Linux

## Instalación

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Linux o macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Carga de datos

El paquete de desarrollo no se versiona en el repositorio. Para reproducir:

1. Descomprimir `GhostPredict_Estudiantes.zip` dentro de `data/raw/`, de modo
   que queden ahí los cinco CSV, `maze_layouts.json`, `DICCIONARIO.md` y
   `LEEME.md`.
2. Dejar esos archivos en solo lectura. En Windows: `attrib +R data\raw\*`.
   En Linux o macOS: `chmod 444 data/raw/*`.

`data/raw/` es la copia sin modificaciones que exige el enunciado. El programa
nunca escribe ahí: todo lo derivado va a `data/interim/` y `data/processed/`.

## Ejecución

```bash
python ejecutar.py fase1
```

Carga el paquete, valida su estructura, audita las seis fuentes e integra todo
a un estado por fila. Produce:

| Salida | Contenido |
| --- | --- |
| `data/interim/estados_integrados.parquet` | 138,234 filas × 51 columnas, clave `(partida_id, turno)` |
| `reportes/fase1_auditoria.md` | Reporte completo de auditoría e integración |
| `reportes/fase1_auditoria_fuentes.csv` | Resumen por fuente |
| `reportes/fase1_auditoria_columnas.csv` | Nulos y violaciones de dominio por columna |

La corrida completa toma entre 6 y 8 segundos.

## Pruebas

```bash
python -m pytest tests/ -q
```

| Archivo | Cubre |
| --- | --- |
| `tests/test_carga.py` | Validación estructural y manejo de archivos defectuosos |
| `tests/test_dominios.py` | Validador de dominios, centinelas y formatos mixtos |
| `tests/test_integracion.py` | Deduplicación, pivote de fantasmas, uniones y ausencia de información futura |

## Estructura

```
src/esquema.py        DICCIONARIO.md traducido a dominios verificables
src/carga.py          carga masiva con validación estructural y hashes SHA-256
src/auditoria.py      auditoría por fuente, integridad referencial, coordenadas
src/integracion.py    deduplicación, formato ancho de fantasmas, eventos acumulados
src/reportes.py       reportes en Markdown y CSV
ejecutar.py           punto de entrada por línea de comandos
config/config.yaml    semilla, rutas, proporciones de partición, pliegues de CV
docs/bitacora.md      decisiones de desarrollo con su justificación y conteos
```

## Estado del proyecto

| Fase | Estado |
| --- | --- |
| 1 · Carga, auditoría e integración | completa |
| 2 · Limpieza, EDA, características y particiones | pendiente |
| 3 · Entrenamiento y ajuste de los tres modelos | pendiente |
| 4 · Evaluación, interfaz y persistencia | pendiente |
| 5 · Pruebas, documentación y Release | pendiente |

Los comandos de entrenamiento, persistencia y predicción se documentarán aquí
al completarse las fases correspondientes.

## Notas

Los datos son sintéticos, producidos por un simulador educativo. Los modelos
que se obtengan representan ese simulador y sus estrategias de movimiento, no
el videojuego comercial ni jugadores humanos.
