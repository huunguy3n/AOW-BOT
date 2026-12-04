"""Chu du an 02/12: uu tien loai mo dat rieng tung may (panel may); chua dat -> thu tu chung."""
import types

import pytest

from bot.state import deep_merge
from web.server import create_app

KEY = "gather.priority"
BASE = {"instances": [0, 1], "modules": {}, "notify": {}, "gather": {"priority": ["alloy", "metal", "food", "oil"]}}


class Store:
    def __init__(self):
        self.saved = {}

    def snapshot(self):
        return {"instances": {}, "runner": {}}

    def cfg_for(self, base, idx=None):
        return deep_merge(base, self.saved.get(idx))

    def set_settings(self, scope, data):
        self.saved[scope] = deep_merge(self.saved.get(scope, {}), data)

    def unset_setting(self, idx, path):
        self.saved.get(idx, {}).get("gather", {}).pop("priority", None)

    def get_settings(self):
        return {"global": {}, "instances": {str(i): d for i, d in self.saved.items()}}


def _client():
    store = Store()
    runner = types.SimpleNamespace(base_cfg=BASE, mem=None, running=False, queue=[])
    return create_app(runner, store, types.SimpleNamespace(lines=[])).test_client(), store


def _opt(c):
    return {i["idx"]: next(o for o in i["options"] if o["key"] == KEY) for i in c.get("/api/state").get_json()["instances"]}


def test_set_and_reset_priority_per_instance():
    c, store = _client()
    assert c.post("/api/instance/1/option", json={"key": KEY, "value": ["oil", "food"]}).status_code == 200
    assert store.cfg_for(BASE, 1)["gather"]["priority"] == ["oil", "food"]
    assert store.cfg_for(BASE, 0)["gather"]["priority"] == BASE["gather"]["priority"]
    o = _opt(c)
    assert o[1]["value"] == ["oil", "food"] and o[1]["own"] is True
    assert o[0]["value"] == BASE["gather"]["priority"] and o[0]["own"] is False
    assert c.post("/api/instance/1/option", json={"key": KEY, "value": None}).status_code == 200
    assert _opt(c)[1]["own"] is False and store.cfg_for(BASE, 1)["gather"]["priority"] == BASE["gather"]["priority"]


@pytest.mark.parametrize("value", [[], ["gold"], ["oil", "oil"], "oil", True])
def test_rejects_bad_priority(value):
    c, store = _client()
    assert c.post("/api/instance/1/option", json={"key": KEY, "value": value}).status_code == 400
    assert store.saved == {}
