"""Chu du an 2026-11-28 (ngay chien tranh): bang Bao Ho Chien Tranh co dong vat pham "24 tieng" ma bot chua biet ->
bo qua vat pham 24h dang co, mua khien 12h 4800 kim cuong. Gio: 24h vao thu tu vat pham, khong bao gio mua; chua co
anh mau dong 24h thi tim bang OCR '24' giua dong 12h va 3 ngay."""
import types

import cv2
import numpy as np
import pytest

from aowbot.domain import warday as W
from bot.modules import defense


def test_24h_item_tried_before_any_purchase():
    opts = W.shield_options(15 * 3600, True)
    first_buy = next(i for i, (_, b) in enumerate(opts) if b)
    assert (24, False) in opts[:first_buy]
    assert (24, True) not in opts


def test_row24_y_between_12h_and_3d_needs_ocr_24():
    txt = {500: "Bao Ho Chien Tranh 24 tieng"}
    assert defense.row24_y(395, 605, lambda y: txt.get(y, "")) == 500
    assert defense.row24_y(395, None, lambda y: "Bao Ho Chien Tranh 24 tieng" if y == 500 else "") == 500
    assert defense.row24_y(395, 605, lambda y: "Bao Ho Chien Tranh 3 ngay") is None   # OCR khong ra 24 -> khong bam
    assert defense.row24_y(None, 605, lambda y: "24") is None


def test_war_order_peace_plus_1h_then_12h(monkeypatch):
    """Chu du an 2026-11-28: khien mien phi (Hiep uoc) + khien 1h che 1h chuan bi; het Hiep uoc -> 12h (mua duoc)."""
    from bot.modules import warday
    calls = []
    monkeypatch.setattr(defense, "peace", lambda ctx: calls.append("peace") or "peace")
    monkeypatch.setattr(defense, "shield", lambda ctx, **kw: calls.append((kw["hours"], kw["allow_buy"])) or "shielded")
    facts = {}
    mem = types.SimpleNamespace(set_fact=lambda i, k, v: facts.__setitem__(k, v))
    ctx = types.SimpleNamespace(mem=mem, dev=types.SimpleNamespace(idx=1))
    c = W.wcfg(None)
    assert warday.peace_bridge(ctx, c, 1000.0) == 1
    assert calls == ["peace", (1, bool(c["buy_gems"]))]
    assert facts["war_shield_until"] == 1000.0 + 3600 + 8 * 3600
    monkeypatch.setattr(defense, "shield", lambda ctx, **kw: "no_item")      # khien 1h hong -> luot sau bat ngay
    assert warday.peace_bridge(ctx, c, 2000.0) == 1 and facts["war_shield_until"] == 2000.0
    monkeypatch.setattr(defense, "peace", lambda ctx: "cooldown")
    assert warday.peace_bridge(ctx, c, 3000.0) == 0


@pytest.mark.parametrize("r3y,want", [(492, "no_item"), (598, "error")])
def test_panel_without_24h_row_is_no_item_not_error(monkeypatch, r3y, want):
    """P14 (#5 #2 06-07/12 "vat pham khien 24h -> error"): khong co vat pham 24h thi bang khong co dong do."""
    rows = {"defense/row_12h": 386, "defense/row_3d": r3y}
    v = types.SimpleNamespace(find=lambda img, n, **k: (218, rows[n], 1.0) if n in rows else None,
                              has=lambda n: n != "defense/row_24h")
    taps = []
    ctx = types.SimpleNamespace(v=v, cfg={}, dev=types.SimpleNamespace(idx=5), shot=lambda: None,
                                ensure_city=lambda: None, back_out=lambda: None, wait_for=lambda *a, **k: True,
                                tap_tpl=lambda *a, **k: True, tap=lambda *a, **k: taps.append(a))
    monkeypatch.setattr(defense.ocr, "text", lambda *a, **k: "")
    monkeypatch.setattr(defense.ocr, "topbar", lambda img: {})
    assert defense.shield(ctx, hours=24, allow_buy=False) == want
    assert not taps


def test_row24_template_is_shipped_and_distinct_from_12h():
    t24, t12 = (cv2.imread(f"templates/defense/row_{h}h.png") for h in (24, 12))
    assert t24 is not None and t24.shape[0] == t12.shape[0]
    canvas = np.zeros((960, 540, 3), np.uint8)
    canvas[386:406, 102:102 + t12.shape[1]] = t12
    assert cv2.matchTemplate(canvas, t24, cv2.TM_CCOEFF_NORMED).max() < 0.95      # nguong cua find_row
