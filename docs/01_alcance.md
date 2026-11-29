# Alcance y criterios de aceptación

## Qué entrega el proyecto

Un índice compuesto de **exposición multiamenaza** para cada depósito del Catastro de Relaves Sernageomin 2025, con su incertidumbre, validación contra casos históricos, una API, un mapa interactivo y una ficha por depósito.

**Público objetivo:** fiscalizadores (Sernageomin, SMA), consultoras ambientales y geotécnicas, y equipos de cierre o reproceso de relaves en mineras. En entrevista: roles de analítica y reportería en minería.

## Reglas de honestidad

1. **Exposición, no riesgo de falla.** El índice combina amenaza sísmica, población cercana, cercanía a cursos de agua, magnitud del depósito y estado. No usa datos de estabilidad física (factor de seguridad, diseño validado), así que no estima probabilidad de falla ni lo insinúa.
2. **Empresas tal como figuran en la fuente pública.** Los nombres y RUT vienen del catastro de Sernageomin sin edición; un lugar alto en el ranking indica exposición del entorno, no mala gestión de la empresa.
3. **Datos imputados a la vista.** Los depósitos sin magnitud informada se imputan y quedan marcados (`magnitude_imputed`) en API, mapa y ficha.
4. **Entorno declarado.** Corre 100 % en Databricks Free Edition (Unity Catalog, Lakeflow Declarative Pipelines y Jobs, Databricks Apps), sin cuenta de pago. Las Apps se apagan a las 24 h y el cómputo tiene una cuota diaria. La arquitectura de producción (workspace de pago, Auto Loader, cómputo dedicado) es un **diseño documentado, no implementado** (`docs/04_arquitectura.md`).
5. **Narrativa sin cifras inventadas.** El modelo de lenguaje (Foundation Model API de Databricks) solo redacta; toda cifra de la ficha sale del registro y se verifica antes de mostrarse.

## Fuera de alcance

Probabilidad de falla, scraping del Centro Sismológico Nacional, PGA de GEM, imputación de volumen con modelos de ML y Power BI (este último solo si se postula a un aviso que lo pida).

## Criterios de aceptación (se verifican en la Task 16)

- [x] El Job `relaves_weekly` (o `make rebuild`) corre desde cero sin errores.
- [x] `uv run pytest` en verde, pipeline Lakeflow con todas sus expectations en verde y CI en verde.
- [x] Los 839 registros del catastro quedan en silver o en cuarentena con motivo (silver + cuarentena = bronze).
- [x] La tasa de match con Cochilco está calculada y reportada, aunque sea baja.
- [x] Cada depósito rankeado tiene rango base, mediana e intervalo p05–p95 de 1.000 escenarios Monte Carlo.
- [x] `docs/05_validacion.md` informa dónde quedan Las Palmas y El Cobre, sin forzar el resultado.
- [x] La API responde `/deposito/{id}/exposicion` y `/deposito/{id}/ficha`; los excluidos responden con su motivo.
- [x] Ninguna ficha contiene una cifra que no esté en el registro ni la frase "riesgo de falla".
- [ ] README en inglés con limitaciones y cómo reproducir (hecho); capturas y reporte ejecutivo con imágenes: pendientes, porque las Apps exigen login y no se pueden capturar de forma automática
