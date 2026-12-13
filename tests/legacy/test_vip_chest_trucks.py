"""Chu du an 2026-11-28: VIP bi bo qua (cham do ruong VIP do-cam sam khong bat duoc), xe mo chi dua 1/2 xe
(doc so luot ngay sau Xuat phat), cuop xe thua khi ta chi hon ho ve 3 % (power_margin 0)."""
import cv2
import numpy as np
import yaml

from bot.badges import red_dots
from bot.modules import play


def _dot(bgr_hsv):
    img = np.full((960, 540, 3), 60, np.uint8)
    hsv = np.uint8([[bgr_hsv]])
    color = tuple(int(c) for c in cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)[0, 0])
    cv2.circle(img, (498, 170), 8, color, -1)
    return img


def test_vip_chest_dot_needs_looser_threshold():
    img = _dot((8, 255, 181))                 # do do tren anh that: H 8, S 255, V 181
    assert red_dots(img, (0, 60, 540, 900)) == []
    assert red_dots(img, (0, 60, 540, 900), min_v=150, hue=10) == [(498, 170)]
    assert red_dots(_dot((30, 255, 220)), (0, 60, 540, 900), min_v=150, hue=10) == []   # vang/cam khong phai cham do


def test_loot_margin_only_rejects_clearly_stronger_guard():
    m = yaml.safe_load(open("config.yaml", encoding="utf-8"))["loot"]["power_margin"]
    assert m == 0.10                                                     # 11/12: chi bo khi ho ve manh hon tu 10 %
    assert play.power_check(213_291_348, 218_965_035, m)[0]              # 28/11 thua nhung hon ta chi 0 % -> nay van danh (tham khao)
    assert not play.power_check(245_000_000, 218_965_035, m)[0]          # ho ve manh hon > 10 %
    assert play.power_check(38_477_304, 218_965_035, m)[0]


def test_mine_trucks_rereads_after_return_to_tab():
    import inspect

    from bot.modules import mine_trucks
    src = inspect.getsource(mine_trucks.run)
    i_dep, i_after = src.index("normal_depart(ctx)"), src.index("after = parse_left")
    between = src[i_dep:i_after]
    assert "back_to_mine(ctx)" in between and "TAB_MINE" in between
