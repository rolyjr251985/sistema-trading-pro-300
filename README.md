# Sistema Trading Pro 300

Aplicación web (Streamlit) para encontrar e investigar acciones, ETFs, índices, futuros,
materias primas y criptomonedas. **Solo informa:** no envía órdenes ni se conecta a un bróker.

## Módulo 1: Radar del mercado
- Revisa las 500 empresas más grandes de NYSE y Nasdaq, el S&P 500 o unas 1,000 acciones, más 89 activos de otros grupos.
- Marca los activos con RSI extremo (30 o menos, 70 o más) o con divergencia, y explica el motivo.
- Usa solo velas cerradas. Las velas de 4 horas se cortan según el horario de cada mercado.
- La divergencia usa los mismos valores que el indicador "RSI Divergence" de TradingView (giros de 5 velas, separados de 5 a 60).
- La "Fuerza" solo sirve para ordenar. **No es una probabilidad y todavía no se ha probado con datos históricos.**
- La lista "En observación" se guarda en la dirección de la página.

## Módulo 2: Extremos, divergencias y trivergencias
- Mira las temporalidades que elijas (1H, 4H, diario, semanal) en todo el mercado o solo en los avisos del radar.
- Sobreventa: RSI de 30 o menos. Sobrecompra: RSI de 70 o más.
- Divergencia: la misma del radar. "Volumen confirma" indica que el MFI también se separa del precio.
- Trivergencia: al menos 3 de 4 indicadores (RSI, MACD, Squeeze Momentum y MFI) entre los mismos dos giros. Los cuatro salen del mismo precio, así que no son pruebas independientes.
- Con precios al azar, cada temporalidad dio extremo en el 9 %, divergencia en el 10 % y trivergencia en el 7 % de los casos. Falta probarlo con datos históricos.

## Módulo 3: Confluencia de temporalidades
- Busca el mismo patrón (sobreventa, sobrecompra, divergencia o trivergencia) en 2, 3 o 4 temporalidades: 1H, 4H, diario y semanal. Las señales contrarias no suman; se muestran en "En contra".
- Tendencia: alcista si el precio y su media de 20 están por encima de la media de 50; bajista si los dos están por debajo.
- "Frente al S&P" compara el cambio de los últimos 3 meses.
- Con 300 series de precios al azar, el 10 % dio confluencia en 2 o más temporalidades y el 3 % en 3 o más. Falta probarlo con datos históricos.

## Módulo 4: Clima del mercado y sentimiento
- Clima: tendencia y media de 200 días del S&P 500 y el Nasdaq, VIX y cuántas de las 500 acciones más grandes están sobre su media de 200 días. Para Bitcoin, su tendencia y su media de 200 días.
- Multitud (0 a 100): promedio de miedo y codicia, inversionistas pequeños en futuros, opciones según CNN y, en Bitcoin, compras con dinero prestado. Se lee al revés: si casi todos compran, cuidado.
- Explicaciones: reglas fijas en `radar/lectura.py`. Un activo "se mueve" si su cambio de un mes es al menos 0.75 veces lo normal para él. No leen noticias.
- Liquidez: liquidez neta de la Fed (balance menos cuenta del Tesoro menos repo inverso), M1 y M2 de EE. UU. y China, M2 de la zona euro y M2 global (las tres sumadas, con cambio de moneda fijo).
- Crédito: ETFs XBB, XB, XCCC y HYG frente a IEI. No se copian los índices ICE BofA de FRED porque su dueño prohíbe reproducirlos; se enlazan.
- Fuentes gratis: Yahoo, CNN, Alternative.me, CFTC (semanal), Kraken, FRED, Banco Central Europeo y Eastmoney (China, no oficial). Si una no responde, la pantalla lo dice.
- Los umbrales de los avisos son reglas generales. Falta probarlos con datos históricos.

## Módulo 5: Informe de un activo
- Se busca por nombre o símbolo, de 1 hora a mensual. Reglas en `radar/informe.py`: cada punto vale +1, 0 o -1.
- Técnico: medias simples de 20, 40, 100 y 200, RSI, Squeeze, MACD, divergencias, temporalidad mayor y relación entre lo que se arriesga y la resistencia.
- Conclusión: "se cumplen las condiciones" solo si el técnico es favorable y no hay avisos en contra (muy comprado, resistencia cercana, empresa débil, sentimiento en contra o reporte próximo). No está probada con datos históricos.
- `data/indices.csv` (Nasdaq 100 y Dow Jones) se revisa a mano; `data/industrias.csv` traduce las industrias.

## Módulo 6: Atención urgente
- Termómetro en `radar/urgente.py`, con velas diarias y semanales. Salen los activos con 3 puntos netos o más y al menos 2 señales distintas, 10 por lado.
- Medias de 100 y 200 en diario, semanal o mensual (`zona_media`): tendencia marcada que volvió a la media, con señal extra, estado, precio que confirma y precio que anula.
- La trampa de Cava (`buscar_trampas`): rompe un mínimo o máximo previo y gira con fuerza.
- Avisa de reportes en 14 días o menos y del clima de la bolsa y de Bitcoin. Los activos gemelos (índice, futuro y ETF) salen una vez.
- Pruebas históricas en `docs/prueba-termometro.md`. No demostraron una ventaja clara; los puntos no se deben ajustar para mejorarla.

## Carpetas
| Ruta | Contenido |
|---|---|
| `app.py` | Pantalla principal y módulo 7 |
| `radar/` | Módulos 1 a 6, y ficha de cada activo |
| `data/` | Listas de activos y descripciones en español |
| `scripts/actualizar_universo.py` | Actualiza la lista de acciones |
| `tests/` | Pruebas automáticas, con precios falsos |

## Uso
```
pip install -r requirements.txt
streamlit run app.py
```
Pruebas: `pip install pytest` y luego `pytest`.

## Límites conocidos
- Los datos son de Yahoo Finance a través de `yfinance`: no es un servicio oficial, es para uso personal y puede fallar.
- La lista de acciones es una foto de una fecha. Conviene actualizarla cada mes. Las 10 criptos y los ETFs se cambian a mano en `data/otros_activos.csv`.
- No incluye sociedades limitadas (como MPLX), empresas de menos de 5 dólares ni algunas extranjeras (como AMX o ITUB).
- El módulo 7 (opciones) sigue usando la lista de activos antigua.
