"""Loi 27/11 may #2: "Nhay" cua nha chinh toi phien quan tren o do nhung bot khong danh - nguong luc chien doc sai
(icon toa nha doc thanh chu so) chan tran, va upgrade_here khong biet lam nhiem vu mo rong."""
import time
import types

import cv2
import numpy as np
import pytest

from aowbot.domain import hqplan as dom
from bot import build, guide_tile, ocr
from bot.modules import expand, quests, tutorial

TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


@pytest.fixture(autouse=True)
def _quiet(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda s: None)
    monkeypatch.setattr(build, "inv_capture", lambda *a: None)


def _topbar(digits):
    """Thanh tren gia lap: icon toa nha rong 19 px, khe 10 px, roi `digits` khoi chu so."""
    img = np.full((960, 540, 3), 35, np.uint8)
    img[32:50, 214:233] = (170, 235, 250)
    for k in range(digits):
        img[32:50, 243 + 12 * k:243 + 12 * k + 9] = (170, 235, 250)
    return img


def test_power_roi_skips_building_icon():
    x, _, w, _ = ocr.power_digits_roi(_topbar(6))
    assert 233 < x <= 243 and x + w >= 243 + 12 * 5 + 9


def test_power_roi_none_without_icon():
    assert ocr.power_digits_roi(np.full((960, 540, 3), 35, np.uint8)) is None


class Ctx:
    def __init__(self, need=None):
        self.cfg, self.dev = {}, types.SimpleNamespace(idx=2)
        self.data = {"quests_need_power": need}
        self.store = types.SimpleNamespace(inst=lambda i: self.data, update=lambda i, **k: self.data.update(k))


def test_bogus_power_threshold_is_dropped(monkeypatch):
    monkeypatch.setattr(quests, "_power", lambda ctx: 979479)
    ctx = Ctx(8304643)
    assert quests._battle_blocked(ctx) is False and ctx.data["quests_need_power"] is None


def test_real_power_threshold_still_blocks(monkeypatch):
    monkeypatch.setattr(quests, "_power", lambda ctx: 979479)
    ctx = Ctx(1028452)
    assert quests._battle_blocked(ctx) is True and ctx.data["quests_need_power"] == 1028452


@pytest.mark.parametrize("fought, after, want", [
    (None, None, None), ("skip", None, False), ("lose", None, False), ("win", "idle", True),
    ("sent", "idle", True), ("opened", "idle", True), ("opened", "weak", False)])
def test_clear_after_jump(monkeypatch, fought, after, want):
    followed = []
    monkeypatch.setattr(expand, "try_city_rebel", lambda ctx: fought)
    monkeypatch.setattr(tutorial, "follow", lambda ctx, n: followed.append(n) or after)
    assert expand.clear_after_jump(Ctx()) is want
    assert bool(followed) == (fought in ("win", "sent", "opened"))


def test_expanded_plan_retries_now():
    prev = dom.record(None, "none", 100.0)
    plan = dom.record(prev, "expanded", 200.0)
    assert plan.status is dom.Status.CHAIN and plan.wake_at == 200.0 and plan.none_streak == 0
    assert dom.should_attempt(plan, 200.0)[0]


def test_rebel_tap_lands_on_monster_column():
    """Khung that #2 (logs/inv, khong co trong git): tam o lech 30 px, phai bam theo cot sang."""
    img = cv2.imread("tests/fixtures/expand/rebel_i2_20261127.png")
    if img is None:
        pytest.skip("khong co anh fixture")
    g = guide_tile.find_rebel(img)
    assert g and 280 <= g.x <= 330 and 560 <= g.y <= 655, g
