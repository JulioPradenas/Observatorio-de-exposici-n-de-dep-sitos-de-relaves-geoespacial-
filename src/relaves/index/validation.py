"""Validación contra casos históricos: dónde queda cada depósito de control, sin forzar el resultado."""

import numpy as np
import pandas as pd

from relaves.config import CONTROL_CASES
from relaves.index.composite import INDICATORS

INDICATOR_LABELS = {
    "seismic": "amenaza sísmica",
    "population": "población cercana",
    "water": "cercanía a cursos de agua",
    "magnitude": "magnitud",
    "state": "estado",
}
REPORT_COLUMNS = ["deposit_id", "event", "present", "base_rank", "percentile", "p05_rank", "p95_rank"]
HIGH, LOW = 0.7, 0.3


def control_case_report(index_df: pd.DataFrame, mc_df: pd.DataFrame, cases: dict[str, str] = CONTROL_CASES) -> pd.DataFrame:
    """`percentile` = % de depósitos rankeados menos expuestos que el caso (100 * (n - rank) / n)."""
    n_ranked = len(index_df)
    scored = index_df.merge(mc_df[["deposit_id", "base_rank", "p05_rank", "p95_rank"]], on="deposit_id").set_index("deposit_id")
    rows = []
    for deposit_id, event in cases.items():
        row: dict = {"deposit_id": deposit_id, "event": event, "present": deposit_id in scored.index}
        if row["present"]:
            case = scored.loc[deposit_id]
            row.update(
                base_rank=int(case["base_rank"]),
                percentile=100 * (n_ranked - case["rank"]) / n_ranked,
                p05_rank=case["p05_rank"],
                p95_rank=case["p95_rank"],
                **{name: case[name] for name in INDICATORS},
            )
        else:
            row.update(base_rank=np.nan, percentile=np.nan, p05_rank=np.nan, p95_rank=np.nan, **dict.fromkeys(INDICATORS, np.nan))
        rows.append(row)
    return pd.DataFrame(rows, columns=[*REPORT_COLUMNS, *INDICATORS])


def _drivers(case: pd.Series) -> str:
    high = [INDICATOR_LABELS[name] for name in INDICATORS if case[name] >= HIGH]
    low = [INDICATOR_LABELS[name] for name in INDICATORS if case[name] <= LOW]
    parts = []
    if high:
        parts.append("pesan a favor de la exposición: " + ", ".join(high))
    if low:
        parts.append("la reducen: " + ", ".join(low))
    return "; ".join(parts) or "ningún indicador sobresale (todos en rango medio)"


def render_validation_md(report: pd.DataFrame, n_ranked: int) -> str:
    lines = [
        "# Validación con casos históricos",
        "",
        "Se contrasta el índice con depósitos asociados a fallas históricas. Es un chequeo de contexto, no una calibración: "
        "el resultado se reporta tal como sale, sin ajustar pesos para que los casos queden arriba.",
        "",
        "- **Las Palmas (2010)** falló por licuefacción durante el terremoto del Maule.",
        "- **El Cobre (1965)** falló durante el terremoto de 1965 en la zona central.",
        "- El índice mide la **exposición actual** (amenaza sísmica por zona NCh433, población cercana hoy, cursos de agua, "
        "magnitud y estado actuales). No reconstruye las condiciones de 1965 ni de 2010 y no estima probabilidad de falla.",
        "",
        f"Depósitos rankeados: {n_ranked}. Percentil: % de depósitos rankeados con menor exposición que el caso.",
        "",
        "| Depósito | Evento | Puesto | Percentil | Intervalo p05–p95 (1.000 escenarios) |",
        "|---|---|---|---|---|",
    ]
    for case in report.itertuples():
        if case.present:
            lines.append(
                f"| {case.deposit_id} | {case.event} | {case.base_rank} de {n_ranked} | {case.percentile:.0f} | "
                f"{case.p05_rank:.0f} a {case.p95_rank:.0f} |"
            )
        else:
            lines.append(f"| {case.deposit_id} | {case.event} | no está en el ranking | n/d | n/d |")
    lines += ["", "## Qué explica cada posición", ""]
    for _, case in report.iterrows():
        if case["present"]:
            lines.append(f"- **{case['event']}** ({case['deposit_id']}): {_drivers(case)}.")
        else:
            lines.append(f"- **{case['event']}** ({case['deposit_id']}): no está en el ranking (excluido o ausente del catastro).")
    return "\n".join(lines) + "\n"
