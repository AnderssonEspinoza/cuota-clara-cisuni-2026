# Cuota Clara

Cobranzas preventivas para el track Millennium de **HACK[CIS] UNI 2026**. Predice riesgo de atraso de siete días, prioriza la revisión de casos y propone contactos de apoyo con aprobación humana.

## Entrega

[Repositorio público](https://github.com/AnderssonEspinoza/cuota-clara-cisuni-2026) · [Video demo](entrega/Cuota-Clara-demo.mp4) · [Presentación PDF](entrega/Cuota-Clara-presentacion.pdf)

| Archivo | Contenido |
|---|---|
| `predicciones/predicciones_contrato.csv` | 492 contratos, solo pagos al 1 nov 2026, etiqueta de siete días corregida |
| `predicciones/predicciones_cuota.csv` | 702 cuotas elegibles, solo pagos al 1 nov 2026 |
| `entrega/Cuota-Clara-presentacion.pdf` | Siete láminas |
| `entrega/Cuota-Clara-demo.mp4` | Demostración de menos de un minuto |
| `docs/RESULTADOS.md` | Comparación retrospectiva y limitaciones |

El video y el prototipo público usan **casos sintéticos**. Los CSV son las predicciones reales solicitadas por el organizador. No contienen recorridos, teléfonos, datos de pagos ni credenciales.

## Ver el prototipo sin instalar dependencias

Python 3.10 o posterior:

```bash
python3 src/servidor.py --demo --port 8786
```

Abrir <http://127.0.0.1:8786>. Buscar un caso, filtrar prioridad, revisar el expediente, preparar una gestión y registrar la revisión. El planificador permite simular capacidades del 10%, 20% y 30%. Ningún botón envía mensajes ni aplica sanciones.

Para ver localmente los resultados del reto, después de ejecutar el modelo:

```bash
python3 src/servidor.py --port 8787
```

## Abrir el panel local con los archivos del reto

Con Python, pandas y openpyxl instalados, pasa las rutas del Excel y de las dos
plantillas. Este comando verifica las cohortes y cruza los antecedentes de pagos
con las probabilidades guardadas en `predicciones/`.

```sh
python src/cargar_reto.py "ruta/al/Excel.xlsx" "ruta/plantilla_predicciones.csv" "ruta/plantilla_predicciones_cuota.csv"
python src/servidor.py --port 8787
```

Añade `--regenerar-contratos` o `--regenerar-cuotas` a `cargar_reto.py` para
entrenar con solo pagos, regenerar el CSV elegido y actualizar el panel en la
misma ejecución. Puedes combinar ambas opciones.

Abre http://127.0.0.1:8787. Los expedientes muestran las cuotas del segundo
entregable que correspondan a cada contrato. Los resultados del cruce se guardan
en `resultados/`, fuera de Git. El modo público se sigue iniciando con `--demo`.

En el panel local, **Ver mapa GPS** consulta el historial de la unidad si
`MILLENNIUM_API_KEY` está configurada en el entorno del servidor. La vista usa
un día a la vez del 25 de octubre al 8 de noviembre (hora de Lima). El mapa
resalta los distritos con señal y dibuja su secuencia observada, con flechas
entre centros distritales y sin unir los periodos con señal insuficiente.
Durante la reproducción, un marcador sigue las franjas GPS aproximadas de 15
minutos y muestra el distrito observado. La línea del día agrupa la actividad
en bloques de cinco minutos y une los bloques consecutivos del mismo tipo.
Un estado predomina cuando ocupa al menos cuatro minutos del bloque.
Estas consultas son para el mapa del
expediente y no cambian los cortes ni las probabilidades de la entrega.
El navegador recibe identificadores de distritos e intervalos agregados de actividad.
La cartografía pública de Lima y Callao proviene de
[Perú GeoJSON](https://github.com/joseluisq/peru-geojson-datasets) (licencia MIT
incluida junto al archivo).

## Reproducir las predicciones

El organizador debe proporcionar el Excel y las plantillas. **No están en GitHub.** Colocarlos en `datos/` con estos nombres:

- `millennium-cuotas-y-pagos-1nov.xlsx`
- `plantilla_predicciones.csv`
- `plantilla_predicciones_cuota.csv`

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python src/modelo.py
python -m unittest discover -s tests -v
```

`modelo.py` lee archivos locales y entrena los dos modelos con historial de pagos. Para reproducir la comparación histórica con un modelo combinado se necesitan las muestras GPS del evento. La consulta del mapa se hace desde el servidor del panel local.

Descarga GPS autorizada y con caché:

```bash
export MILLENNIUM_API_KEY='colocar-la-llave-solo-en-tu-terminal'
python src/descargar_gps.py --workers 4 --interval 1
```

La llave nunca se agrega al repositorio. El descargador también admite el material oficial guardado localmente en `privado/material.json`. Consulta ventanas de seis horas, no el historial completo: 20 sep, 4 oct, 11 oct, 18 oct, 1 nov y 8 nov de 2026. La descarga inicial puede tardar; no repite archivos ya guardados. Las respuestas incluyen datos confidenciales y sólo deben conservarse durante el evento. Los dos procesos usados para la primera descarga se limitaron conjuntamente por debajo del máximo publicado; ejecutar una sola instancia es lo recomendado.

Para regenerar las láminas: `python src/presentacion.py`. El PDF usa fuentes DejaVu Sans instaladas en Linux. La demo grabada puede reproducirse con `src/grabar_demo.cjs` y la narración local; no necesita servicios pagos.

## Método y cambio de regla

- **Variables de pagos:** atraso observable, cuotas completadas, pendientes, pagos parciales, demoras recientes y calendario. No usa identificadores como variables predictivas.
- **Comparación histórica con GPS:** se evaluó cobertura de intervalos, velocidad, movimiento y distancia observada en muestras de seis horas. La telemetría queda para la consulta del mapa en el panel.
- **Modelo:** gradient boosting con imputación explícita de valores desconocidos a -1 e indicador de falta de muestra GPS. Esto no equivale a imputar cero actividad.
- **Validación purgada:** etiquetas de entrenamiento maduras antes del corte de validación. Un holdout temporal por tarea; no es una prueba independiente posterior a la selección.
- **Contrato:** alguna cuota alcanza siete días de atraso dentro de los 14 días posteriores al corte. Para el corte del 1 nov, el séptimo día tiene que caer entre el 2 y el 15 nov, inclusive. Una cuota que se paga con exactamente siete días de atraso cuenta.
- **Cuota:** se usa el historial de pagos al 1 nov para las 702 cuotas de la plantilla, con vencimientos del 2 al 15 nov. La cohorte excluye contratos con alguna cuota del 25 oct o anterior sin completar al corte, incluidas refinanciadas. El criterio oficial de evaluación es pago con siete días o más de atraso o cuota todavía impaga al 30 nov.
- **Refinanciación:** se reconoce cuando la cuota está marcada como «Refinanciada» y consta el pago completo de la cuota siguiente del mismo contrato. En las variables se usa la evidencia disponible al corte de predicción y en las etiquetas, la disponible al cierre de la evaluación. La exclusión de mora del segundo entregable incluye cuotas refinanciadas sin completar, conforme al aviso y a la plantilla oficial.

La comparación en [Resultados](docs/RESULTADOS.md) muestra el efecto de la corrección frente a una regla sencilla. Los dos CSV versionados usan los modelos corregidos de solo pagos. Ejecutar `python src/modelo.py` regenera ambos CSV en `predicciones/`.

Los motivos de gestión son reglas operativas sobre observaciones disponibles. **No son explicaciones causales ni una descomposición SHAP de la probabilidad.** Las probabilidades no cuentan con calibración externa de noviembre.

## Agente de desarrollo

Codex colaboró con herramientas de terminal, Python, navegador y pruebas para construir esta solución. Su aporte y la diferencia con el asistente operativo están documentados en [Uso de IA](docs/USO-DE-IA.md).

## Qué hace el asistente

Consulta las predicciones, prioriza por capacidad y prepara una gestión. El ranking usa aprendizaje automático; la política y el texto son deterministas. **No hay LLM ni agente conversacional.** La revisión se registra localmente; no hay integraciones de mensajería ni bloqueos de vehículos.

## Pruebas

```bash
python -m unittest discover -s tests -v
# Opcional, con Playwright instalado y el servidor demo encendido:
npm install --no-save playwright
npx playwright install chromium
node tests/browser.cjs
```

Se verifican invariancia frente a pagos futuros, congelación del Excel al 1 nov, exclusión del GPS posterior al vencimiento, refinanciación, valores GPS desconocidos y capacidad/revisión humana. La prueba de navegador recorre búsqueda, filtros, expediente, plan, exportación, móvil y aislamiento de archivos privados. `modelo.py` exige claves y orden exactos, 492/702 filas y probabilidades finitas entre 0 y 1.

## Datos y licencia

Código MIT. La licencia **no cubre los datos confidenciales del reto**. `datos/`, `privado/`, `resultados/` y el entorno virtual están excluidos de Git. El servidor sólo sirve rutas permitidas y escucha en `127.0.0.1`. Al cierre del evento deben eliminarse las copias confidenciales según las reglas oficiales; antes de hacerlo, confirmar con el organizador cómo conservar evidencia reproducible de la entrega sin retener datos.

Fuentes oficiales: [track Millennium](https://hackcis.lat/tracks/fintech), [bases](https://hackcis.lat/bases) y aviso privado del track del 30 de noviembre. Entrega en «Mi equipo»: repositorio, video de máximo un minuto y PDF de hasta siete láminas, hasta el **2 de diciembre de 2026, 16:00 hora de Lima**.
