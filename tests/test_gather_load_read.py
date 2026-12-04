"""#1 29/11: tai trong quan doan 7 chu so bi vung OCR 50 px cat con 5 chu so giua (3087951 -> 8795)
-> bot tuong doi yeu, gui mo metal cap 2. Nay doc ca dong, lay so sau dau ':'."""
from bot.modules import gather


def test_parse_full_line():
    assert gather.parse_load("Tai trong quan d6i:3087951 Qap") == 3087951
    assert gather.parse_load("Tai trong quan 46i:617590 GiB") == 617590
    assert gather.parse_load("Tai trong quan d6i:89895 Gp") == 89895


def test_parse_separators_and_fallback():
    assert gather.parse_load("Tai trong: 1,082,771") == 1082771
    assert gather.parse_load("1447674 Gp") == 1447674
    assert gather.parse_load("") is None
    assert gather.parse_load("Tai trong quan doi") is None


def test_default_roi_covers_line():
    x, y, w, h = gather.LOAD_ROI
    assert x <= 130 and x + w >= 380 and y <= 843 and y + h >= 858
