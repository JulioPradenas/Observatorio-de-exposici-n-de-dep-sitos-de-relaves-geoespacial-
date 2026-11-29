"""Carga bronze a tablas Delta de Unity Catalog (Databricks). `spark` se inyecta; este módulo no importa pyspark."""

import geopandas as gpd
import pandas as pd

from relaves.config import DBX_CATALOG, DBX_SCHEMAS, PATHS
from relaves.ingest.auxiliary import read_cochilco

SEED_TABLES = ("nch433_zonas_comuna", "state_scores")


def table_id(layer: str, name: str) -> str:
    return f"{DBX_CATALOG}.{DBX_SCHEMAS[layer]}.{name}"


def bronze_frames() -> dict[str, pd.DataFrame]:
    catastro_path = sorted((PATHS["raw"] / "catastro").glob("run_date=*/catastro.parquet"))[-1]
    catastro = gpd.read_parquet(catastro_path)
    catastro = pd.DataFrame(catastro.drop(columns="geometry").assign(geometry_wkt=catastro.geometry.to_wkt()))
    cochilco_path = next((PATHS["raw"] / "cochilco").glob("*.xlsx"))
    return {
        "catastro_relaves": catastro,
        "features_geo": pd.read_parquet(PATHS["interim"] / "features_geo.parquet"),
        "cochilco_produccion": read_cochilco(cochilco_path),
    }


def _spark_ready(df: pd.DataFrame) -> pd.DataFrame:
    string_columns = [column for column, dtype in df.dtypes.items() if isinstance(dtype, pd.StringDtype)]
    return df.astype({column: "object" for column in string_columns})


def write_table(spark, df: pd.DataFrame, table: str, dry_run: bool = False) -> str:
    if dry_run:
        return table
    writer = spark.createDataFrame(_spark_ready(df)).write
    writer.mode("overwrite").option("overwriteSchema", "true").saveAsTable(table)
    return table


def ensure_schemas(spark) -> None:
    for schema in DBX_SCHEMAS.values():
        spark.sql(f"CREATE SCHEMA IF NOT EXISTS {DBX_CATALOG}.{schema}")
    spark.sql(f"CREATE VOLUME IF NOT EXISTS {DBX_CATALOG}.{DBX_SCHEMAS['bronze']}.raw")


def load_seeds(spark) -> list[str]:
    written = []
    for name in SEED_TABLES:
        seed = pd.read_csv(PATHS["seeds"] / f"{name}.csv", dtype={"cut_comuna": str})
        written.append(write_table(spark, seed, table_id("silver", name)))
    return written


def main(dry_run: bool = False) -> None:
    from pyspark.sql import SparkSession

    spark = SparkSession.builder.getOrCreate()
    ensure_schemas(spark)
    for name, frame in bronze_frames().items():
        print(f"{write_table(spark, frame, table_id('bronze', name), dry_run)}: {len(frame)} rows")
    print(load_seeds(spark))


if __name__ == "__main__":
    main()
