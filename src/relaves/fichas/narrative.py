"""Ficha en markdown y narrativa redactada por un LLM, con verificación de que no inventa cifras."""

import json
import os
import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from relaves.config import LLM_ENDPOINT

PROMPT = (
    "Redacta 3 a 4 oraciones en español sobre la exposición de este depósito usando solo estos datos. "
    "No agregues cifras que no estén en los datos. No hables de probabilidad de falla."
)
NOTES = (
    "- p05_rank, p95_rank y median_rank son puestos del ranking (1 = más expuesto), no percentiles.\n"
    "- quakes_m6_100km es el número de sismos de magnitud 6 o más, desde 1960, a 100 km o menos del depósito.\n"
    "- pop_2km, pop_5km y pop_10km son personas estimadas dentro de ese radio, en km.\n"
    "- Los valores norm_* van de 0 a 100 (100 = más expuesto).\n"
    "- El índice mide exposición, no probabilidad de falla.\n"
    "- Copia las cifras exactamente como aparecen en los datos: no las redondees ni las aproximes "
    "(no escribas \"unos 20 mil\" para 19.995).\n"
    "- Escribe en lenguaje natural: no uses nombres de claves (norm_seismic, p05_rank) ni etiquetas p05 o p95; di \"rango de puestos\"."
)
FORBIDDEN = re.compile(r"riesgo de falla|probabilidad de falla", re.IGNORECASE)
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
NARROW_THOUSANDS = re.compile(r"(?<=\d)[\u202f\u00a0\u2009](?=\d{3}\b)")
PERCENTILE_LABEL = re.compile(r"\bp\d{2}\b", re.IGNORECASE)
THOUSANDS_DOT = re.compile(r"^\d{1,3}(\.\d{3})+$")
THOUSANDS_COMMA = re.compile(r"^\d{1,3}(,\d{3})+$")
CREDENTIAL_ENV = ("DATABRICKS_TOKEN", "DATABRICKS_CLIENT_ID", "DATABRICKS_RUNTIME_VERSION")
TEMPLATES = Path(__file__).parent / "templates"
MAX_ATTEMPTS = 3


def _to_float(token: str) -> float:
    if "." in token and "," in token:
        decimal = "," if token.rfind(",") > token.rfind(".") else "."
        thousands = "." if decimal == "," else ","
        return float(token.replace(thousands, "").replace(decimal, "."))
    if THOUSANDS_DOT.match(token):
        return float(token.replace(".", ""))
    if THOUSANDS_COMMA.match(token):
        return float(token.replace(",", ""))
    return float(token.replace(",", "."))


def _numbers(text: str) -> set[float]:
    text = PERCENTILE_LABEL.sub(" ", NARROW_THOUSANDS.sub("", text))
    return {round(_to_float(token), 6) for token in NUMBER.findall(text)}


def _flatten(value) -> list[str]:
    if isinstance(value, dict):
        return [text for item in value.values() for text in _flatten(item)]
    if isinstance(value, (list, tuple)):
        return [text for item in value for text in _flatten(item)]
    return [str(value)]


def numbers_are_grounded(text: str, facts: dict) -> bool:
    known = _numbers(" ".join(_flatten(facts)))
    return _numbers(text) <= known


def render_ficha(facts: dict, narrative: str | None) -> str:
    environment = Environment(loader=FileSystemLoader(TEMPLATES), trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=True)
    return environment.get_template("ficha.md.j2").render(f=facts, narrative=narrative)


def _has_credentials() -> bool:
    return (bool(os.environ.get("DATABRICKS_HOST")) and any(os.environ.get(name) for name in CREDENTIAL_ENV)) or bool(
        os.environ.get("DATABRICKS_RUNTIME_VERSION")
    )


def _extract_text(content) -> str:
    if isinstance(content, str):
        return content.strip()
    blocks = content or []
    return " ".join(block.get("text", "") for block in blocks if isinstance(block, dict) and block.get("type") == "text").strip()


def generate_narrative(facts: dict, client=None, attempts: int = MAX_ATTEMPTS) -> str | None:
    """Narrativa verificada o None. Reintenta solo cuando el texto incumple las reglas; un error del endpoint corta de inmediato."""
    if not facts.get("ranked", True):
        return None
    if client is None:
        if not _has_credentials():
            return None
        from databricks.sdk import WorkspaceClient

        client = WorkspaceClient()
    from databricks.sdk.service.serving import ChatMessage, ChatMessageRole

    content = f"{PROMPT}\n\nAclaraciones sobre los datos:\n{NOTES}\n\n{json.dumps(facts, ensure_ascii=False)}"
    message = ChatMessage(role=ChatMessageRole.USER, content=content)
    for _ in range(attempts):
        try:
            response = client.serving_endpoints.query(name=LLM_ENDPOINT, messages=[message], temperature=0.2, max_tokens=800)
            text = _extract_text(response.choices[0].message.content)
        except Exception:
            return None
        if text and not FORBIDDEN.search(text) and numbers_are_grounded(text, facts):
            return text
    return None
