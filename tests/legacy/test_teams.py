"""Tao doi (chu du an 2026-11-29): o "+" xanh = o trong; chon tuong theo bac vang > tim > xanh."""
import cv2
import numpy as np

from bot.modules import teams


def _img():
    return np.full((960, 540, 3), 40, np.uint8)


def _hsv_bgr(h, s, v):
    return tuple(int(c) for c in cv2.cvtColor(np.uint8([[[h, s, v]]]), cv2.COLOR_HSV2BGR)[0, 0])


def _plus(img, x, y, size=40):
    c = _hsv_bgr(60, 220, 230)
    cv2.rectangle(img, (x - 4, y - size // 2), (x + 4, y + size // 2), c, -1)
    cv2.rectangle(img, (x - size // 2, y - 4), (x + size // 2, y + 4), c, -1)


def test_green_plus_and_slots():
    img = _img()
    _plus(img, 73, 172)
    _plus(img, 172, 427)
    assert teams.green_plus(img, teams.CARD_SLOTS_ROI) == [(73, 172), (172, 427)]
    assert teams.plus_at(img, (73, 172)) and not teams.plus_at(img, (272, 172))


def test_hero_cards_ranked_by_tier_then_left():
    img = _img()
    for x, h in ((92, 140), (207, 140), (322, 22), (437, 105)):          # tim, tim, vang, xanh
        cv2.rectangle(img, (x - 42, 420), (x + 42, 525), _hsv_bgr(h, 200, 200), -1)
    cards = teams.rank_heroes(teams.hero_cards(img))
    assert [c[2] for c in cards] == ["gold", "purple", "purple", "blue"]
    assert cards[0][0] == 322 and cards[1][0] == 92


def test_main_account_off_in_settings_and_module_registered():
    import json

    from bot.runner import ORDER
    from web.options import MODULES
    names = [n for n, _ in ORDER]
    assert names.index("teams") < names.index("play") < names.index("rebels")
    assert "teams" in dict(MODULES)
    try:
        s = json.load(open("data/settings.json", encoding="utf-8"))
    except OSError:
        return
    assert s["instances"]["1"]["modules"]["teams"] is False
