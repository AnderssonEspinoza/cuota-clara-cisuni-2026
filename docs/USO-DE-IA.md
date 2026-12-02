# Uso de agentes de IA

## Agente de desarrollo: Codex

Este proyecto se construyó con Codex como colaborador de desarrollo. Partió del reto oficial y sus materiales, detectó el cambio de regla del 30 de noviembre, creó la descarga con caché, implementó las variables temporales, comparó modelos, verificó los CSV y preparó el prototipo y los entregables.

Sus herramientas de trabajo fueron terminal/Python, lectura del material del equipo, navegador con Playwright, pruebas automatizadas, generación local de narración y GitHub CLI. La contribución es trazable en el código y las pruebas. El prototipo no depende de APIs de modelos externas. La revisión de definiciones, de la interpretación del objetivo y de la entrega corresponde al equipo humano.

## Componente predictivo

Un modelo de gradient boosting aprende patrones de pagos y, cuando aporta valor al holdout, señales GPS agregadas. No es un modelo generativo. La comparación conserva el modelo de sólo pagos cuando la muestra GPS no mejora la tarea.

## Asistente operativo

El prototipo coordina cuatro herramientas: consultar predicciones, seleccionar casos por capacidad, revisar calidad de señal y proponer una gestión. Su política y sus borradores de texto son deterministas. No se presenta como un LLM autónomo ni como un chat generativo. No decide sanciones, no envía mensajes y no modifica contratos.

La utilidad es conectar el ranking predictivo con un siguiente paso revisable por cobranzas. Agregar un LLM no es necesario para demostrar ese flujo; en un piloto podría evaluarse redacción local con contexto mínimo, autorización y supervisión. Esa integración no forma parte de esta entrega.
