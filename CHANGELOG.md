# Cambios

## Módulo 6: atención urgente (diciembre de 2026)
- Pasa a ser el módulo 6 y opciones el 7. Sustituye la búsqueda por cercanía a las medias de 100 y 200.
- Termómetro con los 10 más calientes para compra y para venta, con el porqué.
- Lista de activos que volvieron a su media de 100 o 200 en diario, semanal o mensual, con señal extra, estado y precios clave.
- La trampa de José Luis Cava, al alza y a la baja.
- Avisos de reportes cercanos y del clima del mercado, y botón para abrir el informe del módulo 5.
- Pruebas históricas en `docs/prueba-termometro.md`.

## Módulo 5: informe completo de un activo (diciembre de 2026)
- Búsqueda por nombre, temporalidad mensual, medias de 20, 40, 100 y 200, y niveles importantes.
- Análisis técnico, fundamental, de expertos, de sentimiento y noticias, con una conclusión.
- La ficha muestra a qué se dedica la empresa, en qué índices está y sus ventas por trimestre.
- Usa las mismas reglas de divergencias que los módulos 2 y 3.

## Módulo 4: clima del mercado y sentimiento (diciembre de 2026)
- Compradores contra vendedores con posiciones reales en futuros y opciones, leídas con opinión contraria.
- Avisos de "ojo, puede pasar esto" con VIX, dólar, petróleo, oro, bonos y amplitud del mercado.
- Explicaciones de qué puede pasar con cada movimiento y resumen "A qué prestar atención hoy".
- Liquidez de EE. UU., Europa, China y global, y bonos de empresas por nivel de riesgo.
- Los domingos por la noche, la vela diaria de futuros ya no se toma como cerrada (todos los módulos).
- Se quitó el conteo de velas verdes y rojas, que no medía compradores ni vendedores.

## Arreglo al publicar (diciembre de 2026)
- La app ya no mezcla piezas viejas y nuevas al publicar una versión (error "ImportError").

## Módulo 3: confluencia de temporalidades (diciembre de 2026)
- Busca el mismo patrón en varias temporalidades. Ya no cuenta una compra y una venta como confluencia.
- Añade la tendencia y la fuerza frente al S&P 500.
- Las 10 criptos se revisan siempre en los módulos 2, 3 y 7, y tienen su propio filtro en el 2 y el 3.

## Módulo 2: extremos, divergencias y trivergencias (diciembre de 2026)
- Una sola tabla con sobrecompra o sobreventa, divergencia, trivergencia y volumen en varias temporalidades.
- Usa la lista de activos del módulo 1 y puede partir solo de sus avisos.
- Las señales contrarias ya no se suman, y avisa qué datos faltaron (antes ponía un RSI de 50).

## Módulo 1: radar (diciembre de 2026)
- El "Escáner Cuantitativo General" pasa a ser el "Radar del Mercado": muestra candidatos, no órdenes de compra o venta.
- Lista nueva: unas 1,000 acciones (con el S&P 500), futuros de índices, ETFs de inteligencia artificial, agrícolas y criptos sin monedas de 1 dólar.
- Avisa qué activos no pudo revisar.
- La tabla de reportes ya no desaparece durante horas si Yahoo falla: se vuelve a pedir, usa una segunda vía y hay un botón "Volver a pedir".
- Ficha de cada activo en el radar y en el módulo 5: qué es, reportes, ventas, ganancias, deuda y puntos a favor y en contra.

### Cambios que también afectan a otros módulos
- RSI: marca 100 cuando solo hubo subidas (antes, 50).
- Velas de 4 horas: se cortan según el horario de cada mercado (antes, en horas UTC).
- EMA: no se dibuja si falta historia. Los gráficos descargan más historia para que la EMA 200 salga bien.
- Precios sin ajuste por dividendos, como TradingView por defecto.
- Fondo oscuro fijo: la EMA 200 es blanca y no se veía con fondo claro.
- Se quitó la librería `ta`, que no se usaba.

La versión anterior está en la rama `version-original` (commit `97ac0c9`).
