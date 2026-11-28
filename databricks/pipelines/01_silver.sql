-- Databricks notebook source
-- Silver: catastro normalizado, cuarentena, empresas y match con Cochilco.
-- Convención: cada sentencia lleva `AS` solo en una línea; el test de sintaxis separa por ahí.

-- COMMAND ----------

CREATE OR REFRESH MATERIALIZED VIEW workspace.relaves_silver.catastro_clean
COMMENT 'Los 839 registros del catastro con nombres en inglés, blancos a NULL y motivo de exclusión'
AS
SELECT
    ID AS deposit_id,
    NULLIF(TRIM(CASE WHEN LOWER(TRIM(RUT_EMPRES)) = 'sin rut conocido' THEN NULL ELSE RUT_EMPRES END), '') AS company_rut,
    NULLIF(TRIM(NOMBRE_EMP), '') AS company_name,
    NULLIF(
        TRIM(REGEXP_REPLACE(
            REGEXP_REPLACE(TRANSLATE(UPPER(NOMBRE_EMP), 'ÁÉÍÓÚÜÑ', 'AEIOUUN'), '[^A-Z0-9 ]', ' '),
            r'\b(S A|SA|SPA|LTDA|CIA|SOC|SOCIEDAD|COMPANIA|MINERA)\b',
            ' '
        )),
        ''
    ) AS company_key_raw,
    NULLIF(TRIM(NOMBRE_FAE), '') AS facility_name,
    NULLIF(TRIM(NOMBRE_INS), '') AS installation_name,
    NULLIF(TRIM(TIPO_DEPOS), '') AS deposit_type,
    NULLIF(TRIM(METODO_CON), '') AS construction_method,
    NULLIF(TRIM(RECURSO), '') AS resource,
    NULLIF(TRIM(TIPO_MINER), '') AS mineral_type,
    CUT_REG AS cut_region,
    REGION AS region,
    COMUNA AS comuna,
    CUT_COM AS cut_comuna,
    NULLIF(TRIM(ESTADO_INS), '') AS state,
    LATITUD AS lat,
    LONGITUD AS lon,
    NANVL(TONELAJE_A, CAST(NULL AS DOUBLE)) AS authorized_tonnage_t,
    NANVL(VOL_AUTORI, CAST(NULL AS DOUBLE)) AS authorized_volume_m3,
    NANVL(VOL_ACTUAL, CAST(NULL AS DOUBLE)) AS current_volume_m3,
    geometry_wkt,
    CASE
        WHEN UPPER(TRIM(ESTADO_INS)) = 'ELIMINADO' THEN 'eliminado'
        WHEN LATITUD IS NULL OR LONGITUD IS NULL OR ISNAN(LATITUD) OR ISNAN(LONGITUD) OR (LATITUD = 0 AND LONGITUD = 0) THEN 'no_coordinates'
        WHEN LONGITUD NOT BETWEEN -76.0 AND -66.0 OR LATITUD NOT BETWEEN -56.0 AND -17.0 THEN 'outside_chile_bbox'
        WHEN known_state.state IS NULL THEN 'unknown_state'
    END AS exclusion_reason
FROM workspace.relaves_bronze.catastro_relaves AS catastro
LEFT JOIN workspace.relaves_silver.state_scores AS known_state ON UPPER(TRIM(catastro.ESTADO_INS)) = known_state.state

-- COMMAND ----------

CREATE OR REFRESH MATERIALIZED VIEW workspace.relaves_silver.stg_catastro (
    CONSTRAINT deposit_id_not_null EXPECT (deposit_id IS NOT NULL) ON VIOLATION FAIL UPDATE,
    CONSTRAINT state_accepted EXPECT (state IN ('ABANDONADO', 'INACTIVO', 'EN REVISION', 'ACTIVO', 'EN CONSTRUCCION')) ON VIOLATION FAIL UPDATE
)
COMMENT 'Depósitos rankeables: catastro limpio sin los enviados a cuarentena'
AS
SELECT
    * EXCEPT (exclusion_reason, company_key_raw),
    REGEXP_REPLACE(company_key_raw, r'\s+', ' ') AS company_key
FROM workspace.relaves_silver.catastro_clean
WHERE exclusion_reason IS NULL

-- COMMAND ----------

CREATE OR REFRESH MATERIALIZED VIEW workspace.relaves_silver.quarantine_catastro (
    CONSTRAINT exclusion_reason_accepted EXPECT (exclusion_reason IN ('eliminado', 'no_coordinates', 'outside_chile_bbox', 'unknown_state')) ON VIOLATION FAIL UPDATE
)
COMMENT 'Registros fuera del ranking, consultables con su motivo'
AS
SELECT deposit_id, exclusion_reason
FROM workspace.relaves_silver.catastro_clean
WHERE exclusion_reason IS NOT NULL

-- COMMAND ----------

CREATE OR REFRESH MATERIALIZED VIEW workspace.relaves_silver.dim_company
COMMENT 'Empresas del catastro con clave normalizada para el match con Cochilco'
AS
SELECT
    company_key,
    ANY_VALUE(company_name) AS company_name,
    ANY_VALUE(company_rut) AS company_rut,
    COUNT(*) AS n_deposits
FROM workspace.relaves_silver.stg_catastro
WHERE company_key IS NOT NULL
GROUP BY company_key

-- COMMAND ----------

CREATE OR REFRESH MATERIALIZED VIEW workspace.relaves_silver.int_cochilco_match
COMMENT 'Un registro por depósito rankeable: si su empresa aparece en Cochilco por clave normalizada'
AS
WITH cochilco_names AS (
    SELECT company AS name FROM workspace.relaves_bronze.cochilco_produccion
    UNION
    SELECT mine AS name FROM workspace.relaves_bronze.cochilco_produccion
),
cochilco_keys AS (
    SELECT DISTINCT
        NULLIF(
            TRIM(REGEXP_REPLACE(
                REGEXP_REPLACE(
                    REGEXP_REPLACE(TRANSLATE(UPPER(name), 'ÁÉÍÓÚÜÑ', 'AEIOUUN'), '[^A-Z0-9 ]', ' '),
                    r'\b(S A|SA|SPA|LTDA|CIA|SOC|SOCIEDAD|COMPANIA|MINERA)\b',
                    ' '
                ),
                r'\s+',
                ' '
            )),
            ''
        ) AS company_key
    FROM cochilco_names
)
SELECT
    stg.deposit_id,
    stg.company_key,
    cochilco_keys.company_key IS NOT NULL AS matched
FROM workspace.relaves_silver.stg_catastro AS stg
LEFT JOIN cochilco_keys ON stg.company_key = cochilco_keys.company_key
