from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from relaves.fichas.facts import build_facts
from relaves.fichas.narrative import generate_narrative, numbers_are_grounded, render_ficha

NO_CREDENTIALS = ("DATABRICKS_HOST", "DATABRICKS_TOKEN", "DATABRICKS_CLIENT_ID", "DATABRICKS_RUNTIME_VERSION")


def _client(text):
    client = MagicMock()
    client.serving_endpoints.query.return_value = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])
    return client


def test_grounding_rejects_invented_number():
    assert not numbers_are_grounded("Viven 12.000 personas cerca.", {"pop_5km": "1.234"})


def test_grounding_accepts_formatted_number():
    assert numbers_are_grounded("Hay 1.234 personas.", {"pop_5km": "1.234"})


@pytest.mark.parametrize(("text", "fact"), [("1234,5 toneladas", "1.234,5"), ("1.234,5 toneladas", "1234.5"), ("unas 0,4 g", "0,4")])
def test_grounding_normalizes_number_formats(text, fact):
    assert numbers_are_grounded(text, {"value": fact})


def test_grounding_looks_inside_nested_values():
    assert numbers_are_grounded("Fuente del 28-11-2026.", {"sources": ["Catastro 2025 (consultado 28-11-2026)"]})


def test_grounding_allows_text_without_numbers():
    assert numbers_are_grounded("Es un depósito inactivo.", {})


def test_facts_are_formatted_strings(snapshot_dir):
    facts = build_facts("0374-7C", snapshot_dir)
    assert facts["ranked"] is True
    assert facts["pop_5km"] == "151"
    assert facts["pop_10km"] == "1.806"
    assert facts["magnitude_imputed"] == "no"
    assert facts["rank"].isdigit()
    assert facts["n_ranked"] == "40"
    assert facts["sources"]


def test_facts_mark_imputed_magnitude(snapshot_dir):
    assert build_facts("x3", snapshot_dir)["magnitude_imputed"] == "sí"


def test_facts_for_excluded_deposit(snapshot_dir):
    facts = build_facts("0999-9X", snapshot_dir)
    assert facts["ranked"] is False
    assert facts["exclusion_reason"] == "eliminado"


def test_unknown_deposit_raises_key_error(snapshot_dir):
    with pytest.raises(KeyError):
        build_facts("nope", snapshot_dir)


def test_no_api_key_returns_none_and_ficha_still_renders(snapshot_dir, monkeypatch):
    for name in NO_CREDENTIALS:
        monkeypatch.delenv(name, raising=False)
    facts = build_facts("0694-5C", snapshot_dir)
    assert generate_narrative(facts) is None
    markdown = render_ficha(facts, None)
    for key in ("rank", "pop_5km", "river_distance_m", "seismic_ao_g", "exposure_index"):
        assert facts[key] in markdown
    assert "EL COBRE" in markdown


def test_grounded_narrative_is_returned(snapshot_dir):
    facts = build_facts("0374-7C", snapshot_dir)
    text = f"El depósito está en el puesto {facts['rank']} de {facts['n_ranked']} y tiene {facts['pop_5km']} personas a 5 km."
    assert generate_narrative(facts, client=_client(text)) == text


def test_ungrounded_narrative_falls_back(snapshot_dir):
    facts = build_facts("0374-7C", snapshot_dir)
    assert generate_narrative(facts, client=_client("Viven 12.345.678 personas en el área.")) is None


def test_narrative_with_failure_phrase_falls_back(snapshot_dir):
    facts = build_facts("0374-7C", snapshot_dir)
    assert generate_narrative(facts, client=_client("Existe riesgo de falla alto en este depósito.")) is None


def test_reasoning_blocks_are_ignored(snapshot_dir):
    facts = build_facts("0374-7C", snapshot_dir)
    reasoning = {"type": "reasoning", "summary": [{"text": "Pienso en 99999 cosas"}]}
    blocks = [reasoning, {"type": "text", "text": "Depósito inactivo en Pencahue."}]
    assert generate_narrative(facts, client=_client(blocks)) == "Depósito inactivo en Pencahue."


def test_llm_error_returns_none(snapshot_dir):
    client = MagicMock()
    client.serving_endpoints.query.side_effect = RuntimeError("endpoint unavailable")
    assert generate_narrative(build_facts("0374-7C", snapshot_dir), client=client) is None


def test_prompt_contains_instructions_and_facts(snapshot_dir):
    facts = build_facts("0374-7C", snapshot_dir)
    client = _client("Depósito inactivo.")
    generate_narrative(facts, client=client)
    prompt = client.serving_endpoints.query.call_args.kwargs["messages"][0].content
    assert "Redacta 3 a 4 oraciones en español" in prompt
    assert "No hables de probabilidad de falla" in prompt
    assert "LAS PALMAS" in prompt
    assert "no percentiles" in prompt
    assert "no las redondees" in prompt


@pytest.mark.parametrize("deposit_id", ["0374-7C", "0694-5C", "x5", "0999-9X"])
def test_ficha_never_says_riesgo_de_falla(snapshot_dir, deposit_id):
    markdown = render_ficha(build_facts(deposit_id, snapshot_dir), "Texto de ejemplo.")
    assert "riesgo de falla" not in markdown.lower()
    assert "no probabilidad de falla" in markdown.lower()


def test_ficha_for_excluded_deposit_explains_reason(snapshot_dir):
    markdown = render_ficha(build_facts("0999-9X", snapshot_dir), None)
    assert "excluido del ranking" in markdown.lower()
    assert "eliminado" in markdown


def test_narrative_may_cite_radii_and_threshold(snapshot_dir):
    facts = build_facts("0374-7C", snapshot_dir)
    text = "A 2 km, 5 km y 10 km viven personas; hubo sismos de magnitud 6 o más a 100 km."
    assert numbers_are_grounded(text, facts)


def test_ficha_sections_are_separated_by_blank_lines(snapshot_dir):
    markdown = render_ficha(build_facts("0374-7C", snapshot_dir), None)
    assert "\n\n## Fuentes" in markdown
    assert "\n\n## Indicadores" in markdown


@pytest.mark.parametrize("text", ["Viven 1\u202f655 personas.", "Viven 1\u00a0655 personas.", "Viven 1.655 personas."])
def test_grounding_accepts_narrow_space_thousands(text):
    assert numbers_are_grounded(text, {"pop_5km": "1.655"})


def test_grounding_ignores_percentile_labels():
    assert numbers_are_grounded("Entre los puestos 46 (p05) y 431 (p95).", {"p05_rank": "46", "p95_rank": "431"})


def test_retries_until_a_grounded_narrative(snapshot_dir):
    facts = build_facts("0374-7C", snapshot_dir)
    good = f"Puesto {facts['rank']} de {facts['n_ranked']}."
    client = MagicMock()
    client.serving_endpoints.query.side_effect = [
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="Viven 98.765 personas."))]),
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=good))]),
    ]
    assert generate_narrative(facts, client=client) == good
    assert client.serving_endpoints.query.call_count == 2


def test_gives_up_after_max_attempts(snapshot_dir):
    client = _client("Viven 98.765 personas.")
    assert generate_narrative(build_facts("0374-7C", snapshot_dir), client=client, attempts=2) is None
    assert client.serving_endpoints.query.call_count == 2


def test_endpoint_error_is_not_retried(snapshot_dir):
    client = MagicMock()
    client.serving_endpoints.query.side_effect = RuntimeError("down")
    assert generate_narrative(build_facts("0374-7C", snapshot_dir), client=client) is None
    assert client.serving_endpoints.query.call_count == 1
