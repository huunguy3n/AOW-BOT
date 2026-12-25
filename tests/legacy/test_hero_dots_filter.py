import numpy as np

from bot import badges


def disc(img, x, y, r):
    import cv2
    cv2.circle(img, (x, y), r, (0, 0, 255), -1)


def test_disc_kept_patch_dropped():
    img = np.full((300, 300, 3), 40, np.uint8)
    disc(img, 100, 100, 8)
    img[200:213, 100:111] = (0, 0, 255)      # mang chu nhat 11x13
    img[205:208, 103:106] = (40, 40, 40)     # thung -> day thap
    d = badges.red_dots(img, min_fill=0.65, min_side=13)
    assert any(abs(x - 100) < 3 and abs(y - 100) < 3 for x, y in d)
    assert not any(y > 150 for x, y in d)
