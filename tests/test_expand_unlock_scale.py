"""03/12 (chu du an: "chua biet bam mo khoa, mo rong ban do"): icon o khoa mo nho hon ~10 % ti le anh mau -> khong
khop 0,8. Khop nhieu ti le + luu anh quet hut."""
import os

import cv2
import numpy as np
import pytest

from bot.modules import expand
from bot.vision import Vision

FIX = "tests/fixtures/expand/unlock_scaled09.png"


@pytest.fixture
def v():
    return Vision("templates")


def test_unlock_found_at_smaller_scale(v):
    if not os.path.exists(FIX):
        pytest.skip("thieu anh fixture")
    p = expand.find_unlock(v, cv2.imread(FIX))
    assert p and abs(p[0] - 343) < 15 and abs(p[1] - 584) < 15


def test_unlock_icon_resized_09_synthetic(v):
    t = cv2.imread("templates/build/plot_unlock.png")
    img = np.full((960, 540, 3), 90, np.uint8)
    small = cv2.resize(t, None, fx=0.9, fy=0.9)
    img[400:400 + small.shape[0], 250:250 + small.shape[1]] = small
    p = expand.find_unlock(v, img)
    assert p and abs(p[0] - (250 + small.shape[1] // 2)) < 6


def test_blank_city_no_unlock(v):
    assert expand.find_unlock(v, np.full((960, 540, 3), 90, np.uint8)) is None


def test_save_sweep_writes_montage(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    img = np.zeros((960, 540, 3), np.uint8)
    f = expand.save_sweep(2, [(img, (0, 0), (10, 10, 0.42)), (img, (1, 0), None)])
    assert f and os.path.exists(f)
