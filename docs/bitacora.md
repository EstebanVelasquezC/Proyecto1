# Bitácora de desarrollo — GhostPredict

Esteban Velásquez — Carné 202200387
Organización de Lenguajes y Compiladores 2 · Proyecto 1 · Escuela de Vacaciones diciembre 2026

Registro de qué se hizo, qué se decidió y por qué. El manual técnico se redacta
a partir de este archivo. Cada decisión queda con su conteo para poder
defenderla con evidencia en la auditoría.

---

## 2026-12-09 · Fase 1 — Carga, auditoría e integración

### Qué se hizo

Esqueleto del proyecto, módulo de carga con validación estructural, auditoría
completa del paquete e integración a un estado por fila. Pipeline ejecutable
con `python ejecutar.py fase1` (6–7 s de corrida). 34 pruebas automatizadas en
verde.

### D1 — Los CSV se leen con `dtype=str`

**Decisión.** Toda fuente se lee como texto, sin inferencia de tipos.

**Por qué.** Si se deja inferir, `prob_mov_fantasma = "0.50"` se convierte en
`0.5` y se pierde la representación original, y una columna con `"6 bloques"`
mezclada entre enteros queda como `object` con coerción silenciosa en el resto.
Leer como texto mantiene el estado original observable y separa limpiamente la
fase 1 (medir) de la fase 2 (corregir). La prueba
`test_todo_se_lee_como_texto` lo fija como invariante.

### D2 — Un archivo defectuoso no interrumpe la carga

**Decisión.** Cada problema se acumula en una lista `ProblemaCarga` y se
reporta; la aplicación continúa con las fuentes que sí cargaron. Solo se
descarta una fuente completa si le falta parte de su clave lógica, porque sin
clave no hay trazabilidad ni integración posible.

**Por qué.** El enunciado pide validar la estructura y *reportar* los errores
de carga, no abortar ante el primero. Cubierto por cinco pruebas con archivos
ausentes, columna faltante, clave faltante, JSON corrupto y mapa con
dimensiones inválidas.

### D3 — Resultado de la validación estructural: sin hallazgos

Las seis entradas cargaron sin un solo problema estructural. Las columnas
coinciden con `DICCIONARIO.md` en nombre y orden, y los cinco mapas cumplen
15 × 13 con solo `#` y `.`, cuatro píldoras y las cuatro posiciones iniciales
de fantasma.

**Consecuencia.** Todos los defectos del paquete están en el **contenido**, no
en la estructura. Es un dato útil: justifica que la auditoría se concentre en
dominios, nulos y cardinalidades.

### D4 — Huella SHA-256 de los archivos originales

`data/raw/` se copió del ZIP, se dejó en solo lectura y se registró el hash de
cada archivo. Antes de entregar se vuelve a calcular para probar que no se
modificó nada.

| archivo | sha256 |
| --- | --- |
| `games.csv` | `db3cfcecccbe2a32e0dc26d498c9dcd04bf60b706dfd52001d46d5b8dd887076` |
| `pacman_states.csv` | `a0f27d10978937c211ec643692a11834d3d31c6c7afd184e7c2684fb2915409d` |
| `ghost_states.csv` | `2783f945a79b1825275235dd23fa884af1eef70b6880e4c59d76b2049649ad79` |
| `game_events.csv` | `7e525fe816c1d5edea184a2ba66b8ef4e4a6c275ac825c63ce47cac665e37d1f` |
| `game_metadata.csv` | `d19db13d2da7190629ca970969b3e9617c3db31372df004a8d137edc2de750a5` |
| `maze_layouts.json` | `ff620729a4926575b2c88f53b629fb36d7c24ebac1bfb828ccd6cec9ca83b5f5` |

### D5 — Distinguir duplicado exacto de colisión de clave

**Decisión.** La auditoría mide dos cosas por separado: filas completamente
repetidas, y claves lógicas repetidas con valores distintos.

**Por qué.** Son problemas diferentes. El primero se elimina sin perder
información y sin decidir nada. El segundo obliga a elegir qué registro
sobrevive, y esa elección hay que justificarla.

**Resultado.** No hay ninguna colisión de clave en ninguna de las cinco
fuentes. Todos los duplicados son copias idénticas:

| fuente | filas | duplicados exactos | tras deduplicar | claves únicas | colisiones |
| --- | --- | --- | --- | --- | --- |
| games | 1,575 | 45 | 1,530 | 1,530 | 0 |
| pacman_states | 142,381 | 4,147 | 138,234 | 138,234 | 0 |
| ghost_states | 569,524 | 16,588 | 552,936 | 552,936 | 0 |
| game_events | 40,393 | 1,176 | 39,217 | 39,217 | 0 |
| game_metadata | 1,575 | 45 | 1,530 | 1,530 | 0 |

Las cifras tras deduplicar cuadran exactamente con las 1,530 partidas y los
138,234 estados que declara el enunciado, y `ghost_states` queda en
552,936 = 138,234 × 4. Eso confirma que los duplicados **son** la alteración y
no datos legítimos, y que la deduplicación por fila completa es suficiente.
Prueba: `test_conteos_tras_deduplicar_coinciden_con_el_enunciado`.

### D6 — Nulos y violaciones de dominio se cuentan aparte

**Decisión.** Un valor ausente y un valor imposible nunca se suman en el mismo
indicador. Los nulos se excluyen del cálculo de violaciones.

**Por qué.** Exigen tratamientos distintos en la fase 2: el nulo se imputa o se
descarta, el valor imposible primero hay que decidir si se corrige (porque el
formato está mal pero el dato es recuperable) o se trata como faltante.

**Resultado.** 25 columnas con hallazgos. Los defectos siguen cuatro patrones:

1. **Sufijo de texto en columna numérica** — `tiempo_poder` (`"5 turnos"`,
   2,848), `dist_pildora` (`"6 bloques"`, 1,717), `dist_min_registrada`
   (`"3 bloques"`, 2,145), `valor` en eventos (`"10 pts"`, 407). El dato es
   recuperable: se extrae el entero.
2. **Categoría con mayúsculas y espacios** — `direccion` (`" e "`, 5,694),
   `direccion_fantasma` (`" n"`, 19,944), `estrategia` (`" EVASIVO "`, 63),
   `actor` (`" CLYDE "`, 818), `tema_visual` (`" NEON"`, 47). Normalizable con
   recorte y minúsculas.
3. **Valor centinela imposible, uno por columna** — `pacman_x = 999` (1,273),
   `vidas = -5` (1,697), `comida_restante = -15` (1,701),
   `movimientos_validos = 8` (1,703), `ghost_y = -3` (5,157),
   `prob_mov_fantasma = 1.5` (31), `volumen = 180` (31). Que cada columna tenga
   **un solo** valor imposible sugiere corrupción inyectada de forma
   sistemática, lo que hace fiable detectarla por regla de dominio.
4. **Booleano textual** — `poder_activo` con `"Sí"` / `"No"` (5,692) junto a
   `0` / `1`.
5. **Errores de escritura** — `estado_fantasma` con `nomral` y `vulnreable`,
   más `NORMAL` / `VULNERABLE` (19,921 en total).

Nulos: `pacman_y` 1,706 · `pildoras_restantes` 3,547 · `dist_comida` 4,977 ·
`fantasmas_cercanos` 2,855 · `ghost_x` 6,846 · `agresividad` 40 ·
`resolucion` 62.

### D7 — El `-1` de `dist_comida` y `dist_pildora` no es un error

**Decisión.** El validador de dominios admite `-1` como centinela en esas dos
columnas, declarado explícitamente en `src/esquema.py`.

**Por qué.** El diccionario dice que `-1` significa "no queda comida" o "no
quedan píldoras". Tratarlo como valor imposible llevaría a imputar un hecho
real del juego, que es precisamente el error contra el que advierte el
enunciado. Dos pruebas lo fijan:
`test_centinela_menos_uno_es_valido_en_dist_comida` y
`test_centinela_con_sufijo_sigue_siendo_violacion` — porque `"-1 bloques"` sí
es violación: el valor es correcto pero el formato impide leerlo.

### D8 — Integridad referencial: limpia en las cuatro direcciones

Se auditó cada relación en ambos sentidos (huérfanos y padres sin hijos). Todo
en cero:

- `pacman_states`, `ghost_states`, `game_events` y `game_metadata` sin partida
  en `games`: **0** en los cuatro casos; y ninguna partida sin registros en
  ninguna de las cuatro.
- Fantasmas por estado: los 138,234 estados tienen **exactamente cuatro**. Cero
  estados sin fantasmas, cero fantasmas sin estado.
- `mapa_id` aparece en `games` y en `pacman_states`: **0 discrepancias**.
- Eventos con `turno_evento` posterior al cierre declarado de la partida: **0**.

### D8b — Identidades de fantasma: verificadas, sin normalización necesaria

El enunciado pide expresamente en A.1 normalizar las identidades de fantasmas
antes de combinar archivos. La columna `fantasma` está declarada en
`src/esquema.py` con dominio categórico `{Blinky, Pinky, Inky, Clyde}` y la
auditoría reporta **0 violaciones**: los cuatro nombres llegan en su forma
canónica, sin variantes de mayúsculas ni espacios.

**Decisión.** No se aplica ninguna transformación, porque no hace falta.

**Por qué queda registrado.** La ausencia de normalización aquí es un
resultado medido, no un paso olvidado. Es llamativo porque otras columnas
categóricas de la misma fuente sí están corrompidas —
`direccion_fantasma` trae `" n"` (19,944 casos) y `estado_fantasma` trae
`nomral` y `vulnreable` (19,921) — así que la identidad podría haberlo
estado y no lo está. Si alguien pregunta por qué no normalicé identidades,
la respuesta es que las validé y estaban limpias.

### D9 — Coordenadas validadas contra el mapa, no solo contra el rango

**Decisión.** Se verifica el rango numérico y, aparte, que la celda sea
transitable en el mapa correspondiente.

**Por qué.** El enunciado pide validar coordenadas contra el mapa. Una
coordenada dentro de 0–14 puede caer sobre una pared, y ese sería un estado
imposible que el rango no detecta.

**Resultado.** Pac-Man: 1,228 estados fuera de rango, 1,658 con coordenada
nula, y **0 sobre pared**. Fantasmas: 4,915 fuera de rango, 6,635 nulos, **0
sobre pared**. Hallazgo útil: la corrupción de coordenadas es siempre por valor
centinela fuera de rango, nunca por reubicación a una pared. Eso significa que
la validación contra el mapa no aporta detecciones nuevas en este paquete, pero
queda implementada porque el enunciado la exige y porque la interfaz de
predicción la necesita para rechazar estados inválidos.

### D10 — `mapa_id` redundante: se descarta el de `games`

**Decisión.** Se conserva el `mapa_id` de `pacman_states` (la espina dorsal) y
se descarta la copia de `games`.

**Por qué.** Es una de las columnas redundantes que advierte el enunciado, y
las dos coinciden en los 138,234 estados. La verificación se repite dentro de
`integrar()` y **lanza excepción** si alguna vez deja de cumplirse: descartar
una columna a ciegas sería perder información sin saberlo.

### D11 — Integración: deduplicar antes de combinar, fantasmas en formato ancho

**Decisión.** Tres pasos en este orden: deduplicar cada fuente, pivotar los
cuatro fantasmas a formato ancho, y agregar los eventos de forma acumulativa.
Nunca dos `merge` seguidos sobre `(partida_id, turno)` con tablas de
granularidad distinta.

**Por qué.** Si se une primero, cada duplicado de `ghost_states` se multiplica
por cada duplicado de `pacman_states`. Y unir los fantasmas en formato largo
multiplicaría por cuatro las observaciones: es el producto cartesiano contra el
que advierte el enunciado.

**Resultado.** 138,234 filas × 51 columnas, clave `(partida_id, turno)` única.
Entrada = salida, cero estados descartados. Las cuatro uniones se hicieron con
`indicator` para distinguir "la clave no tuvo correspondencia" de "la
correspondencia existe pero el valor es nulo": **0 uniones sin
correspondencia** en las cuatro. Pruebas:
`test_la_integracion_no_multiplica_observaciones`,
`test_no_hay_uniones_sin_correspondencia` y
`test_pivote_conserva_las_posiciones_originales`, que compara 300 filas
originales contra el pivote por si un pivote mal hecho reasignara valores entre
fantasmas sin que el conteo de filas lo delate.

### D12 — Historia de eventos acumulada hasta `t`: por qué no es fuga

**Decisión.** Se construyen seis variables desde `game_events`:
`ev_comida_previos`, `ev_poder_previos`, `ev_fantasma_comido_previos`,
`ev_muerte_previos`, `ev_victoria_previos` y `ev_turnos_desde_muerte`.

**Por qué no es fuga.** `LEEME.md` establece que los eventos con
`turno_evento <= t` ya sucedieron cuando se observa el estado `t`. La etiqueta
mira hacia adelante, de `t+1` a `t+10`; estas variables miran hacia atrás, de
`0` a `t`. No comparten ni un turno. Conviene tenerlo escrito porque
`ev_muertes_previos` a primera vista parece derivada de la etiqueta, y no lo
es.

**Cómo se verifica.** `test_los_eventos_solo_miran_al_pasado` recalcula el
conteo acumulado con una implementación independiente (conteo directo por
turno) sobre 150 estados al azar y lo compara. Además
`test_la_historia_acumulada_es_monotona` comprueba que ninguna suma acumulada
decrezca, que sería la señal de que el orden por turno se rompió.

**Error corregido.** La primera versión usaba `cummax()` sobre una serie con
`NaN` en los turnos sin muerte, y `cummax` propaga `NaN` en esas posiciones:
`ev_turnos_desde_muerte` salía en `-1` incluso en partidas con dos muertes ya
registradas. Se corrigió rellenando con `-1` antes del `cummax`.
`test_turnos_desde_muerte_usa_centinela_coherente` fija el invariante: el
centinela `-1` aparece exactamente en los 56,444 estados con cero muertes
previas, y en ningún otro.

### D13 — Única conversión de tipo de la fase, y es deliberada

**Decisión.** `partida_id`, `turno` y `evento_id` pasan a entero en la
integración. Todo lo demás sigue como texto.

**Por qué.** La auditoría confirma 0 nulos y 0 violaciones en esas tres
columnas, y la clave tiene que ser comparable y ordenable para unir y para
acumular eventos por turno. Convertir cualquier otra columna exigiría decidir
antes qué hacer con sus valores alterados, y esa decisión es fase 2. La
conversión verifica que no se pierda ni un valor y lanza excepción si ocurre.

### D14 — Los campos finales no entran al dataset

`turnos_finales`, `puntuacion_final`, `vidas_finales`, `resultado_final` y
`semilla_simulacion` se cargan y se auditan, pero **no** se incorporan al
dataset integrado. El enunciado los prohíbe como entrada; arrastrarlos como
columna muerta solo crearía riesgo de que entren por descuido.
`test_los_campos_finales_no_entran_al_dataset` lo verifica.

### D15 — Variable objetivo: descripción, sin tocarla

138,234 estados en 1,530 partidas. 44,640 positivos y 93,594 negativos, sin
nulos: **tasa positiva 32.29%**.

**Consecuencia para la fase 3.** El desbalance es moderado, no severo. Un
clasificador base de clase mayoritaria alcanzaría **67.71% de Accuracy sin
aprender nada**, que es la referencia contra la que hay que leer toda métrica.
Justifica usar `class_weight='balanced'` y hace innecesario el sobremuestreo,
lo que además evita el riesgo de aplicarlo donde el enunciado lo prohíbe
(validación y prueba). `test_la_etiqueta_se_conserva_intacta` comprueba que la
etiqueta del dataset integrado es idéntica a la del origen en los 138,234
estados.

### D16 — Se fijaron las versiones realmente probadas

`requirements.txt` quedó con las versiones instaladas y probadas
(`pandas==3.0.5`, `scikit-learn==1.9.1`, `streamlit==1.68.0`, entre otras). La
primera versión del archivo fijaba `pandas==2.2.3` por costumbre, sin haberlo
probado, y el entorno real tenía 3.0.5 — donde `dtype=str` produce dtype `str`
y no `object`. Fijar una versión no probada es la causa más común de que el
proyecto no arranque en otra máquina.

### Lo que esta fase deja pendiente para la fase 2

- Normalizar las categorías y parsear los sufijos numéricos del patrón 1 y 2.
- Decidir, con conteo, si los valores centinela imposibles se corrigen o se
  tratan como faltantes.
- Separar el `-1` en bandera binaria más distancia nula.
- Imputar los nulos **dentro** del `Pipeline`, ajustado solo con entrenamiento.
- Particionar 70/15/15 por partida completa y congelar la partición.
- Decidir con evidencia si `turno` se conserva: es observable, pero el
  enunciado excluyó los estados cuya ventana no era observable por el límite de
  180 movimientos, y eso puede dejar una relación artificial entre `turno` y la
  etiqueta cerca del final de la partida.
- `game_metadata` queda integrado precisamente para descartarlo con evidencia
  cuantitativa en la selección de características, no por intuición.

### Estado de las pruebas

```
34 passed in 7.03s
  tests/test_carga.py        13  carga y validación estructural
  tests/test_dominios.py      9  validador de dominios y centinelas
  tests/test_integracion.py  12  deduplicación, pivote, uniones y anti-fuga
```
