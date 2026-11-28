"""Chu du an 2026-11-29: tan thu "cu thay mui ten vang thi lam theo, dung quan tam man gi".
decide() cham vat mui ten V chi TRUOC moi luat nhan dien man; luat an toan (nut kim cuong / "... ngay" / mua / nap)
van thang mui ten. Vision gia: chi tra marker_v, man trang (khong man nao duoc nhan ra)."""
import numpy as np

from bot import imitate
from bot.modules import tutorial


class FakeV:
    """Chi tim thay cac mau trong `hits` (ten -> (x, y) tren anh DA dem vien PAD neu la marker_v*)."""
    def __init__(self, hits):
        self.hits = hits

    def find(self, img, name, th=None, roi=None, **kw):
        return self.hits.get(name)

    def find_all(self, *a, **kw):
        return []

    def load(self, name):
        return None


IMG = np.full((960, 540, 3), 40, np.uint8)


def _v_at(x, y):
    """marker_v khop tai (x, y) tren anh goc -> toa do tren anh dem vien."""
    return FakeV({"tutorial/marker_v": (x + tutorial.PAD, y)})


def test_mui_ten_o_man_la_thi_cham_vat_duoc_chi(monkeypatch):
    monkeypatch.setattr(imitate, "text_near", lambda img, x, y: "xay dung")
    act, x, y, why = tutorial.decide(_v_at(270, 500), IMG, state={})
    assert act == "tap" and why == "mui ten V"
    assert (x, y) == (270, min(950, 500 + tutorial.V_DY))


def test_mui_ten_chi_nut_ngay_tra_phi_thi_khong_bam(monkeypatch):
    monkeypatch.setattr(imitate, "text_near", lambda img, x, y: "Nap ngay 100000 VND")
    st = {}
    out = tutorial.decide(_v_at(270, 500), IMG, state=st)
    assert not (out[0] == "tap" and out[3].startswith("mui ten V"))
    assert st.get("arrow_forbidden")


def test_mui_ten_chi_nut_mua_bi_chan(monkeypatch):
    assert tutorial.arrow_forbidden(FakeV({}), IMG, 270, 500, text="Mua") is not None


def test_mien_phi_duoc_bam(monkeypatch):
    assert tutorial.arrow_forbidden(FakeV({}), IMG, 270, 500, text="Xay dung ngay Mien phi") is None


def test_icon_kim_cuong_khong_mien_phi_bi_chan():
    v = FakeV({"common/res_gem": (260, 500)})
    assert tutorial.arrow_forbidden(v, IMG, 270, 500, text="Tang cap") == "icon kim cuong tren nut"
    assert tutorial.arrow_forbidden(v, IMG, 270, 500, text="Mien phi") is None
