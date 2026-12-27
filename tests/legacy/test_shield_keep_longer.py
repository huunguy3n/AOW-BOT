"""26/12 (#12, chu du an: "toi da bat shield 3d, vi sao lai de 1h"): khien nguoi choi tu bat con 47 h, bot dung Hiep uoc +
hai khien 1h -> mat khien 3 ngay (khien moi THAY khien cu)."""
import types

import pytest

from bot.memory import Memory
from bot.modules import defense, warday

H = 3600
SAT = 1798243200.0           # 26/12/2026 00:00 UTC
CFG = {"warday": {"every_weeks": 2, "anchor": "2026-12-12", "renew_before_min": 12}, "defense": {}}


@pytest.mark.parametrize("text,left", [
    ("1d:23:17:01", 170221), ("14:23:17:01", 170221), ("d614:23:17:01", 170221), ("62d:05:54:58", 194098),
    ("2:05:54:58", 194098), ("d1d:00:00:01", 86401), ("dd600:59:597", 3599), ("d624:00:004", 86400),
    ("611:59:59 4", 43199), ("00:00:00", 0), ("", None), ("9:23:17:01", None)])
def test_active_left(text, left):
    assert defense.active_left(text) == left


def test_verified_despite_wrong_before():
    assert defense.verified(51797, 3597, 1, None, None, 0)        # that #12 22:05:05: da dung duoc ma bao hong
    assert not defense.verified(3595, 3597, 1, None, None, 0)
    assert not defense.verified(684, 675, 12, None, None, 0)      # that #11 02:50


def ctx_for(taps, mem=None):
    return types.SimpleNamespace(cfg=CFG, dev=types.SimpleNamespace(idx=12), mem=mem, shot=lambda: None,
                                 v=types.SimpleNamespace(find=lambda *a, **k: (100, 200, 1.0)), ensure_city=lambda: True,
                                 wait_for=lambda *a, **k: True, back_out=lambda: None,
                                 tap=lambda *a, **k: taps.append(a), tap_tpl=lambda name, **k: taps.append(name) or True)


@pytest.fixture
def panel(monkeypatch):
    monkeypatch.setattr(defense, "missing_tpls", lambda *a: [])
    monkeypatch.setattr(defense, "find_row", lambda *a: (100, 290, 1.0))
    monkeypatch.setattr(defense.ocr, "topbar", lambda img: {"gems": 10983})
    monkeypatch.setattr(defense.ocr, "text", lambda img, roi, *a, **k: "24" if roi[2] == 22 else "14:23:17:01")


def test_never_replace_longer_shield(panel):
    taps = []
    ctx = ctx_for(taps)
    assert defense.shield(ctx, hours=1, allow_buy=True, extend=True) == "active"
    assert defense.peace(ctx) == "active"
    assert defense.war_shield(ctx, 2 * H) == defense.COVERED
    assert set(taps) == {"defense/btn_shield_icon"}               # chi mo bang, khong bam 'Dung'


@pytest.mark.parametrize("remembered", [True, False])
def test_ensure_keeps_hand_made_shield(tmp_path, monkeypatch, remembered):
    now = SAT + 15 * H + 300
    mem = Memory(str(tmp_path / "m.db"))
    if remembered:
        mem.set_fact(12, "shield_until", now + 47 * H)
    opened = []
    monkeypatch.setattr(warday, "screen_shield", lambda c: ("on", None))      # dong ho khong doc duoc
    monkeypatch.setattr(defense, "recheck_left", lambda c: opened.append(1) or 47 * H)
    for n in ("peace", "shield", "war_shield"):
        monkeypatch.setattr(defense, n, lambda *a, **k: pytest.fail("khong duoc dung khien"))
    ctx = ctx_for([], mem)
    assert warday.ensure(ctx, warday.wcfg(CFG), warday.days_for(mem, 12, CFG, now), now) == 0
    assert bool(opened) is not remembered
    assert float(mem.fact(12, "shield_until")) == pytest.approx(now + 47 * H)


def test_ensure_still_renews_when_really_expiring(tmp_path, monkeypatch):
    now = SAT + 15 * H
    mem = Memory(str(tmp_path / "m.db"))
    mem.set_fact(12, "peace_at", now - 10 * H)                    # Hiep uoc dang hoi
    monkeypatch.setattr(warday, "screen_shield", lambda c: ("on", 600))
    monkeypatch.setattr(defense, "recheck_left", lambda c: 595)
    monkeypatch.setattr(defense, "war_shield", lambda *a, **k: 12)
    assert warday.ensure(ctx_for([], mem), warday.wcfg(CFG), warday.days_for(mem, 12, CFG, now), now) == 1


def test_dialog_read_again_while_fading_in(monkeypatch):
    from bot import buttons
    b = [types.SimpleNamespace(x=156, y=602), types.SimpleNamespace(x=383, y=602)]
    reads, taps, open_ = iter(["", "chu tuong lx"]), [], [True]
    monkeypatch.setattr(defense.time, "sleep", lambda s: None)
    monkeypatch.setattr(buttons, "find", lambda *a: b if open_[0] else [])
    monkeypatch.setattr(buttons, "read_text", lambda *a: "")
    monkeypatch.setattr(defense.ocr, "text", lambda *a, **k: next(reads, "trang tai truoc se bi thay the"))
    ctx = types.SimpleNamespace(shot=lambda: 1, tap=lambda x, y, **k: (taps.append((x, y)), open_.__setitem__(0, False)))
    assert defense.confirm_dialog(ctx) and taps == [(383, 602)]
