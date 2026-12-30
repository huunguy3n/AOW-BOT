"""Chu du an 04/12: tang ky nang + cuong hoa trang bi tuong; tuy chon theo may notify.hero_upgrade (#1 tat).

Anh that: tests/fixtures/hero/skill_tab_*.png (logs/inv/hero_tab_item 04/12 - log "0 lan bam" vi OCR nut 2 dong rong),
anh chu du an (equip_tab_owner / list_owner / equip_detail_owner / enhance_owner)."""
import os
import sys

import cv2
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from bot.modules import notify  # noqa: E402
from bot.vision import Vision  # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures", "hero")


def _img(name):
    p = os.path.join(FIX, name)
    if not os.path.exists(p):
        pytest.skip("thieu fixture " + name)
    return cv2.imread(p)


@pytest.mark.parametrize("name", ["skill_tab_i2.png", "skill_tab_i0.png"])
def test_skill_button_found_without_ocr(name):
    assert notify.skill_up_button(_img(name)) == (269, 823)


def test_skill_slots_skip_red_on_hero_art():
    slots = notify.skill_slots(_img("skill_tab_i0.png"))      # i0 co cham do gia tren hinh tuong (401,321)...
    assert slots == [(88, 240), (451, 240), (88, 469), (451, 469)]


def test_skill_button_needs_red_dot():
    img = _img("skill_tab_i2.png")
    assert notify.skill_up_button(img, dots=[]) is None


def test_equip_arrows_on_owner_shot():
    got = notify.equip_arrows(_img("equip_tab_owner.png"))
    assert len(got) == 4                                       # o thu 5 (+1, khong mui ten) khong bam
    assert (463, 400) in got or any(abs(x - 463) <= 6 and abs(y - 400) <= 6 for x, y in got)


def test_equip_cards_only_armor_icon():
    cards = notify.equip_cards(Vision(os.path.join(ROOT, "templates")), _img("list_owner.png"))
    assert len(cards) == 4                                     # 4 the ao giap; the quyen sach (Cau chuyen) bo


def test_enhance_button_right_of_quick_select():
    img = _img("enhance_owner.png")
    assert notify.enhance_button(img, (146, 647)) == (371, 647)
    assert notify.mat_cell_filled(img, (146, 647)) is not None


def test_empty_material_cell():
    img = np.full((960, 540, 3), 40, np.uint8)
    assert notify.mat_cell_filled(img, (146, 647)) is None


def test_heroes_respects_instance_option():
    class C:
        cfg = {"notify": {"hero_upgrade": False, "hero_levelup": False}}   # #1 (chu du an 04/12)  # noqa: RUF012

        def shot(self):
            raise AssertionError("khong duoc mo man tuong")
    assert notify.heroes(C()) == 0
    d = type("D", (), {"cfg": {}})()
    assert notify.hero_upgrade_on(d) is True and notify.hero_levelup_on(d) is True


def test_levelup_off_skips_level_and_exp(monkeypatch):
    """Tat tang cap (Lv) rieng: khong tang cap / dung EXP, van ky nang / trang bi."""
    calls = []
    monkeypatch.setattr(notify, "_hero_levelup", lambda c: calls.append("lv") or 0)
    monkeypatch.setattr(notify, "_hero_exp", lambda c: calls.append("exp") or 0)
    monkeypatch.setattr(notify, "_hero_star", lambda c: calls.append("star") or 0)
    monkeypatch.setattr(notify, "hero_story", lambda c: 0)
    monkeypatch.setattr(notify, "_hero_tabs", lambda c: calls.append("tabs") or 0)
    ctx = type("C", (), {"cfg": {"notify": {"hero_levelup": False}}})()
    notify.hero_detail(ctx)
    assert "lv" not in calls and "exp" not in calls and "tabs" in calls and "star" in calls
    calls.clear()
    ctx.cfg = {"notify": {"hero_upgrade": False}}
    notify.hero_detail(ctx)
    assert "lv" in calls and "exp" in calls and "tabs" not in calls and "star" not in calls
