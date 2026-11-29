from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from relaves.app.streamlit_app import RAMP, hex_to_rgb, ramp_color

APP = str(Path(__file__).resolve().parents[2] / "src" / "relaves" / "app" / "streamlit_app.py")


@pytest.fixture
def app(snapshot_dir, monkeypatch):
    monkeypatch.setenv("SNAPSHOT_DIR", str(snapshot_dir))
    return AppTest.from_file(APP, default_timeout=60).run()


def test_app_renders_without_exceptions(app):
    assert not app.exception
    assert len(app.dataframe) >= 1


def test_disclaimer_present(app):
    assert any("no probabilidad de falla" in info.value for info in app.info)


def test_ficha_is_rendered_for_selected_deposit(app):
    assert any("# Ficha de exposición" in block.value for block in app.markdown)


def test_state_filter_narrows_table(app):
    app.sidebar.multiselect[1].set_value(["ABANDONADO"]).run()
    assert not app.exception
    assert app.dataframe[0].value["Estado"].eq("ABANDONADO").all()


def test_empty_filter_shows_warning(app):
    app.sidebar.multiselect[0].set_value(["Maule"]).run()
    app.sidebar.multiselect[1].set_value(["ABANDONADO"]).run()
    assert app.warning


def test_h3_toggle_renders(app):
    app.sidebar.checkbox[0].check().run()
    assert not app.exception


def test_ramp_endpoints():
    assert ramp_color(0, 0, 100) == hex_to_rgb(RAMP[0])
    assert ramp_color(100, 0, 100) == hex_to_rgb(RAMP[-1])
    assert ramp_color(5, 5, 5) == hex_to_rgb(RAMP[0])
