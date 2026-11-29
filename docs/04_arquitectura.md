# Arquitectura

## Versión implementada: Databricks Free Edition (costo cero)

```
Fuentes públicas ──► Lakeflow Job semanal `relaves_weekly` (lunes 06:00, America/Santiago)
 Sernageomin          1 ingesta catastro ─► 2 ingesta auxiliar ─► 3 validación semilla NCh433
 WorldPop             ─► 4 features geoespaciales ─► 5 carga bronze (Delta)
 USGS, Cochilco       ─► 6 pipeline Lakeflow SQL silver/gold (expectations)
 HydroRIVERS (manual) ─► 7 scoring Python: índice, Monte Carlo, sensibilidad, casos de control
                          │
        Unity Catalog     ▼
  workspace.relaves_bronze / _silver / _gold (Delta)  +  Volume con raw, interim y snapshot parquet
                          │
          Databricks Apps ▼  FastAPI (`relaves-api`)  ·  Streamlit + pydeck (`relaves-map`)
```

- **Código:** paquete `relaves` en `src/`, empaquetado como zip al Volume por `scripts/deploy_databricks.py`; notebooks finos que lo invocan.
- **Modelado:** SQL en un pipeline Lakeflow serverless (silver y gold como vistas materializadas, con `EXPECT ... FAIL UPDATE` y cuarentena).
- **Ficha:** datos del registro más narrativa del Foundation Model API del workspace; todo número del texto se verifica contra el registro y, si no calza, se usa solo la plantilla.
- **Servicio:** las Apps leen el snapshot parquet y no dependen de un warehouse encendido.

## Restricciones de Free Edition y cómo se resolvieron

| Restricción | Efecto | Solución |
|---|---|---|
| Apps se apagan a las 24 h | El mapa y la API no están siempre arriba | Capturas y video en `docs/img/`; reiniciar la App cuando se necesite |
| Sin acceso a HydroSHEDS desde Databricks (403) | No se puede descargar el shapefile en el Job | `rivers_chile.parquet` subido una vez al Volume; la ingesta lo omite si existe |
| `/Workspace` poco fiable para importar código desde jobs serverless | Fallos de E/S intermitentes | El código viaja como zip en un Volume |
| Cuota diaria de cómputo | El Job debe ser pequeño | El flujo completo corre en minutos |
| Las Apps no aceptan token personal | Solo se abren con login OAuth del workspace | Se prueban los endpoints dentro de un job (`10_api_smoke`) |

## Diseño de producción (no implementado)

| Componente de producción | Reemplazo en esta versión |
|---|---|
| Ingesta en contenedores programados, con almacenamiento de objetos para el crudo | Notebooks en un Job; crudo en un Volume de Unity Catalog |
| Warehouse de pago con tablas particionadas y SLA | Tablas Delta sobre cómputo serverless gratuito |
| Auto Loader o ingesta incremental con historial de corridas | Refresco completo semanal |
| API en un servicio siempre encendido, con autenticación propia y observabilidad | Databricks App con apagado a las 24 h |
| Catálogo de datos con linaje y control de acceso por rol | Unity Catalog del workspace gratuito |
| Reporte ejecutivo en una herramienta de BI | Mapa y ranking en la App |
| Alertas y monitoreo de calidad | Expectations del pipeline que detienen la actualización |
