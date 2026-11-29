-- Databricks notebook source
-- Gold: indicadores por depósito rankeable y tasa de match con Cochilco.

-- COMMAND ----------

CREATE OR REFRESH MATERIALIZED VIEW workspace.relaves_gold.gold_exposure_indicators (
    CONSTRAINT deposit_id_not_null EXPECT (deposit_id IS NOT NULL) ON VIOLATION FAIL UPDATE,
    CONSTRAINT seismic_ao_g_not_null EXPECT (seismic_ao_g IS NOT NULL) ON VIOLATION FAIL UPDATE,
    CONSTRAINT pop_5km_not_null EXPECT (pop_5km IS NOT NULL) ON VIOLATION FAIL UPDATE,
    CONSTRAINT river_distance_not_null EXPECT (river_distance_m IS NOT NULL) ON VIOLATION FAIL UPDATE,
    CONSTRAINT magnitude_not_null EXPECT (magnitude_t IS NOT NULL) ON VIOLATION FAIL UPDATE,
    CONSTRAINT state_score_not_null EXPECT (state_score IS NOT NULL) ON VIOLATION FAIL UPDATE
)
COMMENT 'Indicadores de exposición por depósito rankeable. Exposición, no probabilidad de falla'
AS
WITH type_median AS (
    SELECT deposit_type, MEDIAN(authorized_tonnage_t) AS median_t
    FROM workspace.relaves_silver.stg_catastro
    WHERE authorized_tonnage_t > 0 AND deposit_type IS NOT NULL
    GROUP BY deposit_type
),
global_median AS (
    SELECT MEDIAN(authorized_tonnage_t) AS median_t
    FROM workspace.relaves_silver.stg_catastro
    WHERE authorized_tonnage_t > 0
)
SELECT
    stg.deposit_id,
    stg.company_name,
    stg.company_rut,
    stg.facility_name,
    stg.region,
    stg.comuna,
    stg.cut_comuna,
    stg.deposit_type,
    stg.construction_method,
    stg.state,
    stg.lat,
    stg.lon,
    features.h3_r7,
    seed.seismic_zone,
    CASE seed.seismic_zone WHEN 1 THEN 0.20 WHEN 2 THEN 0.30 WHEN 3 THEN 0.40 END AS seismic_ao_g,
    features.pop_2km,
    features.pop_5km,
    features.pop_10km,
    features.river_distance_m,
    stg.authorized_tonnage_t,
    stg.authorized_volume_m3,
    stg.current_volume_m3,
    CASE WHEN stg.authorized_tonnage_t > 0 THEN stg.authorized_tonnage_t ELSE COALESCE(type_median.median_t, global_median.median_t) END AS magnitude_t,
    NOT COALESCE(stg.authorized_tonnage_t > 0, FALSE) AS magnitude_imputed,
    state_scores.state_score,
    features.quakes_m6_100km
FROM workspace.relaves_silver.stg_catastro AS stg
LEFT JOIN workspace.relaves_bronze.features_geo AS features ON stg.deposit_id = features.deposit_id
LEFT JOIN workspace.relaves_silver.nch433_zonas_comuna AS seed ON stg.cut_comuna = seed.cut_comuna
LEFT JOIN workspace.relaves_silver.state_scores AS state_scores ON stg.state = state_scores.state
LEFT JOIN type_median ON stg.deposit_type = type_median.deposit_type
CROSS JOIN global_median

-- COMMAND ----------

CREATE OR REFRESH MATERIALIZED VIEW workspace.relaves_gold.gold_cochilco_match_rate
COMMENT 'Tasa de match entre empresas del catastro y Cochilco, total y para depósitos abandonados'
AS
SELECT
    COUNT(*) AS n_deposits,
    SUM(CAST(match.matched AS INT)) AS n_matched,
    ROUND(AVG(CAST(match.matched AS INT)), 4) AS match_rate,
    ROUND(AVG(CASE WHEN stg.state = 'ABANDONADO' THEN CAST(match.matched AS INT) END), 4) AS match_rate_abandoned
FROM workspace.relaves_silver.int_cochilco_match AS match
INNER JOIN workspace.relaves_silver.stg_catastro AS stg ON match.deposit_id = stg.deposit_id
