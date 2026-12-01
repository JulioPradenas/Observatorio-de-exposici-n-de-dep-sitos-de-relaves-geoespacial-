# Observatorio de exposición de depósitos de relaves (Chile)

Índice compuesto de **exposición** para los 839 depósitos del Catastro de Relaves 2025 (Sernageomin), con incertidumbre Monte Carlo, validación contra fallas históricas, una API, un mapa interactivo y una ficha por depósito. Corre completo en **Databricks Free Edition**, sin costo.

> **Exposición, no riesgo de falla.** El índice combina amenaza sísmica, población cercana, cercanía a cursos de agua, tamaño del depósito y estado operativo. No usa datos de estabilidad física, así que no estima la probabilidad de falla, y un puesto alto describe el entorno del depósito, no la gestión de su dueño.

![Mapa y ranking](docs/img/02_pagina_completa.png)

**Para presentarlo:** `make dbx-status && make dbx-up` (Databricks) o `make demo-local` (sin workspace). Pasos completos, guion de demo y solución de problemas: [docs/07_runbook.md](docs/07_runbook.md).

## Qué responde

¿Por dónde debería empezar un inspector o una consultora? Se rankean 831 depósitos (8 quedan en cuarentena como `eliminado`), cada uno con su puesto base, la mediana y el rango del percentil 5 al 95 del puesto en 1.000 escenarios metodológicos, y una ficha donde cada número es trazable a los datos.

## Arquitectura

```
Fuentes públicas -> Job de Lakeflow (semanal) -> bronze Delta -> pipeline SQL de Lakeflow (silver/gold, expectations)
                 -> scoring en Python (índice, Monte Carlo, sensibilidad) -> snapshot parquet
                 -> Databricks Apps: FastAPI + mapa Streamlit/pydeck
```

Detalle y el diseño de producción documentado pero no implementado: [docs/04_arquitectura.md](docs/04_arquitectura.md).

## Datos y método

| Fuente | Uso |
|---|---|
| Catastro de Relaves 2025 (Sernageomin) | 839 depósitos: empresa, estado, tipo, tonelaje, ubicación |
| WorldPop Chile 2025 (100 m) | población a 2, 5 y 10 km |
| HydroRIVERS v10 | distancia al curso de agua más cercano |
| NCh433 (DS 61/2011) | zona sísmica por comuna |
| USGS FDSN | sismos M6+ a menos de 100 km (contexto) |
| Anuario Cochilco | tasa de cruce de empresas (se reporta, no puntúa) |

Método (pasos OCDE/JRC para indicadores compuestos, pesos, imputación, sensibilidad): [docs/03_metodologia.md](docs/03_metodologia.md). Fuentes y construcción de la semilla sísmica: [docs/02_fuentes.md](docs/02_fuentes.md).

## Resultados

- Silver 831 + cuarentena 8 = 839 registros del catastro; todas las expectations del pipeline pasan.
- Al quitar cualquier indicador excepto *estado*, el ranking casi no cambia (Spearman >= 0,89); al quitar *estado* baja a 0,62.
- Controles históricos, reportados tal como salen: los depósitos de El Cobre (1965) quedan en los puestos 64, 87 y 356 de 831; Las Palmas (2010) en el 555. El índice mide la exposición actual y no reconstruye esos años. Ver [docs/05_validacion.md](docs/05_validacion.md).
- Fichas de ejemplo: [docs/fichas_ejemplo/](docs/fichas_ejemplo/).
- La tasa de cruce con Cochilco es 7,2 % (4,2 % en depósitos abandonados).
- Caso de negocio: [docs/06_caso_de_negocio.md](docs/06_caso_de_negocio.md).

## Cómo correrlo

Revisiones y desarrollo local:

```bash
uv sync
uv run ruff check .
uv run pytest -m "not data"
uv run python -m relaves.index.run        # puntúa data/snapshot/indicators.parquet
make demo-local                           # mapa en http://localhost:8501
```

En Databricks Free Edition (token en `DATABRICKS_TOKEN`, host en `DATABRICKS_HOST`; ver [databricks/README.md](databricks/README.md)):

```bash
PYTHONPATH=src uv run python scripts/deploy_databricks.py   # zip de código, notebooks, pipeline y job semanal
PYTHONPATH=src uv run python scripts/run_job.py             # corre todo el flujo una vez
uv run python scripts/deploy_app.py api                     # app FastAPI
uv run python scripts/deploy_app.py map                     # mapa Streamlit
make dbx-status                                             # estado de apps, job, pipeline y snapshot
make dbx-up                                                 # reinicia las apps tras el apagado de 24 h
```

API: `GET /depositos`, `GET /deposito/{id}/exposicion`, `GET /deposito/{id}/ficha`, `GET /health`. Los depósitos excluidos responden `200` con `ranked: false` y el motivo de exclusión; los id desconocidos responden `404`.

## Limitaciones

- La zona sísmica es por comuna (NCh433, tabla 4.1); en las regiones I a III y XI se lee de la figura de la norma (unos 0,1 grados de incertidumbre).
- 54 tamaños de depósito están imputados con la mediana de su tipo y quedan marcados como tales.
- HydroRIVERS omite cursos pequeños y secos, así que la cercanía al agua puede quedar subestimada en el norte.
- Free Edition: las Databricks Apps se apagan a las 24 horas y el cómputo tiene una cuota diaria; HydroSHEDS bloquea a Databricks, por lo que la capa de ríos se sube una vez a mano.
- Sin datos de estabilidad física: no hay probabilidad de falla.
