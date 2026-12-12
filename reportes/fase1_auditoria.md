# Reporte de auditoria e integracion - Fase 1

Generado por `python ejecutar.py fase1`. Mide el estado de los datos tal
como llegaron; ninguna correccion se aplica en esta fase.

## 1. Carga y validacion estructural

Las seis entradas cargaron sin problemas estructurales: todas las columnas del diccionario estan presentes, en el orden declarado, y los cinco mapas cumplen 15 x 13 con caracteres validos, cuatro pildoras y las cuatro posiciones iniciales de fantasma.

### Huella SHA-256 de los archivos de entrada

Prueba verificable de que la copia de `data/raw/` no se modifico.

| archivo | sha256 |
| --- | --- |
| .gitkeep | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| DICCIONARIO.md | 7d4b783badb5938af7452703b4317512168b295407734c49a094d8d4af0cba40 |
| game_events.csv | 7e525fe816c1d5edea184a2ba66b8ef4e4a6c275ac825c63ce47cac665e37d1f |
| game_metadata.csv | d19db13d2da7190629ca970969b3e9617c3db31372df004a8d137edc2de750a5 |
| games.csv | db3cfcecccbe2a32e0dc26d498c9dcd04bf60b706dfd52001d46d5b8dd887076 |
| ghost_states.csv | 2783f945a79b1825275235dd23fa884af1eef70b6880e4c59d76b2049649ad79 |
| LEEME.md | fd8930109fecb74fd460de0c047cc8cfe9825128d4d14478a631efce278cad86 |
| maze_layouts.json | ff620729a4926575b2c88f53b629fb36d7c24ebac1bfb828ccd6cec9ca83b5f5 |
| pacman_states.csv | a0f27d10978937c211ec643692a11834d3d31c6c7afd184e7c2684fb2915409d |

## 2. Auditoria por fuente

| fuente | clave_logica | filas | duplicados_exactos | filas_tras_deduplicar | claves_unicas | colisiones_clave | columnas_con_nulos | nulos_totales | columnas_con_violaciones | violaciones_totales |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| games | partida_id | 1,575 | 45 | 1,530 | 1,530 | 0 | 1 | 40 | 2 | 94 |
| pacman_states | partida_id + turno | 142,381 | 4,147 | 138,234 | 138,234 | 0 | 4 | 13,085 | 9 | 24,470 |
| ghost_states | partida_id + turno + fantasma | 569,524 | 16,588 | 552,936 | 552,936 | 0 | 1 | 6,846 | 3 | 45,022 |
| game_events | partida_id + evento_id | 40,393 | 1,176 | 39,217 | 39,217 | 0 | 0 | 0 | 2 | 1,225 |
| game_metadata | partida_id | 1,575 | 45 | 1,530 | 1,530 | 0 | 1 | 62 | 2 | 78 |

## 3. Nulos y violaciones de dominio, por columna

Solo se listan las columnas con hallazgos. Los nulos se cuentan aparte de
las violaciones: un valor ausente y un valor imposible exigen decisiones
distintas en la fase 2.

| fuente | columna | nulos | violaciones_dominio | valores_invalidos_observados | dominio_esperado | nota |
| --- | --- | --- | --- | --- | --- | --- |
| games | estrategia | 0 | 63 |  ALEATORIO ;  EVASIVO ;  HIBRIDO ;  RECOLECTOR  | {aleatorio, recolector, evasivo, hibrido} |  |
| games | prob_mov_fantasma | 0 | 31 | 1.5 | {0.5, 0.7, 0.9} |  |
| games | agresividad | 40 | 0 |  | {0.55, 0.75, 0.95} |  |
| pacman_states | pacman_x | 0 | 1,273 | 999 | entero en [0, 14] |  |
| pacman_states | pacman_y | 1,706 | 0 |  | entero en [0, 12] |  |
| pacman_states | direccion | 0 | 5,694 |  e ;  n ;  o ;  s  | {N, S, O, E} |  |
| pacman_states | vidas | 0 | 1,697 | -5 | entero en [1, 3] |  |
| pacman_states | comida_restante | 0 | 1,701 | -15 | entero >= 0 |  |
| pacman_states | pildoras_restantes | 3,547 | 0 |  | entero en [0, 4] |  |
| pacman_states | tiempo_poder | 0 | 2,848 | 0 turnos; 1 turnos; 10 turnos; 11 turnos; 12 turnos; 13 turnos | entero en [0, 13] |  |
| pacman_states | dist_comida | 4,977 | 0 |  | entero >= 0 (centinela permitido: -1) | -1 significa que no queda comida |
| pacman_states | dist_pildora | 0 | 1,717 | -1 bloques; 1 bloques; 10 bloques; 11 bloques; 12 bloques; 13 bloques | entero >= 0 (centinela permitido: -1) | -1 significa que no quedan pildoras |
| pacman_states | movimientos_validos | 0 | 1,703 | 8 | entero en [1, 4] |  |
| pacman_states | dist_min_registrada | 0 | 2,145 | 0 bloques; 1 bloques; 10 bloques; 11 bloques; 12 bloques; 13 bloques | entero >= 0 |  |
| pacman_states | fantasmas_cercanos | 2,855 | 0 |  | entero en [0, 4] |  |
| pacman_states | poder_activo | 0 | 5,692 | No; Sí | {0, 1} |  |
| ghost_states | ghost_x | 6,846 | 0 |  | entero en [0, 14] |  |
| ghost_states | ghost_y | 0 | 5,157 | -3 | entero en [0, 12] |  |
| ghost_states | direccion_fantasma | 0 | 19,944 |  e;  n;  o;  s | {N, S, O, E} |  |
| ghost_states | estado_fantasma | 0 | 19,921 | NORMAL; VULNERABLE; nomral; vulnreable | {normal, vulnerable} |  |
| game_events | actor | 0 | 818 |  CLYDE ;  INKY ;  PACMAN  | {Pacman, Blinky, Pinky, Inky, Clyde} |  |
| game_events | valor | 0 | 407 | 0 pts; 1 pts; 10 pts; 2 pts; 200 pts; 50 pts | entero |  |
| game_metadata | tema_visual | 0 | 47 |  AZUL;  CLASICO;  NEON | {azul, clasico, neon} |  |
| game_metadata | volumen | 0 | 31 | 180 | entero en [0, 100] |  |
| game_metadata | resolucion | 62 | 0 |  | {720p, 1080p, 1440p} |  |

## 4. Integridad referencial y cardinalidades

| indicador | valor |
| --- | --- |
| pacman_states_sin_partida | 0 |
| partidas_sin_pacman_states | 0 |
| ghost_states_sin_partida | 0 |
| partidas_sin_ghost_states | 0 |
| game_events_sin_partida | 0 |
| partidas_sin_game_events | 0 |
| game_metadata_sin_partida | 0 |
| partidas_sin_game_metadata | 0 |
| estados_sin_fantasmas | 0 |
| fantasmas_sin_estado | 0 |
| distribucion_fantasmas_por_estado | {4: 138234} |
| estados_sin_los_cuatro_fantasmas | 0 |
| discrepancia_mapa_id | 0 |
| eventos_despues_del_cierre | 0 |

## 5. Coordenadas contra el mapa

Se valida el rango numerico y, por separado, que la celda sea transitable.

| indicador | valor |
| --- | --- |
| pacman_coordenada_nula | 1,658 |
| pacman_fuera_de_rango | 1,228 |
| pacman_sobre_pared | 0 |
| fantasmas_coordenada_nula | 6,635 |
| fantasmas_fuera_de_rango | 4,915 |
| fantasmas_sobre_pared | 0 |

## 6. Variable objetivo

- Estados etiquetados: 138,234 en 1,530 partidas
- Positivos (`pierde_vida = 1`): 44,640
- Negativos: 93,594
- Nulos en la etiqueta: 0
- Tasa positiva: 32.29%

El desbalance es moderado. Un clasificador base de clase mayoritaria
alcanzaria 67.71% de Accuracy sin aprender nada,
que es la referencia contra la que hay que leer cualquier metrica.

## 7. Integracion

| fuente | filas_entrada | duplicados_exactos | filas_salida | colisiones_clave_restantes |
| --- | --- | --- | --- | --- |
| games | 1,575 | 45 | 1,530 | 0 |
| pacman_states | 142,381 | 4,147 | 138,234 | 0 |
| ghost_states | 569,524 | 16,588 | 552,936 | 0 |
| game_events | 40,393 | 1,176 | 39,217 | 0 |
| game_metadata | 1,575 | 45 | 1,530 | 0 |

- Estados de entrada: 138,234
- Estados de salida: 138,234
- Estados descartados: 0
- Columnas del dataset integrado: 51

### Uniones sin correspondencia

| indicador | valor |
| --- | --- |
| sin_atributos_de_partida | 0 |
| sin_fantasmas | 0 |
| sin_metadatos | 0 |
| sin_historia_de_eventos | 0 |

### Nulos heredados tras la integracion

La clave tuvo correspondencia pero el valor de origen venia vacio.

| indicador | valor |
| --- | --- |
| pacman_y | 1,658 |
| pildoras_restantes | 3,455 |
| dist_comida | 4,838 |
| fantasmas_cercanos | 2,764 |
| agresividad | 3,122 |
| blinky_x | 1,703 |
| clyde_x | 1,630 |
| inky_x | 1,697 |
| pinky_x | 1,605 |
| resolucion | 5,352 |

### Notas de integracion

- Las columnas de clave (partida_id, turno, evento_id) se convierten a entero en esta fase porque la auditoria confirma 0 nulos y 0 violaciones en ellas, y la clave debe ser ordenable para acumular eventos. El resto de las columnas permanece como texto: convertirlas exigiria decidir antes que hacer con los valores alterados, y eso es fase 2.
- mapa_id estaba duplicado en games y en pacman_states y coincide en los 138,234 estados (0 discrepancias). Se conserva el de pacman_states y se descarta la copia de games por redundante.
- En esta fase no se descarta ningun estado por calidad: descartar exige un criterio de limpieza, que corresponde a la fase 2. Lo unico eliminado son duplicados exactos de fila.
- Los campos finales de partida (turnos_finales, puntuacion_final, vidas_finales, resultado_final) y semilla_simulacion no se incorporan: estan prohibidos como entrada y arrastrarlos solo crearia riesgo de fuga.
