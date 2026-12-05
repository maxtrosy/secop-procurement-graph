# SECOP Procurement Graph

Proyecto de análisis de contratación pública SECOP II con datos abiertos. Las alertas estadísticas son señales para revisión; **no prueban corrupción ni permiten etiquetar a una entidad o persona como corrupta**. Los datos de personas naturales se seudonimizan antes de guardarse.

El alcance predeterminado es Atlántico desde 2019. Las fuentes, columnas, privacidad, configuración y limitaciones están documentadas en `README.md` y `docs/data_dictionary.md`.

La ejecución reproducible del 5 de diciembre de 2026 pasó 22 pruebas; dos integraciones optativas (Neo4j y privacidad de producción) quedaron omitidas en la compuerta normal. Se cargaron 188.813 contratos y 1.424 procesos únicos; dbt produjo 140 entidades, 50.235 contratistas, 2.380 fechas, 188.813 hechos de contratos, 1.424 hechos de procesos, 516 grupos de concentración y 188.813 filas SCD2. Neo4j contiene 50.375 nodos y 188.813 relaciones `AWARDED`; GDS escribió 50.375 PageRank, 50.375 comunidades Louvain y 1.018 similitudes.

La calidad encontró cero montos y departamentos faltantes en ambas capas raw. Benford (188.216 montos positivos) produjo chi-cuadrado 2.210,9423, p<0,001 y MAD 0,009461. El HHI de 516 grupos entidad-año tuvo mediana 0,179105 y p95/máximo 1,0. Ocho entidades quedaron señaladas después de Benjamini-Hochberg (α=0,05). El bunching no es estimable porque SECOP no trae los umbrales legales exactos por entidad y año; SMMLV no es un umbral. Estas señales no prueban irregularidades.

Ejecute `tasks.ps1` en Windows; los comandos equivalentes y las limitaciones están en `README.md`. Las gráficas están en `docs/img/`.
