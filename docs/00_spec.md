# Especificación (copia de Notion)

> Fuente: página "Observatorio de exposición de depósitos de relaves (geoespacial)" en la base *Ideas de proyectos* de Notion
> (https://app.notion.com/p/42608db507c281c7b37ed56db705c9e2). Copiada el 27-nov-2026, incluida la revisión de ese día.
> Si hay diferencias, manda la página de Notion.

**Propiedades:** Sector Minería · Dificultad Alta · Estado Propuesta · 8–10 semanas (≈10 h/sem) · Stack: BigQuery, dbt, Python, Geoespacial, Dagster, Gemini, Cloud Run / FastAPI, Streamlit, Looker Studio.

## Problema

El catastro de Sernageomin 2025 registra **839 depósitos de relaves**: activos, inactivos y abandonados, muchos en zonas sísmicas, cerca de centros poblados o de cursos de agua. Sernageomin, las mineras y las consultoras ambientales necesitan priorizar dónde fiscalizar, monitorear o reprocesar, y hoy esos datos están dispersos. El proyecto arma un **índice de exposición multiamenaza por depósito** (amenaza sísmica, población cercana, cercanía a cursos de agua, volumen y estado) y genera fichas automáticas. Se habla de **exposición, no de riesgo de falla**: sin datos de estabilidad física (factor de seguridad, método constructivo validado) no se modela probabilidad de falla, y el ranking nombra a empresas reales.

## Por qué destaca en entrevistas

Análisis geoespacial riguroso (índice compuesto con metodología OECD/JRC, análisis de incertidumbre y validación contra casos históricos) aplicado a la minería. Avisos relacionados: BHP Specialist Analytics, Teck Reporting Specialist (Project Controls), Manpower Especialista Power BI para proyecto minero. Esos avisos piden reportería y Power BI, no geoespacial: si se apunta a ellos, el entregable final debe ser un reporte ejecutivo o Power BI; si se apunta a consultoras ambientales o geotécnicas, calza el enfoque geoespacial.

## Fuentes de datos

- Catastro de Relaves 2025 de Sernageomin (FeatureServer GeoIDE MINVU), API REST ArcGIS, 839 puntos.
- Plataforma Pública de Relaves en ArcGIS (geoquímica, DS 248) y dashboard oficial.
- USGS FDSN Event API (sismos en GeoJSON).
- Centro Sismológico Nacional, catálogo diario (HTML).
- Cochilco, base de datos del Anuario 2000–2025 (xlsx), producción por empresa y faena.
- INE Censo (formato cartográfico por verificar); GHSL o WorldPop (raster ~100 m) para población en radio.
- NCh433 (zonificación sísmica 1, 2 o 3 por comuna); alternativa PGA de GEM.
- Red hidrográfica (DGA o Mapoteca BCN), por verificar.

## Arquitectura

Ingesta Python (Cloud Run Jobs) → GCS raw → BigQuery bronze → dbt silver/gold con tests e índice H3 → scoring (GeoPandas/BigQuery GIS, H3, índice OECD/JRC, sensibilidad, clustering) → Gemini (ficha por depósito con datos citados) y FastAPI en Cloud Run → mapa Streamlit/pydeck y reporte ejecutivo Power BI/Looker. Orquestación semanal con Dagster o Airflow.

## Fases

1. **Ingesta (sem 1–2):** extractores idempotentes con paginación (máx. 2.000 registros por request), USGS y Cochilco. Revisar CRS antes de calcular distancias.
2. **Modelado dbt (sem 3–4):** normalizar empresas y RUT, unir con Cochilco, H3, tests de calidad, cuarentena de registros sin coordenadas o con estado inválido. Medir y reportar la tasa de match con Cochilco.
3. **Modelo (sem 5–7):** índice con zona sísmica NCh433, población en radio desde raster, distancia a cursos de agua, volumen y estado, según el Handbook OECD/JRC; GISTM como marco de consecuencias. Validar contra Las Palmas (2010) y El Cobre (1965). Clustering DBSCAN/HDBSCAN complementario. Opcional: imputar volumen y tonelaje.
4. **App y API (sem 8–9):** endpoint por depósito y ficha basada en plantilla, Gemini solo para la narrativa (números desde el registro).
5. **Dashboard y README en inglés (sem 10):** mapa de priorización, reporte ejecutivo y caso de negocio de una página.

## Revisión 27-nov-2026

- Título cambiado de "riesgo" a "exposición".
- No es "a escala": 839 puntos; el argumento es el rigor metodológico. Sin Sedona.
- Amenaza sísmica: NCh433 por comuna o PGA de GEM, no conteo de sismos históricos.
- Fuentes agregadas: red hídrica y grillas de población.
- Validación: Las Palmas 2010 y El Cobre 1965.
- Revisar CRS y reportar tasa de match con Cochilco.
- Entregable final se adapta al aviso objetivo.
- Gemini solo para la narrativa.
- Prioridad: segundo en la cola, detrás del Radar CMF, salvo que se apunte a minería o consultoras.
