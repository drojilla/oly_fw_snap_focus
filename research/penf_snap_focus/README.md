# Snap Focus para PEN-F 3.1 build 3101

[Estado de las fases](SNAP-FOCUS-STATUS.md) · [Entrada manual](SF-005.md) · [Orden de movimiento A3](SF-006.md) · [Posición D1/AD y estado de Live View](SF-007.md) · [Contrato de posicionamiento](SF-008.md) · [Controlador y calibración](SF-009.md) · [Validación offline](SF-010.md) · [Interfaz y persistencia](SF-011.md) · [Plan de validación física](SF-012.md)

Desde la raíz del repositorio, ejecuta `sh research/penf_snap_focus/run_focus_checks.sh`. Las pruebas de los modelos usan Python y datos sintéticos. Las pruebas de instrucciones originales usan la imagen principal decodificada y el motor MN10300 en las rutas que espera `tools/penf_emulator.py`. Consulta [REPRODUCING.md](../../REPRODUCING.md) y la [guía del emulador](../../docs/tooling/EMULATOR.md) para obtener y preparar esas dependencias localmente.

[Resultados de emulación](focus-native-results.json) y [procedencia del motor utilizado](penf-build-verified.json). La ejecución guardada contiene 266 casos de emulación y 31 pruebas de modelos y verificación. El catálogo incluye hashes del firmware original para verificar las entradas locales.
