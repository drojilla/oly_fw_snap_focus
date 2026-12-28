# Perfiles de objetivo de Snap Focus: qué cabe y cómo listarlos o cambiarlos (guía del propietario)

**Olympus PEN-F E122 · Stock 3.1 build 3101 · Guía en español, borrador del 2026-12-28**

**Idiomas:** [English](snap-lens-profiles.en.md) · Español · [日本語](snap-lens-profiles.ja.md)

> **Vista previa en borrador: nada de esto está comprobado en una cámara.** No se
> ha compilado, instalado ni probado ningún firmware de Snap en una cámara. Las
> tablas de objetivos de abajo usan *identidades de marcador de posición
> sintéticas* y valores de enfoque de ejemplo: los tokens reales de objetivo del
> firmware y la óptica real aún no se han capturado, así que cada número es un
> modelo, no una medición de tu cámara. Léela como un anticipo de cómo se
> organizará la lista de objetivos. El estado de ingeniería está en
> [SNAP-FOCUS-STATUS.md](../../../../research/penf_snap_focus/SNAP-FOCUS-STATUS.md).

## Dos sitios donde puede vivir un perfil de objetivo: BIN y SD

Un «perfil de objetivo» de Snap Focus es la pequeña tabla que le dice a la cámara
cuánto desplazar el objetivo para cada una de las siete distancias de Snap (0.3,
0.5, 1, 2, 3, 5 m e infinito). Hay dos sitios donde pueden vivir estos perfiles.

- **BIN: la tabla integrada.** Va grabada dentro de la compilación de Snap. El plan
  por defecto guarda **hasta dos objetivos integrados**: el Olympus 17 mm f/1.8 y
  el Panasonic Lumix G 14 mm f/2.5 II (previsto, aún sin confirmar en hardware).
  Un objetivo BIN funciona sin más cuando Snap está encendido, sin tarjeta.
- **SD: la tabla en tarjeta (SNAP TEST).** La tarjeta SD puede guardar **hasta
  cuatro perfiles experimentales**. Un objetivo cargado desde la tarjeta se muestra
  en pantalla como **SNAP TEST**, para que siempre sepas que estás usando un perfil
  de tarjeta sin verificar en vez de uno integrado. La tarjeta sirve para probar un
  objetivo antes de que se gane una plaza integrada.

En cualquier caso, una lista nunca guarda más de **cuatro** objetivos en total, y
cada perfil de objetivo ocupa unos **44 bytes** fijos.

## El 25 mm: un candidato de SD que podría pasar a BIN

El Olympus 25 mm f/1.8 es el **candidato de SD** actual: viene en la tarjeta como
perfil SNAP TEST. Todavía no está integrado. Si resulta que el Lumix 14 mm no
funciona en la cámara, el 25 mm podría ocupar esa **plaza integrada (BIN)** que
quedaría libre. Esa promoción es una decisión posterior, una vez haya pruebas
reales en cámara. La herramienta de abajo es como harías ese cambio en el lado del
ordenador, sin conexión.

## Ver qué guarda una lista: `list`

La herramienta `lens_roster.py` lee un fichero de lista e imprime lo que contiene.
Nunca toca una cámara, un firmware ni una tarjeta: solo lee y reescribe JSON en el
lado del ordenador. Hay una lista de ejemplo lista para probarla.

```
python3 research/penf_snap_focus/calibration_loading/lens_roster.py list \
    research/penf_snap_focus/calibration_loading/example_roster.json
```

Para cada objetivo muestra la identidad, su nombre descriptivo, si es BIN o SD
(SNAP TEST), cuáles de las siete distancias cubre, y el paso de enfoque y la
tolerancia de cada distancia. Una lista de SD está claramente marcada como
**SNAP TEST**.

## Comprobar el tamaño: `size`

El comando `size` codifica la lista completa igual que la leería la cámara, la
vuelve a leer para demostrar el ciclo de ida y vuelta, e informa del tamaño en
bytes más el margen *modelado* de espacio de código.

```
python3 research/penf_snap_focus/calibration_loading/lens_roster.py size \
    research/penf_snap_focus/calibration_loading/example_roster.json
```

Una tabla integrada de dos objetivos ocupa **104 bytes**. Cada objetivo extra
añade un registro de 44 bytes. El margen modelado de espacio de código es de **+392
bytes** para la base de dos objetivos, y seguiría siendo de **+348 bytes** con un
tercer objetivo. Estas cifras de margen son solo un modelo y **aún no están
probadas en hardware**.

## Cambiar un objetivo integrado: `swap`

`swap` reemplaza **una** plaza integrada por un nuevo objetivo medido y escribe un
fichero de lista nuevo. Nunca cambia el original. Mantiene la lista válida: se
niega a pasar de cuatro objetivos, se niega a tener dos objetivos con la misma
identidad y se niega a crear un fichero que ya existe.

Indicas la plaza por su posición (0 para el primer objetivo, 1 para el segundo) o
por su identidad. El ejemplo de abajo reemplaza el segundo objetivo integrado por
el objetivo de ejemplo de 25 mm y escribe el resultado en un fichero nuevo.

```
python3 research/penf_snap_focus/calibration_loading/lens_roster.py swap \
    research/penf_snap_focus/calibration_loading/example_roster.json \
    1 \
    research/penf_snap_focus/calibration_loading/example_lens_25mm.json \
    my-new-roster.json
```

Si algo está mal (una plaza incorrecta, un objetivo duplicado, un fichero
malformado), la herramienta se detiene con un mensaje breve y no escribe nada.
Ejecuta `list` sobre el fichero nuevo para ver el resultado.

## Estado honesto

Todo lo de aquí funciona sin conexión sobre ficheros del lado del ordenador. Lo que
**aún no** está resuelto (NEEDS-PHYSICAL): las identidades reales de objetivo del
firmware, la óptica y los valores de enfoque reales de cada objetivo, si el Lumix
14 mm funciona siquiera, y si el margen modelado de espacio de código se sostiene
en la cámara. Las identidades y los números de enfoque de los ficheros de ejemplo
son marcadores de posición sintéticos elegidos solo para que la herramienta tenga
algo con lo que funcionar. El detalle completo de ingeniería está en las
[notas de carga de calibración](../../../../research/penf_snap_focus/calibration_loading/README.md)
y en el [estado de Snap Focus](../../../../research/penf_snap_focus/SNAP-FOCUS-STATUS.md).
