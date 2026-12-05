# SECOP Procurement Graph

Proyecto de análisis de contratación pública SECOP II con datos abiertos. Las alertas estadísticas son señales para revisión; **no prueban corrupción ni permiten etiquetar a una entidad o persona como corrupta**. Los datos de personas naturales se seudonimizan antes de guardarse.

El alcance predeterminado es Atlántico desde 2019. Las fuentes, columnas, privacidad, configuración y limitaciones están documentadas en `README.md` y `docs/data_dictionary.md`.

La compuerta local ejecutada el 4 de diciembre de 2026 pasó 24 pruebas y omitió una prueba de integración de Neo4j porque el motor Linux de Docker no estaba disponible. No se ejecutó una carga real: las filas cargadas por capa, los nodos y aristas, la calidad de datos y los hallazgos estadísticos aún no están medidos. No se publican números inventados. Consulte `tasks.ps1` para ejecutar el proyecto en Windows.
