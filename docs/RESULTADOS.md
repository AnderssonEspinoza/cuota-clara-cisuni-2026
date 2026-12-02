# Resultados retrospectivos

## Modelo corregido

Se volvió a entrenar con el Excel de Millennium y los cortes de octubre, usando sólo el historial de pagos. En cada corte se midieron los tres métodos sobre los mismos contratos y con la etiqueta corregida. La regla sencilla ordena por la proporción histórica de cuotas con siete días de atraso y, en caso de empate, por la demora de la última cuota.

| Corte | Atrasos reales | Aciertos del modelo anterior | Aciertos de la regla sencilla | Aciertos del modelo corregido | Recall@20% corregido |
|---|---:|---:|---:|---:|---:|
| 4 oct 2026 | 141 | 67 | 79 | 81 | 57,4% |
| 11 oct 2026 (validación original) | 142 | 86 | 86 | 89 | 62,7% |
| 18 oct 2026 | 147 | 85 | 90 | 91 | 61,9% |

Se evaluaron 498 contratos y se priorizaron 100 en cada corte. En el corte principal ambas versiones entrenaron con 996 registros. En los otros dos cortes, la regla corregida permitió incluir un corte de entrenamiento adicional cuya ventana de atraso ya había terminado. Los cortes históricos son cercanos entre sí y sus ventanas se superponen. Queda pendiente medir el rendimiento con los resultados de noviembre.

Como comprobación del cambio compartido de refinanciación, en la validación por cuota del 18 oct se detectaron 41 de 58 atrasos entre las 73 cuotas priorizadas. La regla sencilla detectó 41 y el modelo anterior, 40.

### Comparación con GPS real de Millennium

En el corte principal del 11 oct, los tres métodos evaluaron los mismos 498 contratos, con 142 casos positivos y 100 lugares en la lista priorizada. Se usaron muestras de la API de 12:00 a 18:00, hora de Lima, el 20 sep para entrenamiento (490 de 498 unidades con datos) y el 11 oct para validación (491 de 498). El corte de entrenamiento del 13 sep quedó incluido en ambos modelos, con GPS desconocido porque el calendario de muestras empieza el 20 sep. Las etiquetas se comprobaron con el Excel hasta el 1 nov.

| Método | Aciertos entre los 100 priorizados | Recall@20% |
|---|---:|---:|
| Modelo corregido con solo pagos | 89 | 62,7% |
| Regla sencilla | 86 | 60,6% |
| Modelo corregido con pagos y GPS | 82 | 57,7% |

Con estas muestras de seis horas y en este corte histórico, incorporar GPS redujo los aciertos en siete contratos frente al modelo de solo pagos y en cuatro frente a la regla sencilla.

Los CSV vigentes de contratos y cuotas y el panel local usan los modelos corregidos de solo pagos. El CSV por cuota conserva las 702 claves oficiales y el panel destaca las 141 cuotas de mayor riesgo. La evaluación oficial por cuota requiere los pagos al 30 nov. La consulta de GPS se hace desde el mapa del expediente.

## Entrega original

Estas métricas corresponden a validaciones históricas internas; no a los pagos de noviembre. La selección de modelo comparte este holdout, sin test independiente.

| Tarea | Corte validación | Casos | Atrasos | Recall sólo pagos | Recall pagos + GPS | Elegido |
|---|---|---:|---:|---:|---:|---|
| contrato | 2026-10-11 | 498 | 147 | 59.2% | 59.9% | pagos_gps |
| cuota | 2026-10-18 | 365 | 58 | 69.0% | 67.2% | pagos |

## Conteos y criterio

- contrato: 492 predicciones; 99 casos en el top 20% (redondeo hacia arriba); 484 predicciones con muestra GPS disponible. El modelo seleccionado puede usar sólo pagos.
- cuota: 702 predicciones; 141 casos en el top 20% (redondeo hacia arriba); 696 predicciones con muestra GPS disponible. El modelo seleccionado puede usar sólo pagos.

## Interpretación

Un incremento de recall sólo vale para esta validación, no prueba una mejora general del GPS. Si el GPS no mejora la tarea por cuota, se conserva el modelo de pagos. Las muestras de seis horas pueden no capturar cambios semanales; no se concluye que toda la telemetría sea inútil.

Las etiquetas de entrenamiento ya eran observables al corte de validación. La primera tarea valida al 11 oct; la segunda al 18 oct, con seguimiento maduro hasta el 1 nov. Los dos archivos finales conservan las claves, las columnas y el orden exactos de sus plantillas.

## Límites

- Validación retrospectiva interna; no hay resultados reales de noviembre.
- Ventanas GPS de seis horas en domingos seleccionados; no miden kilómetros diarios o semanales.
- Modelos elegidos con la misma validación: métricas de selección, sin test independiente.
- Para las métricas originales por contrato se seleccionaron las cuotas por su vencimiento en los 14 días posteriores al corte. El modelo corregido usa la fecha en que se cumplen siete días de atraso.
- Para cuotas del 2 al 8 de noviembre sólo se usa corte 1 nov; para las del 9 al 15 se permite GPS del 8 nov sin actualizar pagos posteriores al 1 nov.
