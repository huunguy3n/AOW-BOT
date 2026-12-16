"""14/12: trong bang (Le hoi Giang sinh) nap thung dau do 8-9 px bi nhan nham cham do -> chi nhan khoi >= 12 px."""
import cv2
import numpy as np

from bot.badges import red_dots
from bot.modules import notify


def _img():
    img = np.full((960, 540, 3), 60, np.uint8)
    cv2.circle(img, (120, 400), 8, (0, 0, 255), -1)          # cham do that ~16 px
    cv2.circle(img, (300, 550), 4, (20, 20, 195), -1)        # nap thung dau ~9 px, V ~195
    return img


def test_small_red_blob_not_a_dot_in_panel():
    img = _img()
    assert len(red_dots(img, notify.CONTENT)) == 2           # truoc: ca 2 la "cham do"
    got = red_dots(img, notify.CONTENT, **notify.BODY_DOT)
    assert len(got) == 1 and abs(got[0][0] - 120) <= 1 and abs(got[0][1] - 400) <= 1


def test_dot_gone_label():
    # nhan "cham co ich": cham do bien mat o cho cu (tooltip lam man doi nhung cham do van con -> vo ich)
    assert notify.dot_gone([], (200, 500))
    assert notify.dot_gone([(400, 500)], (200, 500))
    assert not notify.dot_gone([(205, 495)], (200, 500))
