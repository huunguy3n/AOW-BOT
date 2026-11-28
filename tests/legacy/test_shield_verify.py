"""29/11 (#4 #5 #6 ngay chien tranh): bot ghi "MUA khien ... Da bat khien" + gem_ev 4800/500 nhung kim cuong KHONG giam,
man hinh "chua bao ho" va lich tuong con khien 9-12 h -> khong ghe lai. Sau sua: kiem lai tren bang, man hinh thang
tri nho."""
import types

import pytest

from bot.modules import defense, observe

H = 3600


@pytest.mark.parametrize("text, sec", [("2d:05:54:58", 2 * 86400 + 5 * H + 54 * 60 + 58), ("00:59:30", 3570),
                                       ("00:00:00", 0), ("", None), ("abc", None)])
def test_active_left(text, sec):
    assert defense.active_left(text) == sec


def test_verified_needs_time_or_gems():
    assert defense.verified(0, 12 * H, 12, 11829, 11829, 4800)              # thoi gian tang du
    assert not defense.verified(0, 0, 12, 11829, 11829, 4800)               # 29/11: khong doi gi -> hong
    assert not defense.verified(None, None, 12, 11829, None, 4800)          # khong doc duoc gi -> hong
    assert defense.verified(None, None, 1, 11690, 11190, 500)               # kim cuong tru that -> co
    assert defense.verified(5 * H, 0, 1, 11690, 11190, 500)                 # OCR thoi gian sai khong dan toi mua lap
    assert not defense.verified(8 * H, 8 * H + 60, 1, None, None, 0)        # vat pham: thoi gian khong tang


def test_shield_contradicts():
    now = 1_000_000.0
    assert observe.shield_contradicts(now, None, now + 12 * H, None, H) == ["war_shield_until"]
    assert observe.shield_contradicts(now, now + H, now + H, None, H) == ["shield_until", "war_shield_until"]
    assert observe.shield_contradicts(now, None, now + 9 * H, now - 300, H) == []      # Hiep uoc dang chuan bi
    assert observe.shield_contradicts(now, None, now + 9 * H, now - 2 * H, H) == ["war_shield_until"]
    assert observe.shield_contradicts(now, None, now - 60, None, H) == []                # han cu da qua


class Mem:
    def __init__(self, facts):
        self.facts = dict(facts)

    def fact(self, idx, k):
        return self.facts.get(k)

    def set_fact(self, idx, k, v):
        self.facts[k] = v


def test_stale_shield_resets_memory():
    now = 1_000_000.0
    m = Mem({"war_shield_until": now + 12 * H})
    assert observe.stale_shield(m, 6, now, {}) == ["war_shield_until"]
    assert m.facts["war_shield_until"] == now


class Ctx:
    def __init__(self):
        self.cfg = {"defense": {}}
        self.dev = types.SimpleNamespace(idx=6)
        self.taps, self.spent = [], []
        self.v = types.SimpleNamespace(find=lambda *a, **k: None)

    def ensure_city(self):
        pass

    def shot(self):
        return None

    def tap_tpl(self, name, **k):
        return name != "common/btn_confirm"

    def wait_for(self, *a, **k):
        return True

    def tap(self, x, y, **k):
        self.taps.append((x, y))

    def back_out(self):
        pass


def _setup(monkeypatch, gems_after, active_after):
    gems = iter([11829, gems_after])
    active = iter(["00:00:00", "00:00:00", active_after])
    monkeypatch.setattr(defense, "missing_tpls", lambda v, h: [])
    monkeypatch.setattr(defense, "find_row", lambda ctx, img, h: (300, 400, 0.99))
    monkeypatch.setattr(defense, "confirm_dialog", lambda ctx: False)
    monkeypatch.setattr(defense, "_snap", lambda ctx, tag: None)
    monkeypatch.setattr(defense, "_spent_today", lambda ctx: 0)
    monkeypatch.setattr(defense.ocr, "topbar", lambda img: {"gems": next(gems)})

    def text(img, roi, *a, **k):
        return next(active) if roi == defense.ACTIVE_ROI else "0"      # so vat pham khien = 0 -> mua
    monkeypatch.setattr(defense.ocr, "text", text)
    rec = []
    monkeypatch.setattr(defense, "_add_spent", lambda ctx, n, src: rec.append(n))
    return rec


def test_buy_that_did_nothing_is_not_success(monkeypatch):
    rec = _setup(monkeypatch, gems_after=11829, active_after="00:00:00")
    r = defense.shield(Ctx(), hours=12, allow_buy=True, extend=True, cap=None, src=defense.WAR_SRC)
    assert r == "unverified" and rec == []                 # khong ghi gem_ev ao


def test_real_buy_is_success(monkeypatch):
    rec = _setup(monkeypatch, gems_after=7029, active_after="11:59:50")
    r = defense.shield(Ctx(), hours=12, allow_buy=True, extend=True, cap=None, src=defense.WAR_SRC)
    assert r == "shielded" and rec == [4800]
