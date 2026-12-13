"""12/12: ngay chien tranh khong gui quan thu thap o bat ky duong nao."""
import types

import pytest

from bot.modules import gather

pytestmark = pytest.mark.war_gate


def _ctx():
    return types.SimpleNamespace(cfg={"gather": {}}, mem=None, dev=types.SimpleNamespace(idx=2))


def test_war_blocked_follows_scheduler(monkeypatch):
    from bot import scheduler
    monkeypatch.setattr(scheduler, "war_blocks", lambda *a: True)
    assert gather.war_blocked(_ctx()) is True
    assert gather.run(_ctx()) == 0
    monkeypatch.setattr(scheduler, "war_blocks", lambda *a: False)
    assert gather.war_blocked(_ctx()) is False
