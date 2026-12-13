"""09/12: cham do dinh vao vat do phia sau van phai thay; het gio van toi duoc cham do nhan qua."""
import cv2
import numpy as np

from bot.badges import red_dots

RED = (25, 25, 250)       # do tuoi cua cham HUD (BGR)


def _img():
    return np.full((200, 200, 3), 60, np.uint8)


def test_dot_glued_to_red_roof_is_found():
    img = _img()
    cv2.circle(img, (100, 100), 8, RED, -1)
    cv2.rectangle(img, (72, 91), (94, 95), RED, -1)     # soc mai nha do dinh vao ben trai
    assert any(abs(x - 100) <= 3 and abs(y - 100) <= 3 for x, y in red_dots(img))


def test_big_red_area_and_stripes_are_not_dots():
    img = _img()
    cv2.rectangle(img, (20, 20), (90, 60), RED, -1)     # nut / mai do lon
    for k in range(4):
        cv2.line(img, (110, 110 + 12 * k), (180, 130 + 12 * k), RED, 5)
    assert red_dots(img) == []
