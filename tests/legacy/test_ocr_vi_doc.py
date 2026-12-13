import numpy as np

from bot import game_msg, ocr
from bot.modules import research


def _frame(bg, x0, x1, y=300):
    img = np.full((960, 540, 3), bg, np.uint8)
    for x in range(x0, x1, 12):               # "chu" trang
        img[y:y + 18, x:x + 7] = 240
    return img


def test_chi_lay_dong_chu_trang_tren_nen_toi_can_giua():
    assert len(game_msg.white_lines(_frame(30, 60, 480))) == 1
    assert game_msg.white_lines(_frame(100, 60, 480)) == []       # nen sang (co, nha)
    assert game_msg.white_lines(_frame(30, 40, 180)) == []        # lech trai (so luc chien...)
    assert game_msg.white_lines(np.full((960, 540, 3), 30, np.uint8)) == []


def test_ten_nghien_cuu_giu_nguyen_khi_co_goi_viet(monkeypatch):
    saved = {}

    class Store:
        def update(self, idx, **kw):
            saved.update(kw)

    class Ctx:
        mem, store = None, Store()
        dev = type("D", (), {"idx": 0})()

    monkeypatch.setattr(ocr, "_vi", "E:/x")
    research.record(Ctx(), "Bậc thầy kiến trúc", 60)
    assert saved["research"]["name"] == "Bậc thầy kiến trúc" and saved["research"]["vi"]
