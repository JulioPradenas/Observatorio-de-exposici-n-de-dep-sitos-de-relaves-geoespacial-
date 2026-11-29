"""Mapa de exposición, ranking con incertidumbre y ficha por depósito. Índice de exposición, no probabilidad de falla."""

import os
from pathlib import Path

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

from relaves.fichas.facts import build_facts
from relaves.fichas.narrative import generate_narrative, render_ficha
from relaves.index.composite import INDICATORS

DISCLAIMER = "Índice de exposición, no probabilidad de falla."
# Rampa secuencial de un solo tono (azul, pasos 250 a 700): claro = menor exposición, oscuro = mayor.
RAMP = ["#84b9f3", "#6aabf1", "#519ced", "#338ced", "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"]
MARK_COLOR = "#1b64be"
CHILE_VIEW = pdk.ViewState(latitude=-31.0, longitude=-70.8, zoom=4.2)


def hex_to_rgb(value: str) -> list[int]:
    return [int(value[i : i + 2], 16) for i in (1, 3, 5)]


def ramp_color(value: float, low: float, high: float) -> list[int]:
    position = 0.0 if high == low else (value - low) / (high - low)
    return hex_to_rgb(RAMP[min(int(position * len(RAMP)), len(RAMP) - 1)])


@st.cache_data(show_spinner=False)
def load_ranked(snapshot: str) -> pd.DataFrame:
    path = Path(snapshot)
    indicators = pd.read_parquet(path / "indicators.parquet")
    exposure = pd.read_parquet(path / "exposure_index.parquet").rename(columns={name: f"{name}_norm" for name in INDICATORS})
    return indicators.merge(exposure, on="deposit_id").sort_values("rank").reset_index(drop=True)


def scatter_layer(frame: pd.DataFrame) -> pdk.Layer:
    low, high = frame["exposure_index"].min(), frame["exposure_index"].max()
    data = frame.assign(
        color=frame["exposure_index"].map(lambda value: ramp_color(value, low, high)),
        label=frame["facility_name"].fillna("") + " (" + frame["deposit_id"] + ")",
        index_text=frame["exposure_index"].round(1).astype(str),
    )
    return pdk.Layer(
        "ScatterplotLayer",
        data=data[["lon", "lat", "color", "label", "index_text", "rank"]],
        get_position=["lon", "lat"],
        get_fill_color="color",
        get_line_color=[255, 255, 255],
        line_width_min_pixels=1,
        stroked=True,
        get_radius=1800,
        radius_min_pixels=4,
        radius_max_pixels=14,
        pickable=True,
    )


def hex_layer(frame: pd.DataFrame) -> pdk.Layer:
    cells = frame.groupby("h3_r7", as_index=False).agg(exposure=("exposure_index", "mean"), n=("deposit_id", "size"))
    low, high = cells["exposure"].min(), cells["exposure"].max()
    cells["color"] = cells["exposure"].map(lambda value: [*ramp_color(value, low, high), 150])
    cells["label"] = cells["n"].astype(str) + " depósito(s)"
    cells["index_text"] = cells["exposure"].round(1).astype(str)
    cells["rank"] = ""
    return pdk.Layer(
        "H3HexagonLayer", data=cells, get_hexagon="h3_r7", get_fill_color="color", extruded=False, pickable=True, stroked=False
    )


def range_chart(top: pd.DataFrame) -> alt.Chart:
    data = top.assign(name=top["rank"].astype(str) + ". " + top["facility_name"].fillna("") + " " + top["deposit_id"])
    order = data["name"].tolist()
    base = alt.Chart(data).encode(y=alt.Y("name:N", sort=order, title=None, axis=alt.Axis(labelLimit=260)))
    bars = base.mark_rule(color=MARK_COLOR, strokeWidth=2).encode(
        x=alt.X("p05_rank:Q", title="Puesto (1 = más expuesto); línea: intervalo p05 a p95 de 1.000 escenarios"), x2="p95_rank:Q"
    )
    base_point = base.mark_circle(color=MARK_COLOR, size=60, stroke="white", strokeWidth=2).encode(
        x="rank:Q", tooltip=["name", "rank", "p05_rank", "p95_rank"]
    )
    return (bars + base_point).properties(height=max(24 * len(data), 120)).configure_axis(gridColor="#e5e5e5", domainColor="#bbbbbb")


def main() -> None:
    st.set_page_config(page_title="Exposición de depósitos de relaves", layout="wide")
    st.title("Observatorio de exposición de depósitos de relaves")
    st.info(DISCLAIMER + " Catastro de Relaves Sernageomin 2025, 831 depósitos rankeados.")
    snapshot = os.environ.get("SNAPSHOT_DIR", "data/snapshot")
    ranked = load_ranked(snapshot)

    regions = st.sidebar.multiselect("Región", sorted(ranked["region"].dropna().unique()))
    states = st.sidebar.multiselect("Estado", sorted(ranked["state"].dropna().unique()))
    top_n = st.sidebar.slider("Depósitos en la tabla", 5, 100, 25)
    show_hex = st.sidebar.checkbox("Agregar por celda H3 (resolución 7)", value=False)
    filtered = ranked
    if regions:
        filtered = filtered[filtered["region"].isin(regions)]
    if states:
        filtered = filtered[filtered["state"].isin(states)]
    if filtered.empty:
        st.warning("Ningún depósito cumple los filtros.")
        return

    st.subheader(f"Mapa ({len(filtered)} depósitos; más oscuro = más expuesto)")
    layers = [hex_layer(filtered)] if show_hex else [scatter_layer(filtered)]
    tooltip = {"html": "<b>{label}</b><br/>Índice de exposición: {index_text}<br/>Puesto: {rank}"}
    st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=CHILE_VIEW, tooltip=tooltip, map_style="light"))

    st.subheader("Ranking")
    top = filtered.head(top_n)
    interval = top["p05_rank"].round().astype(int).astype(str) + " a " + top["p95_rank"].round().astype(int).astype(str)
    table = pd.DataFrame(
        {
            "Puesto": top["rank"],
            "Depósito": top["deposit_id"],
            "Faena": top["facility_name"],
            "Empresa": top["company_name"],
            "Comuna": top["comuna"],
            "Estado": top["state"],
            "Índice": top["exposure_index"].round(1),
            "Intervalo p05 a p95": interval,
            "Magnitud imputada": top["magnitude_imputed"].map({True: "sí", False: "no"}),
        }
    )
    st.dataframe(table, hide_index=True, use_container_width=True)

    st.subheader("Incertidumbre de los 30 primeros")
    st.altair_chart(range_chart(filtered.head(30)), use_container_width=True)

    st.subheader("Ficha del depósito")
    options = filtered["deposit_id"] + " · " + filtered["facility_name"].fillna("")
    choice = st.selectbox("Depósito", options.tolist())
    use_llm = st.checkbox("Redactar narrativa con el LLM del workspace", value=False)
    facts = build_facts(choice.split(" · ")[0], Path(snapshot))
    st.markdown(render_ficha(facts, generate_narrative(facts) if use_llm else None))


if __name__ == "__main__":
    main()
