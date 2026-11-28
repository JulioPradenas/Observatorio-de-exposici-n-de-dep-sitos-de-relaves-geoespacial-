-- Databricks notebook source
-- Controles de integridad entre capas; cualquier violación detiene la actualización del pipeline.

-- COMMAND ----------

CREATE OR REFRESH MATERIALIZED VIEW workspace.relaves_gold.qa_checks (
    CONSTRAINT silver_plus_quarantine_equals_bronze EXPECT (silver_n + quarantine_n = bronze_n) ON VIOLATION FAIL UPDATE,
    CONSTRAINT gold_equals_silver EXPECT (gold_n = silver_n) ON VIOLATION FAIL UPDATE,
    CONSTRAINT deposit_id_unique EXPECT (gold_n = gold_distinct) ON VIOLATION FAIL UPDATE,
    CONSTRAINT comunas_in_seed EXPECT (missing_comunas = 0) ON VIOLATION FAIL UPDATE
)
COMMENT 'Conteos y relaciones entre bronze, silver y gold'
AS
SELECT
    (SELECT COUNT(*) FROM workspace.relaves_bronze.catastro_relaves) AS bronze_n,
    (SELECT COUNT(*) FROM workspace.relaves_silver.stg_catastro) AS silver_n,
    (SELECT COUNT(*) FROM workspace.relaves_silver.quarantine_catastro) AS quarantine_n,
    (SELECT COUNT(*) FROM workspace.relaves_gold.gold_exposure_indicators) AS gold_n,
    (SELECT COUNT(DISTINCT deposit_id) FROM workspace.relaves_gold.gold_exposure_indicators) AS gold_distinct,
    (
        SELECT COUNT(*)
        FROM workspace.relaves_silver.stg_catastro AS stg
        LEFT ANTI JOIN workspace.relaves_silver.nch433_zonas_comuna AS seed ON stg.cut_comuna = seed.cut_comuna
    ) AS missing_comunas
