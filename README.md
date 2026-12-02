# Cuota Clara

Cobranzas preventivas para el track Millennium de **HACK[CIS] UNI 2026**. Predice riesgo de atraso de siete días, prioriza la revisión de casos y propone contactos de apoyo con aprobación humana.

## Entrega

[Repositorio público](https://github.com/AnderssonEspinoza/cuota-clara-cisuni-2026) · [Video demo](entrega/Cuota-Clara-demo.mp4) · [Presentación PDF](entrega/Cuota-Clara-presentacion.pdf)

| Archivo | Contenido |
|---|---|
| `predicciones/predicciones_contrato.csv` | 492 contratos, corte 1 nov 2026 |
| `predicciones/predicciones_cuota.csv` | 702 cuotas, cambio de regla 30 nov |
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

`modelo.py` sólo lee archivos locales. Usa la caché GPS autorizada en `datos/gps_cache/` cuando existe. Sin esa caché, puede reproducirse el componente de pagos, pero **no la comparación ni las predicciones exactas del modelo combinado**. Para repetir la entrega completa se necesita la caché del evento o volver a descargarla mientras la API siga habilitada.

Descarga GPS autorizada y con caché:

```bash
export MILLENNIUM_API_KEY='colocar-la-llave-solo-en-tu-terminal'
python src/descargar_gps.py --workers 4 --interval 1
```

La llave nunca se agrega al repositorio. El descargador también admite el material oficial guardado localmente en `privado/material.json`. Consulta ventanas de seis horas, no el historial completo: 20 sep, 4 oct, 11 oct, 18 oct, 1 nov y 8 nov de 2026. La descarga inicial puede tardar; no repite archivos ya guardados. Las respuestas incluyen datos confidenciales y sólo deben conservarse durante el evento. Los dos procesos usados para la primera descarga se limitaron conjuntamente por debajo del máximo publicado; ejecutar una sola instancia es lo recomendado.

Para regenerar las láminas: `python src/presentacion.py`. El PDF usa fuentes DejaVu Sans instaladas en Linux. La demo grabada puede reproducirse con `src/grabar_demo.cjs` y la narración local; no necesita servicios pagos.

## Método y cambio de regla

- **Variables de pagos:** atraso observable, cuotas completadas, pendientes, pagos parciales, demoras recientes y calendario. No usa identificadores como variables predictivas.
- **Variables GPS:** cobertura de intervalos, velocidad y movimiento en una muestra de seis horas, distancia integrada sólo entre puntos separados por cinco minutos o menos. No usa latitud, longitud, domicilio ni zonas personales como variables.
- **Modelo:** gradient boosting con imputación explícita de valores desconocidos a -1 e indicador de falta de muestra GPS. Esto no equivale a imputar cero actividad.
- **Validación purgada:** etiquetas de entrenamiento maduras antes del corte de validación. Un holdout temporal por tarea; no es una prueba independiente posterior a la selección.
- **Contrato:** alguna cuota con vencimiento en las siguientes dos semanas presenta atraso >=7. Es una interpretación explícita del objetivo descrito; si el sponsor evalúa fecha de cruce de siete días en vez de fecha de vencimiento, debe ajustarse la etiqueta.
- **Cuota:** se respeta exactamente la cohorte de 702 filas. GPS del 8 nov sólo para vencimientos del 9 al 15; las cuotas del 2 al 8 usan corte del 1 nov. Pagos siempre congelados al 1 nov.
- **Refinanciación:** no es etiqueta de impago en la regla original. La exclusión de mora del segundo entregable sí incluye refinanciadas, conforme al aviso y a la plantilla oficial.

Los motivos de gestión son reglas operativas sobre observaciones disponibles. **No son explicaciones causales ni una descomposición SHAP de la probabilidad.** Las probabilidades no cuentan con calibración externa de noviembre.

## Agente de desarrollo

Codex colaboró con herramientas de terminal, Python, navegador y pruebas para construir esta solución. Su aporte y la diferencia con el asistente operativo están documentados en [Uso de IA](docs/USO-DE-IA.md).

## Qué hace el asistente

Orquesta cuatro herramientas locales: consultar predicciones, priorizar por capacidad, verificar calidad GPS y preparar una gestión. El ranking usa aprendizaje automático; la política y el texto son deterministas. **No hay LLM ni agente conversacional.** La revisión se registra localmente; no hay integraciones de mensajería ni bloqueos de vehículos.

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
