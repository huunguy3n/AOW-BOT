"""30/11: trang Tuy chon chi con danh sach chu du an duyet; muc an van hieu luc va duoc liet ke."""
import copy
import pathlib
import types

import pytest
import yaml

from bot.state import deep_merge
from web import options, server

ROOT = pathlib.Path(__file__).resolve().parents[2]
CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))

APPROVED = {
    "gather.priority",
    "rebels.daily_target", "rebels.join_mech_rally", "alliance.boss_attack", "campaign.only_predicted_win",
    "notify.intel_use_potions", "notify.intel_max_potions",
    "recruit.use_tickets", "rewards.use_vip_items",
    "defense.shield_on_attack", "defense.shield_hours", "defense.shield_buy_gems", "defense.gem_cap_daily",
    "defense.evacuate_troops", "warday.mode", "warday.buy_gems", "warday.renew_before_min",
    "schedule.mode", "schedule.parallel", "schedule.max_gap_min", "schedule.gather_retry_min", "speed.wait_scale",
}


def _items():
    return [o for _, items in options.GROUPS for o in items]


class Store:
    def __init__(self, settings=None):
        self.settings = settings or {"global": {}, "instances": {}}

    def snapshot(self):
        return {"instances": {}, "runner": {}}

    def cfg_for(self, base, idx=None):
        c = deep_merge(base, self.settings.get("global"))
        return c if idx is None else deep_merge(c, self.settings["instances"].get(str(idx)))

    def set_settings(self, scope, data):
        assert scope == "global"
        self.settings["global"] = deep_merge(self.settings["global"], data)

    def get_settings(self):
        return copy.deepcopy(self.settings)


def _client(store, base):
    runner = types.SimpleNamespace(base_cfg=base, mem=None, running=False, queue=[])
    return server.create_app(runner, store, types.SimpleNamespace(lines=[])).test_client()


def test_page_lists_exactly_the_approved_options():
    keys = [o["key"] for o in _items()]
    assert len(keys) == len(set(keys)) == 22 and set(keys) == APPROVED


def test_every_shown_key_has_a_config_default():
    for o in _items():
        for k in server.option_keys(o):
            assert server.get_path(CONFIG, k) is not None, k


def test_merged_vip_switch_writes_both_keys():
    store = Store()
    c = _client(store, {"instances": [], "modules": {}})
    assert c.post("/api/option", json={"key": "rewards.use_vip_items", "value": False}).status_code == 200
    assert store.settings["global"] == {"rewards": {"use_vip_items": False, "use_vip_points": False}}


@pytest.mark.parametrize("items,points,value,mixed", [(True, True, True, False), (False, False, False, False),
                                                     (True, False, False, True)])
def test_merged_vip_switch_shows_effective_state(items, points, value, mixed):
    o = next(o for o in _items() if o["key"] == "rewards.use_vip_items")
    row = server.option_row({"rewards": {"use_vip_items": items, "use_vip_points": points}}, o)
    assert (row["value"], row["mixed"]) == (value, mixed)


@pytest.mark.parametrize("key", ["gather.max_level", "agent.enabled", "rewards.use_vip_points"])
def test_hidden_option_cannot_be_posted(key):
    store = Store()
    c = _client(store, {"instances": [], "modules": {}})
    assert c.post("/api/option", json={"key": key, "value": 1}).status_code == 400
    assert store.settings["global"] == {}


def test_hidden_saved_values_stay_effective_and_are_reported():
    base = {"instances": [0, 1], "modules": {"gather": True}, "gather": {"max_level": 8, "priority": ["food"]},
            "schedule": {"parallel": 2}, "build": {"max_builders": 1}}
    saved = {"global": {"gather": {"max_level": 6, "priority": ["metal"]}, "agent": {"enabled": True}},
             "instances": {"1": {"modules": {"gather": False}, "schedule": {"mode": "agent"},
                                 "notify": {"intel_only_gold": True}, "build": {"max_builders": 2},
                                 "rebels": {"legion_levels": {"1": 30}}},
                           "8": {"build": {"max_builders": 9}}}}      # may khong con trong danh sach
    store = Store(saved)
    got = _client(store, base).get("/api/state").get_json()["hidden_saved"]
    assert {(r["scope"], r["key"]): (r["value"], r["default"]) for r in got} == {
        ("global", "gather.max_level"): (6, 8),
        (1, "build.max_builders"): (2, 1),
        (1, "rebels.legion_levels"): ({"1": 30}, None),
    }
    assert store.cfg_for(base, 1)["gather"]["max_level"] == 6 and store.cfg_for(base, 1)["build"]["max_builders"] == 2


def test_per_instance_override_of_a_shown_option_is_reported():
    # trang Tuy chon chi hien gia tri chung: may nao ghi de rieng thi phai thay
    base = {"instances": [2], "rebels": {"daily_target": 5}}
    got = server.hidden_saved({"global": {}, "instances": {"2": {"rebels": {"daily_target": 1}}}}, base)
    assert got == [{"scope": 2, "key": "rebels.daily_target", "value": 1, "default": 5,
                    "label": "rebels.daily_target", "choices": None}]
