"""26/12 (#11 ho khien 18:12-18:14 giua ngay chien tranh): Hiep uoc dang chuan bi -> dung khien 1h hien HAI hop xac nhan."""
import types

import pytest

from aowbot.domain import warday as W
from bot import scheduler
from bot.memory import Memory
from bot.modules import defense

H = 3600
SAT = 1798243200.0           # 26/12/2026 00:00 UTC, ngay chien tranh (warday.anchor 12/12, 2 tuan / lan)
CFG = {"warday": {"every_weeks": 2, "anchor": "2026-12-12", "renew_before_min": 12}}


def test_second_dialog_answered_after_confirm(monkeypatch):
    taps = []
    ctx = types.SimpleNamespace(cfg={"defense": {}}, dev=types.SimpleNamespace(idx=11), shot=lambda: None,
                                v=types.SimpleNamespace(), ensure_city=lambda: True, wait_for=lambda *a, **k: True,
                                back_out=lambda: None, tap=lambda *a, **k: taps.append(a),
                                tap_tpl=lambda name, **k: taps.append(name) or True)
    monkeypatch.setattr(defense, "missing_tpls", lambda *a: [])
    monkeypatch.setattr(defense, "find_row", lambda *a: (100, 290, 1.0))
    monkeypatch.setattr(defense, "_snap", lambda *a: None)
    monkeypatch.setattr(defense, "_spent_today", lambda c: 0)
    monkeypatch.setattr(defense, "confirm_dialog", lambda c: taps.append("hop 2") or True)
    monkeypatch.setattr(defense, "recheck_left", lambda c: H)
    monkeypatch.setattr(defense.ocr, "text", lambda img, roi, *a, **k: "25" if roi[2] == 22 else "00:11:00")
    monkeypatch.setattr(defense.ocr, "topbar", lambda img: {"gems": 467865})
    assert defense.shield(ctx, hours=1, allow_buy=False, extend=True) == "shielded"
    assert taps.index("hop 2") > taps.index("common/btn_confirm")


def test_verified_when_new_shield_replaces_old():
    assert defense.verified(40 * 60, H - 20, 1, None, None, 0)
    assert not defense.verified(660, 648, 1, None, None, 0)       # that 18:01:42


def test_peace_overrides_longer_shield():
    c = W.wcfg(CFG["warday"])
    peace = SAT + 11 * H
    day = peace + 24 * H
    assert W.peace_override(c, day, peace + 600, peace) == peace + 9 * H
    assert W.peace_override(c, day, peace + 2 * H, peace) == day       # doc sau khi Hiep uoc da len -> tin man hinh
    assert W.peace_override(c, peace + 1800, peace + 600, peace) == peace + 1800
    assert W.peace_override(c, day, peace - H, peace) == day           # doc truoc khi bam: khong biet
    assert W.peace_override(c, None, peace, peace) is None


@pytest.fixture
def mem(tmp_path):
    return Memory(str(tmp_path / "m.db"))


def test_war_retry_skips_min_gap(mem, monkeypatch):
    now = SAT + 11 * H
    mem.log_run(1, 0, "observe", now - 10, 5, "ok", ret=0)
    mem.set_fact(0, "stamina_claim_at", now)
    monkeypatch.setattr(scheduler, "last_visit_end", lambda m, i: now)
    mem.set_fact(0, "shield_until", now + 5 * 60)
    v = scheduler.decide_one(mem, 0, ["warday", "observe"], {"warday": True, "observe": True}, CFG, now)
    assert v.at <= now + scheduler.WAR_RETRY_S and "warday" in v.steps
    mem.set_fact(0, "shield_until", now + 8 * H)
    assert scheduler.decide_one(mem, 0, ["warday", "observe"], {"warday": True, "observe": True}, CFG, now).at >= now + 600
