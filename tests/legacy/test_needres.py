"""Chu du an 16/12: nho tai nguyen can khi nang cap thieu, chi mo lai khi du; cac duong khac giu tai nguyen."""
import glob
import os

import pytest

from aowbot.domain import hqplan as dom
from bot import needres


def test_classify_three_clusters():
    assert needres.classify(108, 20) == "metal"
    assert needres.classify(4, 140) == "oil"
    assert needres.classify(16, 120) == "food"
    assert needres.classify(60, 200) is None


def test_parse_need():
    assert needres.parse_need("1,400,000") == 1400000
    assert needres.parse_need("") is None and needres.parse_need("7") is None


def test_need_met():
    need = {"metal": 1400000, "oil": 250000}
    assert dom.need_met(need, {"metal": 1500000, "oil": 300000}) is True
    assert dom.need_met(need, {"metal": 1500000, "oil": 180900}) is False
    assert dom.need_met(need, {"metal": 1500000}) is None
    assert dom.need_met(None, {"metal": 1}) is None


def test_wait_until_enough_not_hourly():
    p = dom.record(None, "blocked", 1000.0, need={"oil": 250000})
    assert p.status is dom.Status.WAIT_RESOURCES and p.need == {"oil": 250000}
    # sau 1 gio (wake_at cu) van cho neu chua du
    go, why = dom.should_attempt(p, 1000.0 + 2 * 3600, 1e6, 20, {"oil": 180900})
    assert not go and "thieu" in why
    # du -> mo lai ngay ca truoc wake_at
    go, _ = dom.should_attempt(p, 1001.0, 1e6, 20, {"oil": 260000})
    assert go
    # qua NEED_MAX_S -> thu lai (so quan sat co the sai)
    go, _ = dom.should_attempt(p, 1000.0 + dom.NEED_MAX_S + 1, 1e6, 20, {"oil": 1})
    assert go


def test_need_survives_json():
    p = dom.record(None, "blocked", 5.0, need={"food": 390000})
    assert dom.HqPlan.from_json(p.to_json()).need == {"food": 390000}


SHOT = sorted(glob.glob(os.path.join("logs", "shots", "*-i4-build_blocked.png")))


@pytest.mark.skipif(not SHOT, reason="anh that chi co local")
def test_need_rows_on_real_shot():
    import cv2

    from bot import ocr
    ocr.init(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    got = needres.need_rows(cv2.imread(SHOT[-1]))
    assert got and all(k in ("metal", "food", "oil", "gold") for k in got)
