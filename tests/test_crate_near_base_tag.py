"""#1 30/11: thung tiep te @270,440 sat co nhan "(LSS)MF004" @245,408 -> bot bo moi diem cham, ghim tiep te khong lam."""
import os

import cv2
import numpy as np
import pytest

from bot import world_target as wt

FLAG = (245, 408)
BLANK = np.zeros((960, 540, 3), np.uint8)


def test_below_right_of_flag_is_not_base():
    assert not wt.city_near(BLANK, 267, 438, seen=[FLAG])
    assert wt.after_tag(*FLAG, 267, 438)


def test_base_body_and_tag_still_blocked():
    for p in [(200, 380), (245, 410), (268, 405), (230, 425)]:
        assert wt.city_near(BLANK, *p, seen=[FLAG]), p


def test_owner_screenshot():
    p = "tests/fixtures/intel/crate_near_base_tag.png"
    if not os.path.exists(p):
        pytest.skip("thieu anh fixture")
    img = cv2.imread(p)
    assert not wt.city_near(img, 267, 438)          # than thung tiep te duoi ghim
    assert wt.city_near(img, 200, 380)              # than can cu MF004
