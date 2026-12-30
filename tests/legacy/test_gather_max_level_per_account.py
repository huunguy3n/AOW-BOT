"""Chu du an 31/12: tran cap mo rieng tung tai khoan; chua dat -> 8 (config.yaml)."""
import pytest
import yaml

from bot import state
from bot.modules import gather
from tests.legacy import test_agent_gather_dispatch as ag
from web import options, server

KEY = "gather.max_level"
BASE = yaml.safe_load(open("config.yaml", encoding="utf8"))


def _store(settings):
    s = state.Store.__new__(state.Store)
    s.settings = state.drop_obsolete(settings)
    return s


def test_default_is_8_and_own_value_only_hits_that_account():
    s = _store({"global": {}, "instances": {"3": {"gather": {"max_level": 5}}}})
    assert s.cfg_for(BASE, 3)["gather"]["max_level"] == 5          # con nguyen sau khi nap lai settings.json
    assert s.cfg_for(BASE, 4)["gather"]["max_level"] == 8


def test_old_global_override_is_still_dropped():
    s = _store({"global": {"gather": {"max_level": 6}}, "instances": {}})
    assert s.cfg_for(BASE, 4)["gather"]["max_level"] == 8


def test_web_choices():
    o = next(o for o in options.INSTANCE_OPTIONS if o["key"] == KEY)
    assert [c[0] for c in o["choices"]] == [8, 7, 6, 5, 4, 3, 2, 1]
    assert server.instance_value_error(o, 5) is None
    assert server.instance_value_error(o, 9) and server.instance_value_error(o, 0) and server.instance_value_error(o, "5")


@pytest.mark.parametrize("top,want", [(8, ("alloy", 8)), (5, ("alloy", 5)), (2, ("metal", 2))])
def test_search_starts_at_the_limit(monkeypatch, top, want):
    """Cap 2: hop kim thap nhat cap 3 -> khong tim hop kim, khong mo ban do vo ich."""
    monkeypatch.setattr(gather.time, "sleep", lambda s: None)
    ctx = ag.Ctx([(3, 5)] * 60)
    ctx.mem.f.pop((1, "gather_locked:alloy"))
    ctx.cfg["gather"]["max_level"] = top
    tried = []
    monkeypatch.setattr(gather, "try_dispatch", lambda c, t, lv, mx: tried.append((t, lv, mx)) or gather.NOT_FOUND)
    gather.run(ctx)
    assert tried[0] == (*want, top)
    assert max(lv for _, lv, _ in tried) == top
