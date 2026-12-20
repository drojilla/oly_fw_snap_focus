# Snap Focus para PEN-F 3101

## Estado de las fases

| Fase | Resultado |
| --- | --- |
| SF-004 | Completada. Pasaron 63 pruebas sin entradas propietarias. El contenedor oficial y su carga principal coinciden con los hashes fijados. HSL y restauración se reprodujeron byte por byte. |
| SF-005 | [Despacho offline ampliado](SF-005.md). Identificados el emisor y el receptor de la cola MF. El evento del anillo puede proceder de `pulse[0]` incluso con una lectura anterior. Falta distinguir el giro físico y seguir la ejecución del movimiento. |
| SF-006 | Ruta A3 trazada hasta el registro del controlador y retorno de transporte rastreado al callback. Capacidad del 17 mm y comportamiento físico pendientes. |
| SF-007 | Identificación offline completada. D1/AD con `0x1003` aporta pulsos y permite observar la copia efectiva. [El estado de Live View](SF-007.md#estado-y-pulsos-en-live-view) aporta distancia y pulsos con validez por posición. La asociación con una A3 en el adaptador y la semántica de parada quedan en SF-008. Compatibilidad y validación física en SF-012. |
| SF-008 | [Contrato offline](SF-008.md) implementado y probado. Las dos rutinas de parada usan el puntero guardado en el contexto y pueden devolver cero con una respuesta reutilizada. Falta vincular la parada a A3 y validar los límites físicos del 17 mm. |
| SF-009 | [Completada offline](SF-009.md). Controlador y calibración integrados con datos sintéticos. Faltan mediciones del objetivo en SF-012. |
| SF-010 | [Validación offline completada](SF-010.md). Pasaron la suite nativa, 266 casos de Snap Focus y 31 pruebas de modelos y verificación. Se verificaron 26 preimágenes de ventanas candidatas. Un futuro parche deberá fijar las instrucciones que modifique. |
| SF-011 | [Diseño offline completado](SF-011.md). Presentación y formato de preferencias verificados en el modelo. Integración LCD/EVF, Fn y almacenamiento del firmware pendientes. |
| SF-012 | [Plan de validación](SF-012.md) preparado. Pendientes la serie con cámara de serie, una fuente de observación del transporte y la evidencia física. |

## Contrato provisional

El controlador necesita una identidad de sesión que cambie al retirar o volver a conectar el objetivo, un identificador por solicitud y una muestra que el adaptador pueda vincular a una adquisición posterior a la orden. Para indicar disponibilidad necesita éxito de transporte, fin de movimiento, posición válida y dentro de tolerancia, y plazo vigente. El modelo recibe esas condiciones como entradas sintéticas. Aún no existe un adaptador que las obtenga del firmware.

La calibración debe asociar cada distancia ofrecida a una referencia medida y registrar repetibilidad en ambos sentidos de aproximación. El alcance y la tolerancia se determinan por objetivo y preajuste. Infinito se valida como caso propio. No se asignaron pulsos, distancias o tolerancias físicas sin observaciones.

## Interfaz y persistencia propuestas

- Ajuste de disparo con estado inicial desactivado. Selección de distancia explícita y un indicador de estado visible solo al activar el modo.
- Guardar la preferencia de distancia fuera de las estructuras HSL. La ubicación concreta se decide tras verificar el ciclo de vida y el espacio de almacenamiento de 3101.
- Tras apagar, retirar el objetivo o perder la identidad de sesión, invalidar la disponibilidad. Seleccionar de nuevo, o reactivar el modo, requiere una solicitud y confirmación nuevas. Desactivar el modo devuelve el control de enfoque al flujo normal.
- Validar la convivencia con AF, HSL, cambio de banco, reinicio, retirada del objetivo y timeout antes de elegir el punto de integración.

## Evidencia y reproducción

Los informes SF-005, SF-006 y SF-007 documentan las ventanas estáticas. Ejecutar desde este directorio:

```sh
python3 -B -m unittest -v test_snap_focus_model
python3 -B check_focus_landmarks.py ../../analysis/penf_3.1/00_0100_403a0020.decoded.bin
```

Antes de ensayar un parche, se necesitan un motor nativo verificable, un probe acotado del constructor y parser, y una fuente de feedback con semántica establecida. No se preparó un parche Snap Focus ni se contactó con una cámara.


## Ejecución nativa verificada

El tar.gz servido por GNU no coincidió con el SHA-256 fijado por el constructor original. Se recuperó el commit exacto desde Git oficial y se verificaron el árbol con git fsck y los hashes de los dos archivos MN103 que comprueba el preparador. Se compiló en una copia temporal. En macOS se regeneró la tabla de registro de módulos, que había quedado vacía, usando los símbolos definidos de los propios archivos compilados. Se registraron el árbol, las fuentes y el hash final en native/toolchains/mn103-gnu-build/penf-build-verified.json.

Resultados de los 67 casos en focus-native-results.json. Desde la raíz del repositorio, con el motor construido, repetir con PYTHONPATH=tools python3 -B research/penf_snap_focus/check_focus_native.py. Son tres ventanas aisladas, con registros y memoria iniciales explícitos. El registro MMIO es un búfer aislado y no se modela un objetivo.

La conversión nativa trunca a pasos de cinco, y su salida se reduce a 16 bits. 327675 produce 0xffff y 327680 produce cero. Un valor negativo distinto de -1 también puede colisionar con 0xffff. El controlador debe validar finitud y rangos explícitos antes de convertir. Estos son límites de representación, no límites mecánicos ni calibración del 17 mm.


## Contrato de feedback y condición para avanzar

La prueba nativa simula respuestas A1 en un descriptor inicializado explícitamente. Escribe pulse[0], valid_pls_num, distancia y el valor de reloj en `state_time` (descriptor `+0x228`). El bit 0x100 puede entrar por el bit 5 del byte de estado recibido. También puede heredarse de la palabra previa si el byte recibido es cero, porque en esta ruta solo se borra la máscara 0x8 antes de combinar. Por ello queda descartado como prueba aislada de movimiento terminado o de una muestra nueva. El retorno de transporte cero tampoco identifica una posición. El callback distingue diez casos de estado verificados mediante ejecución de instrucciones originales.

Los modelos de disponibilidad y calibración pueden probarse sin firmware con python3 -B -m unittest -v test_snap_focus_model test_snap_focus_calibration. El segundo exige mediciones ópticas por objetivo y preajuste desde ambos sentidos. Su criterio de dispersión en pulsos requiere una tolerancia aportada por quien calibra. La prueba sintética no fija ese valor.

Para la primera validación física, partir de una PEN-F con firmware original 3.1 build 3101 y el M.Zuiko 17 mm f/1.8. Confirmar primero qué captura de estados o diagnóstico ya está disponible. Medir una referencia de enfoque con operación normal y registrar sesión del objetivo, evento, orden de observación, valor devuelto y evidencia óptica. Si se pueden observar los campos sin una modificación, repetir desde cerca y lejos, y repetir tras apagar o retirar el objetivo. No usar un retorno de transporte ni un solo bit como criterio de llegada. Cualquier envío de una orden de movimiento mediante diagnóstico o instalación de firmware requiere un alcance de prueba separado.


El ejecutor run_focus_checks.sh prueba en una sola ejecución los modelos, las tablas y las ventanas nativas. Siete casos adicionales verifican los tres prefijos AD en el constructor y que el parser D1 copia los bytes 2 y 3 y entrega solo el bit bajo del byte 3 al manejador de estado. Las formas B0/B1 siguen sin una lectura de posición fresca cualificada. El significado físico del bit D1 queda abierto.


## Selección de prefijo y puerta de transporte

Cinco casos nativos verifican que la selección B0/B1 depende de dos campos del canal. B1 se selecciona si el predicado de estado es verdadero o si el byte del canal es distinto de cero. El valor especial 0x0b0a da falso en el predicado. Esto no identifica el estado real del 17 mm.

Otros cinco casos ejecutan la decisión de transporte desde 0x60175f6b. Con objetivo presente simulado, tipo de descriptor cero y flags de objetivo cero, las variantes A3 con B0 y B1 dejan d2 en cero. El código siguiente devuelve 0x650a mediante el callback en esa rama. El flag 0x8000 en el descriptor de objetivo o el tipo de solicitud 1 seleccionan otra rama. Hace falta caracterizar en qué condiciones el firmware llega a esa decisión con el 17 mm. La prueba MMIO anterior construía un descriptor de bajo nivel; no demuestra que A3 supere esta puerta en cámara.

El siguiente paso es resolver el productor del estado del canal y la pertenencia de A3 a un flujo operativo de PEN-F 3101. Dos límites independientes siguen abiertos: admisión de la orden y verificación de llegada.


## Origen del indicador 0x8000 y presencia

El parser de estado en 0x60161172, referenciado desde 0x60171d08, 0x601744ad y 0x60174e1f, comprueba estado previo antes de entrar al prefijo validado. En ese prefijo lee la primera palabra de la respuesta y añade 0x8000 con OR. Con argumento de canal cero escribe descriptor principal +4, el campo de la puerta A3. Con argumento uno escribe en 0x6184dd94 y no toca el descriptor principal. Se comprobaron ambos destinos con tres valores iniciales en ejecución nativa. Por tanto, encontrar 0x8000 no demuestra que el objetivo haya anunciado soporte de A3. Sigue abierta la relación con cada estado real de conexión.

El getter usado por la puerta de transporte lee una tabla de presencia en 0xa1c3fdec y devuelve el puntero principal o secundario solo para el canal habilitado. Cinco casos nativos verifican presencia y ausencia en cada canal, más rechazo de un índice fuera del rango. Esta comprobación aporta un requisito previo a la selección del descriptor. No distingue la reconexión de un mismo objetivo ni confirma que acepte el movimiento.

Ventanas: 0x60161172..0x601611c4, 0x60171cd8..0x60171d20, 0x60174483..0x601744c8, 0x60174e15..0x60174e28, 0x60160fb1..0x60160fdf y 0x60158fe1..0x60158fee.


## Presencia y generación de sesión

El código en 0x60160ed0 asigna direcciones de almacenamiento fijas a los descriptores principal y secundario. El puntero puede repetirse entre montajes. El escritor 0x60156c94 pone presencia principal a uno después de dos comprobaciones de estado. La rutina 0x60159005 borra la entrada del canal, incluidos caminos de error que la invocan desde 0x6015ce44 y 0x6015ce9c. Dos pruebas nativas verifican que borrar un canal preserva la otra entrada.

El modelo offline crea una generación de sesión nueva al volver a observar un objetivo después de una invalidación, aunque la identidad y el puntero coincidan. La prueba de retirada y reconexión verifica que una confirmación de la sesión anterior se rechaza. Para integrarlo falta cualificar un evento de pérdida que el adaptador reciba aun si dos sondeos consecutivos ven el mismo objetivo. Los caminos verificados de borrado por software son candidatos y no establecen un evento físico exhaustivo.


## Limpieza tras perder presencia

El camino de error que llama a 0x60159005 (borrar presencia) y después a 0x60157062 prepara un mensaje con callback y entra en 0x601566d8. Este último llega a 0x60156716, que llama a 0x601612a4 antes de ejecutar el callback del mensaje. El reset copia la plantilla de 0xa1c3fe04 sobre el descriptor principal desde +4. La nueva prueba nativa usa una plantilla sintética de 568 bytes, comprueba la copia completa y verifica que el primer word y el último word centinela se conservan. El puntero de descriptor no se modifica en ese reset.

La tabla de eventos de aplicación identifica EV_LENS_DOWN (0x16), EV_SETUP_LENS (0x17) y EV_TROUBLE_LENS (0x18). Son candidatos, y la tabla sola no vincula ninguno con el camino de limpieza ni demuestra cobertura de una retirada rápida. Para la sesión de Snap Focus, el candidato más directo de invalidación sigue siendo el aviso de pérdida antes de reutilizar los campos, con cobertura de retirada y error por verificar.


## Retorno tras cancelar una transferencia

La salida de bajo nivel en 0x6017d43c conserva los bytes del último comando y pone a cero el marcador activo 0x6184e360 antes de invocar el callback con el descriptor y el estado. Tres pruebas nativas verifican esa frontera para éxito, error y 0x6cf0. El camino en 0x60181174..0x601811a5 usa 0x6cf0 al cerrar el transporte. La limpieza del marcador no elimina el callback pendiente.

El modelo ahora compara sesión y solicitud también en el retorno de transporte. Las pruebas descartan un éxito viejo, un fallo viejo y un éxito de otra sesión, incluso si la muestra de posición coincide con la solicitud nueva. Para el adaptador de firmware siguen pendientes el origen del evento de pérdida y el vínculo entre el descriptor emitido y el identificador de la solicitud.


## Vida de los descriptores y correlación de callbacks

La ruta de finalización llama primero al callback del descriptor de despacho en 0x60170c9b. El callback 0x6015c583 recupera la solicitud superior y en 0x6015c5e4..0x6015c5f0 prepara sus argumentos: descriptor superior como a0, callback alojado en +4 como a1 y estado reducido a 16 bits como d0. Tres pruebas nativas confirman esta frontera para éxito, cancelación y fallo. El descriptor de despacho se libera tras invocar el callback; la capa de respuesta de 0x60172799 también libera su propio descriptor al terminar. Los punteros pueden reutilizarse y solo se deben consultar durante su vida válida.

El modelo asocia el callback a la solicitud inmutable capturada al enviarla. Una prueba guarda el callback, instala otra solicitud con los mismos valores del objetivo e invoca después el retorno anterior. La solicitud nueva permanece pendiente hasta que llega su propio retorno. El futuro adaptador debe preservar ese contexto hasta el callback terminal y copiar antes de liberar cualquier dato que necesite conservar. Aún queda por enlazar la muestra física y establecer cómo se señaliza la pérdida real del objetivo.


## Campos reutilizados frente a muestras recibidas

La tabla en 0x601ae380 dirige el valor 2 a 0x601607a4. Esa rama lee dos halfwords (+0x24/+0x26) del descriptor apuntado por 0x6184d9b8 y los copia al búfer de parámetros de otra solicitud (+0x0c/+0x0e respecto de a2). El productor analizado en 0x6016065c guarda ahí el puntero a una solicitud 0x60. Dos casos nativos comprueban que se copian los valores que ya estaban en memoria, sin adquirir una muestra nueva en esta ventana. Los offsets coinciden numéricamente con valid_pls_num y pulse[0] del descriptor de estado del objetivo, pero pertenecen a un objeto distinto.

La ruta 0x6016556d..0x60165584 sí lee pulse[0] del descriptor principal y lo copia a una estructura secundaria sin adquirir una muestra en esa ventana. El único llamador directo localizado del parser A1 0x60162875 es 0x60172939, situado dentro de un callback de transporte. Es una frontera más sólida para una observación recién procesada, pero todavía falta comprobar si existe una consulta pasiva posterior a A3 que llene ese mismo campo.


## Dos rutas D1 actualizan pulsos sin sustituir la distancia

En el callback común, el prefijo D1 con selector 0x1003 (ASK_LD_PLS_RE, emisión D1/AD) llama desde 0x601728ec al parser 0x60162810. Un constructor separado 0x601751ef prepara D1/00 con argumentos a cero y callback 0x60175274, que llama a 0x60162968 en la rama de respuesta presente en 0x60175400. Esta segunda ruta pertenece al tipo de solicitud 6 por la tabla de 0x601bd2a4.

Cuatro casos nativos comprobaron los dos parsers con respuestas sintéticas. Ambos leen los pulsos de bytes 0–1, escriben valid_pls_num=1, guardan el byte 2 en +8, sustituyen el byte bajo del estado con el byte 3 y registran el reloj en +0x228. En ambos casos se conserva la distancia anterior del descriptor. También se conservan los bits altos de estado, incluido 0x100 si ya estaba activo. Una muestra de pulsos actualizada por D1 no vuelve reciente la distancia de A1.

El firmware ofrece una ruta de adquisición de pulsos asociada a D1/AD en análisis estático. Quedan por cualificar la compatibilidad D1 del 17 mm, la semántica física del campo y la variante B0/B1. Ventanas de reproducción: 0x601728d7..0x60172925, 0x60162810..0x60162875, 0x60162968..0x601629cd, 0x601751ef..0x60175274 y 0x601753f7..0x6017540b.


## Despacho de las respuestas AD y orden de adquisición

Cuatro ventanas de ejecución nativa verifican la selección en 0x601728d7: con D1 y selector 0x1003 se invoca el parser de pulsos 0x60162810; con D1 y selector 0x1002 se alcanza el manejador de bit 0x6015e5e2 sin pasar antes por ese parser. B0 y B1 evitan esta rama D1. El caso no cubre parsers posteriores en B0/B1.

El controlador offline ahora requiere un número de adquisición estrictamente posterior al número de emisión, además de la coincidencia de sesión y solicitud. Los casos con número ausente, anterior o igual quedan pendientes. El número representa orden causal verificado por el adaptador. La marca status_private, el orden de llegada de callbacks y la fecha en que se leyó un campo en memoria son insuficientes por sí solos.


## Respuesta normal B0/B1 + AD

Dos casos nativos ejecutan la rama de respuesta desde 0x601727ce a 0x60172b0d con descriptores sintéticos preparados como el tipo 3, selector 11 y una respuesta con bytes no cero. Para ambos prefijos, se copian los dos primeros bytes al resultado y se ponen a cero los campos de distancia y pulsos antes de liberar el búfer de respuesta. En esa ventana no se actualiza el descriptor del objetivo. Un cero en los campos del resultado de B0/B1 + AD carece de evidencia de ser una medición. El selector que utiliza el callback se lee del primer halfword del resultado en 0x6017285d, coherente con el subcomando que copia el constructor de tipo 3.

Queda como candidato principal de lectura de pulsos el selector 0x1003 con D1. La evidencia del cuerpo sigue separada de si el 17 mm acepta esa combinación.

## Parámetro de transporte de D1/AD

Cinco casos nuevos verifican que D1/AD copia al descriptor un parámetro de temporización mantenido por el cuerpo. D1/AC y B0/B1 + AD escriben cero en ese campo. SF-007 registra la evidencia del productor y consumidor. La batería queda en 91 casos nativos acotados y 9 pruebas de modelos. La compatibilidad del 17 mm, la frescura tras A3 y la confirmación de parada siguen pendientes.

El análisis posterior verificó el consumo del parámetro como límite inferior del retardo programado por el controlador. Tres casos adicionales enlazan la lectura del descriptor con la escritura a un registro simulado usando un tiempo transcurrido sintético. El total actual es de 94 casos de emulación y 9 pruebas de modelos. La reproducción sigue en `sh run_focus_checks.sh`.

El campo que actualiza D1/AD con selector `0x1002` comparte estado con los eventos `CAMON_AF_STOP` y `CAMOFF_AF_STOP`. Cuatro casos nativos verifican los flancos y la ausencia de una nueva publicación mientras el valor se mantiene. La batería suma 98 casos nativos acotados y 9 pruebas de modelos.

El callback D1/AD con selector `0x1003` requiere estado de transporte cero y puntero de respuesta presente para alcanzar el parser de pulsos. Cuatro casos nativos verifican esa frontera sin recorrer el tratamiento posterior de fallos. Total de la batería: 102 casos nativos y 9 pruebas de modelos.

La extracción de D1/AD usa cuatro bytes por el prefijo D1, independientemente del tamaño de la reserva compartida. Dos casos verifican que el recuento fijo también se registra cuando se omite la copia. Pasaron 104 casos nativos y 9 pruebas de modelos.

Se verificó en seis casos el despacho de extracción D1/AD según los bits de estado y el registro simulado `0x9bb00014`. La batería suma 110 casos nativos y 9 pruebas de modelos.

Una combinación sintética de bits puede omitir la copia de D1/AD y alcanzar la finalización del controlador con código cero. Cinco casos prueban el despacho posterior a la extracción. Total: 115 casos nativos y 9 pruebas de modelos.

La última capa D1/AD entrega código cero al callback común con recuento de cero o cuatro. Cuatro casos sintéticos cubren la transferencia del código y la conversión de errores. Total: 119 casos nativos y 9 pruebas de modelos.

## Confirmación de copia en el modelo offline

La muestra incorpora `response_copy_confirmed`, con valor inicial falso. El futuro adaptador debe confirmarlo para la misma respuesta de la que obtuvo los pulsos, con la identidad de sesión y solicitud ya exigida por el modelo. Código cero, puntero presente y recuento de cuatro son insuficientes para activar ese campo. Aun con posición coincidente y parada indicada, la muestra queda pendiente hasta obtener evidencia de copia o vencer el plazo. La batería reproducible suma 119 casos de emulación y 10 pruebas de modelos.

Se verificó que el destino del copiador del controlador y el origen del parser D1/AD se enlazan mediante el puntero del descriptor superior. Tres casos de emulación cubren la asignación. Total: 122 casos de emulación y 10 pruebas de modelos.

La emulación enlazó extractor y parser mediante los bytes del búfer reutilizado. El parser puede volver a marcar como válida una posición anterior cuando se omite la copia, y una copia nueva puede producir los mismos pulsos que la anterior. Total: 125 casos de emulación y 10 pruebas de modelos.

Dos casos enlazan las ventanas desde la decisión de extracción hasta el parser. En ambos llega código cero con recuento cuatro. El parser registra los pulsos previos en la rama que omite la copia y los nuevos en la rama que la ejecuta. Total reproducido: 127 casos de emulación y 10 pruebas de modelos.

La salida del extractor D1/AD conserva en `a3` el número de bytes efectivamente copiados. Los casos comprueban cuatro tras la copia y cero al omitirla, con el descriptor superior y el destino todavía accesibles. Sigue pendiente enlazar esta observación con una consulta emitida después de la orden A3.

Se verificó el alta del descriptor activo para A3 y D1/AD. El controlador libre instala el descriptor entrante y reinicia el estado acumulado. Si está ocupado, conserva el descriptor anterior al entrar en esa rama. Total: 130 casos de emulación y 10 pruebas de modelos.

La finalización libera la ocupación del controlador antes de entrar al callback. El callback recibe como argumento el descriptor de esa transferencia aunque el puntero global siga conservando la misma dirección en esa frontera. Tres casos verifican la entrega. Total: 133 casos de emulación y 10 pruebas de modelos.

El modelo offline distingue consultas D1/AD repetidas para una misma A3. Una copia tardía de la primera no confirma la segunda aunque la posición coincida. Las pruebas también cubren una A3 incorrecta o fallida y una observación anterior al alta. Total reproducido: 133 casos de emulación y 12 pruebas de modelos.

## Ampliación offline posterior a SF-012

Los [callbacks de Live View y D1/AD](SF-007.md#callbacks-de-estado-y-consulta-d1ad) comparten una ruta que compara el primer pulso con una referencia guardada. Un [evento del anillo](SF-005.md#qué-puede-producir-el-evento-del-anillo) puede aparecer con un pulso anterior, incluso si falta el búfer de respuesta. El adaptador necesita otra evidencia de intervención manual. Para la parada, [las dos rutinas ensayadas](SF-008.md#puntero-guardado-en-el-contexto) conservan la referencia guardada al asignar el contexto. La sesión debe invalidarse si se pierde el objetivo.

El total actual es de 266 casos acotados de emulación, 31 pruebas de modelos y verificación y 26 hashes de ventanas originales. La entrada física, los límites del 17 mm y la validación de SF-012 siguen pendientes.
