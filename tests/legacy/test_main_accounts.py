"""24/12 (chu du an): tick nhieu tai khoan chinh; sua / xoa bang 'Dang de' tren web."""
import pathlib
import types

import pytest
import yaml

from bot import state
from bot.modules import siphon
from web import server

ROOT = pathlib.Path(__file__).resolve().parents[2]
CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))


@pytest.fixture
def store(monkeypatch):
    s = state.Store.__new__(state.Store)
    s.settings, s.state = {"global": {}, "instances": {}}, {}
    monkeypatch.setattr(state, "_save", lambda *a: None)
    return s


def test_default_main_is_account_1(store):
    assert store.cfg_for(CONFIG)["main_accounts"] == [1]
    assert store.cfg_for(CONFIG, 1)["account"]["main"] and store.cfg_for(CONFIG, 1)["build"]["hq_max_level"] == 30
    assert store.cfg_for(CONFIG, 11)["build"]["hq_max_level"] == CONFIG["build"]["hq_max_level"]


def test_tick_more_mains_and_untick(store):
    store.set_settings(11, {"account": {"main": True}})
    c = store.cfg_for(CONFIG, 11)
    assert c["main_accounts"] == [1, 11] and c["build"]["hq_max_level"] == 30
    assert not siphon.is_farm(c, 11) and siphon.is_farm(c, 2)
    store.set_settings(1, {"account": {"main": False}})
    c = store.cfg_for(CONFIG, 1)
    assert c["main_accounts"] == [11] and siphon.is_farm(c, 1)
    assert c["build"]["hq_max_level"] == CONFIG["build"]["hq_max_level"]


def test_hidden_rows_edit_and_delete(store):
    store.set_settings("global", {"train": {"troops_per_march": 6001}})
    store.set_settings(1, {"rebels": {"legion_levels": {"1": 30, "2": 25}}})
    runner = types.SimpleNamespace(base_cfg={**CONFIG, "instances": [0, 1]}, mem=None, running=False, queue=[])
    c = server.create_app(runner, store, types.SimpleNamespace(lines=[])).test_client()

    def post(scope, key, value):
        return c.post("/api/hidden", json={"scope": scope, "key": key, "value": value}).status_code

    assert post("1", "rebels.legion_levels", {"1": 25}) == 200
    assert store.settings["instances"]["1"]["rebels"]["legion_levels"] == {"1": 25}
    assert post("global", "train.troops_per_march", "nhieu") == 400
    assert post("global", "train.troops_per_march", None) == 200
    assert "troops_per_march" not in store.settings["global"]["train"]
    assert post("global", "schedule.mode", None) == 400          # khong co trong bang


def test_abandoned_key_is_dropped_on_load():
    s = {"global": {"train": {"troops_per_march": 6001}, "gather": {"max_level": 8, "min_level": 2}},
         "instances": {"1": {"train": {"troops_per_march": 5, "tier": 3}}}}
    assert state.drop_obsolete(s) == {"global": {"gather": {"min_level": 2}}, "instances": {"1": {"train": {"tier": 3}}}}
