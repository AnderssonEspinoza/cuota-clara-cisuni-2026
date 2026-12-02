# Arquitectura y decisiones

```mermaid
flowchart LR
    E[Excel confidencial local] --> F[Variables disponibles al corte]
    G[API GPS con caché local] --> A[Agregación sin coordenadas]
    A --> F
    F --> V[Validación temporal purgada]
    V --> M[Modelo de pagos o pagos más GPS]
    M --> P[CSV según plantillas]
    P --> Q[Priorizar por capacidad]
    Q --> C[Comprobar cobertura]
    C --> B[Proponer contacto]
    B --> H[Revisión humana local]
```

La API publica horarios GPS en America/Lima y eventos en UTC. Sólo se extraen puntos GPS, filtrados por hora local; no se modelan eventos ni se necesitan sus páginas adicionales. `limit=1` reduce eventos irrelevantes sin truncar el historial según la documentación oficial. Las coordenadas permanecen únicamente en las respuestas de caché confidenciales y no son variables del modelo ni se incluyen en el repositorio.

Las muestras 12:00–18:00 no permiten afirmar kilometraje diario, semanal ni reducción del trabajo. La cobertura se calcula como la fracción de intervalos de 15 minutos con algún reporte. La distancia observada integra velocidades de pares consecutivos a <=5 minutos; nunca une silencios largos ni se interpreta como odómetro total.

Para cada tarea se entrenan dos modelos con iguales hiperparámetros y se compara Recall@20%. Se elige GPS sólo si mejora ese recall o empata y reduce Brier. No se promete mejora: el modelo de pagos puede ganar. La selección usa el mismo holdout reportado y, por ello, sus cifras no constituyen una evaluación final independiente.

Los primeros modelos tienen historia corta y las muestras GPS no cubren todos los domingos. Esto limita la estabilidad y el aprendizaje de cambios de actividad. Un piloto autorizado debería ampliar historia y validación, comprobar calidad GPS, calibrar probabilidades y analizar efectos del contacto con revisión humana.
