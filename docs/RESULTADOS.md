# Resultados retrospectivos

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
- Etiquetas por contrato: alguna cuota con vencimiento en los siguientes 14 días alcanza atraso >=7; confirmar interpretación si el sponsor mide fecha de cruce en vez de vencimiento.
- Para cuotas del 2 al 8 de noviembre sólo se usa corte 1 nov; para las del 9 al 15 se permite GPS del 8 nov sin actualizar pagos posteriores al 1 nov.
