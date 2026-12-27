# Snap Focus: un modo de enfoque para disparar al instante (guía del propietario)

**Olympus PEN-F E122 · Stock 3.1 build 3101 · Guía en español, borrador del 2026-12-26**

**Idiomas:** [English](snap-focus-user-guide.en.md) · Español · [日本語](snap-focus-user-guide.ja.md)

> **Vista previa en borrador: todavía no está disponible en ninguna cámara.** Esta
> guía describe la experiencia *prevista* de Snap Focus. No se ha compilado,
> instalado ni probado ningún firmware de Snap en una cámara, y ninguna distancia
> ha superado aún una prueba óptica. La compatibilidad de objetivos, en especial
> la del Panasonic Lumix G 14 mm f/2.5 II, aún se está comprobando y **no está
> confirmada en hardware**. Léela como un anticipo del comportamiento previsto;
> los detalles pueden cambiar cuando empiecen las pruebas en cámara. El estado de
> ingeniería está en
> [SNAP-FOCUS-STATUS.md](../../../../research/penf_snap_focus/SNAP-FOCUS-STATUS.md).
> Esta es la guía en español; las versiones en inglés y japonés están enlazadas arriba.

## Qué es Snap Focus y cuándo usarlo

Snap Focus fija el objetivo a una distancia concreta para que puedas disparar de
inmediato, sin esperar al autofoco. Está pensado para fotografía de calle e
instantáneas, en el espíritu del modo snap de una Ricoh GR. Eliges una distancia,
escoges un diafragma con suficiente profundidad de campo y disparas en el momento
justo.

Úsalo cuando:

- Quieras la respuesta de disparo más rápida posible, sin retardo de autofoco.
- Tus sujetos estén a una distancia más o menos conocida (por ejemplo, 2 m en la
  calle).
- Prefieras fijar el enfoque de antemano en vez de buscarlo foto a foto.

Snap Focus funciona solo en modo de foto fija y solo con un objetivo reconocido
(consulta [Objetivos compatibles](#objetivos-compatibles-y-el-perfil-snap-test)).

## Encender y apagar Snap Focus (Fn1)

Snap Focus vive en el botón **Fn1**.

- **Pulsa Fn1 para encender Snap.** La cámara pasa a enfoque manual y fija el
  objetivo a la distancia elegida. La pantalla muestra **SNAP** y la distancia.
- **Pulsa Fn1 otra vez para apagar Snap.** Vuelve tu modo de enfoque anterior.

No hay ninguna entrada de encendido/apagado en los menús ni un paso de OFF aparte:
una pulsación de Fn1 lo arranca, otra lo detiene. Cada vez que enciendes la cámara,
Snap arranca **apagado** y la distancia vuelve a **2 m**. La última distancia que
elegiste se conserva solo mientras la cámara está encendida; no se guarda al apagar
y volver a encender.

Antes de tu primera pulsación de Fn1, asignas los botones una vez, en los menús de
stock:

- Menú Personalizado B → Función de botón → **Fn1** = **Snap**
- Menú Personalizado B → Función de botón → **Fn2** = **Snap distance** (distancia de Snap)
- Menú Personalizado A → AF/MF → **Snap distance** fija la distancia inicial.

## Elegir la distancia (Fn2) y leer la pantalla

Con Snap encendido, pulsa **Fn2** para abrir la franja de distancias. Muestra siete
distancias fijas, con la unidad indicada una sola vez a la izquierda:

```text
m   0.3   0.5   1   2   3   5   INF
```

`INF` significa infinito (distancia lejana). Gira el dial trasero o usa las flechas
para moverte por la franja. Cada paso que eliges se aplica de inmediato. Cierra la
franja con **OK**, **MENU** o un disparo a medio recorrido; la distancia que
elegiste queda fijada. Fn2 solo abre la franja cuando Snap está encendido.

En el LCD y en el visor ves:

- **SNAP** en la fila de estado, y la distancia elegida arriba a la derecha
  (por ejemplo **2.0 m**).
- **Focusing** en ámbar mientras la cámara todavía está fijando el objetivo.
- **Ready** en verde cuando la distancia queda confirmada para este intento.
- Una barra vertical de distancia a la izquierda. Cuando el disparo está **Ready**,
  una banda sombreada en la barra muestra la zona de enfoque estimada (profundidad
  de campo). Cambia el diafragma y la banda se actualiza en directo: un diafragma
  más cerrado la ensancha.

Espera al **Ready** verde antes de fiarte del enfoque. **Focusing** significa que
la cámara sigue trabajando. Si cambias la distancia, **Ready** y la banda sombreada
desaparecen mientras se comprueba la nueva distancia.

## Objetivos compatibles y el perfil SNAP TEST

Snap Focus solo funciona con un objetivo que reconozca. Cada objetivo necesita su
propia calibración, y ningún objetivo ha superado todavía las pruebas ópticas.

- **Objetivo integrado (previsto el primero):** el
  **M.Zuiko Digital 17 mm f/1.8** de primera generación. Es el objetivo por defecto.
- **Segundo objetivo integrado (previsto, aún sin confirmar):** el
  **Panasonic Lumix G 14 mm f/2.5 II (H-H014A)**. Sigue a la espera de una prueba
  física de compatibilidad y puede quedar fuera de la lista final.
- **Perfiles en tarjeta SD (experimental):** un fichero de perfil en la tarjeta SD
  puede añadir compatibilidad experimental de objetivos. Cuando se usa un perfil de
  la SD, la pantalla muestra **SNAP TEST** y los controles de distancia aparecen
  marcados como **TEST**. El **M.Zuiko Digital 25 mm f/1.8** está previsto para un
  perfil de la SD, y ocuparía la segunda plaza de objetivo integrado si el Lumix da
  problemas en las pruebas.

Un perfil válido de la SD reemplaza la tabla integrada para ese objetivo. Si el
perfil de la SD está vacío, por debajo de la distancia mínima del objetivo o
dañado, la cámara recurre al perfil integrado y muestra **SNAP** a secas. No
esperes objetivos distintos de los enumerados arriba; la compatibilidad más allá
de ellos no está decidida.

**Distancias en gris.** Cualquier distancia más cercana de lo que el objetivo puede
enfocar, o sin calibración para ese objetivo, se muestra en gris. La franja salta
las entradas en gris al girar el dial. Si fuerzas una distancia en gris, Snap se
detiene y muestra **Unavailable** (no disponible); se conserva tu última distancia
válida.

**Cambiar de objetivo apaga Snap.** Cambiar el objetivo con Snap encendido lo
retira. Monta un objetivo compatible y vuelve a empezar.

## Qué cambia mientras Snap está encendido

- **El disparo táctil queda desactivado (versión 1).** Snap y el disparo táctil
  todavía no funcionan juntos. Apaga el **disparo táctil** y el **horquillado de
  enfoque** antes de pulsar Fn1. Si alguno está activado, Fn1 muestra
  **Turn off touch shutter** (apaga el disparo táctil) o **Turn off focus
  bracketing** (apaga el horquillado de enfoque) en vez de arrancar Snap. Apaga el
  ajuste y el aviso se borra; la siguiente pulsación de Fn1 arranca Snap.
- **El enfoque es manual y fijo.** La cámara no autoenfoca. El dial delantero sigue
  ajustando el diafragma, y el dial trasero sigue ajustando la compensación de
  exposición cuando la franja de distancias está cerrada.
- **El botón de bloqueo de exposición sigue funcionando.** Si has asignado el
  bloqueo de exposición (AEL) a un botón, puedes medir una zona brillante y
  recomponer con Snap encendido.
- **Todo el texto de Snap está en inglés.** Las etiquetas de Snap en pantalla están
  en inglés aunque el resto de los menús de tu cámara estén en otro idioma. Así las
  etiquetas quedan cortas en la pantalla de la cámara.

## Límites y qué no está en la versión 1

- **Sin disparo táctil con Snap** (previsto para una versión posterior).
- **Sin "snap a hiperfocal" a disparo completo.** El salto estilo GR a un enfoque
  lejano al pulsar el disparador a fondo es solo una idea de la versión dos, no
  está en la versión 1.
- **La distancia no se guarda.** Vuelve a 2 m en cada encendido.
- **El Ready puede caer antes del disparo.** Pulsar el disparador a medio recorrido
  o a fondo puede retirar **Ready** si el enfoque no se puede confirmar; soltar el
  disparador no lo devuelve. Vuelve a aplicar la distancia si necesitas un **Ready**
  fresco.
- **Snap falla de forma segura.** Si una entrada parece tardía, repetida o
  incompleta, Snap no adivina: muestra **Unavailable** y se apaga. Es deliberado.

## Resolución de problemas

- **Snap muestra "Unavailable".** Pulsa **Fn1** una vez para borrar el aviso, suelta
  el botón y vuelve a pulsar **Fn1** para intentar la misma distancia. Si cambiaste
  de objetivo, monta primero uno compatible.
- **"Lens not supported" (objetivo no compatible).** El objetivo montado no se
  reconoce, o no tiene ninguna distancia utilizable. Monta un objetivo compatible;
  el aviso se borra solo al hacerlo. Snap permanece apagado hasta que lo vuelvas a
  arrancar.
- **La distancia que quiero está en gris.** Está más cerca de lo que el objetivo
  puede enfocar, o ese objetivo no tiene calibración para ella. Elige otra
  distancia.
- **Fn1 dice "Turn off touch shutter" / "Turn off focus bracketing".** Apaga ese
  ajuste y vuelve a pulsar **Fn1**.
- **Aparece "SNAP TEST".** Se está usando un perfil experimental de la tarjeta SD
  para este objetivo. Es lo esperado con un perfil de la SD y marca calibración de
  prueba.
- **Se queda en "Focusing" y nunca llega a "Ready".** La cámara no pudo confirmar la
  distancia en este intento. Apaga y enciende Snap de nuevo, o elige una distancia
  distinta.

## Véase también

- [Elige una distancia de Snap y haz una foto](../SNAP_FLOW.md) — el recorrido detallado del diseño.
- [Diseño de la interfaz de Snap Focus](../SNAP_UI_DESIGN.md) — las decisiones de interfaz y las preguntas abiertas.
- [Prototipo interactivo](../prototype/snap-flow.html) — prueba los controles sin conexión en un navegador.
