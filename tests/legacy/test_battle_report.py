"""29/12: doc bao cao tran (bot/battle_report.py) tren anh that #6 26/12 (nha bi danh, giu duoc)."""
from pathlib import Path

import cv2
import numpy as np
import pytest

from bot import battle_report as B
from bot import ocr

FX = Path("tests/fixtures/battle_report")
real = pytest.mark.skipif(not (FX / "base_def.png").exists(), reason="anh that chi co o may local")


@pytest.fixture(autouse=True, scope="module")
def _ocr():
    old = ocr._ok     # tra lai sau module: de bat thi test sau dung anh gia goi Tesseract that va vo
    ocr.init(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    yield
    ocr._ok = old


def test_row_key_reads_label_not_order():
    assert B.row_key("tank tan cong") == "tank_atk" and B.row_key("xe tang phong thu") == "car_def"
    assert B.row_key("chiu sat thuong cua linh giam") == "inf_red" and B.row_key("quan linh gay sat thuong") == "inf_dmg"
    assert B.row_key("hp toan dien") == "all_hp" and B.row_key("xyz") is None
    assert B.row_key("giam xac suat bi chi mang cua tat ca binh chung") == "crit_res"
    assert B.row_key("sat thuong chi mang cua tat ca binh chung") == "crit_dmg"


def test_pct_needs_percent_sign():
    assert B.pct("+532.9%") == 532.9 and B.pct("-0%") == 0 and B.pct("5329") is None


def test_stitch_rebuilds_long_page():
    page = np.random.default_rng(1).integers(0, 255, (900, 80, 3), np.uint8)
    out, ok = B.stitch([page[0:400], page[250:650], page[500:900], page[500:900]])
    assert ok and (out == page).all()


@real
def test_reads_real_report():
    r = B.parse(cv2.imread(str(FX / "base_def.png")))
    assert r["ok"] and r["win"] is True and r["attacker"] is False
    assert (r["me"]["total"], r["me"]["wounded"], r["foe"]["dead"]) == (26976, 5191, 18175)     # danh nha: linh nga = chet
    assert r["bonus"]["me"]["car_atk"] == 75.8 and r["bonus"]["foe"]["all_hp"] == 0 and "tank_dmg" not in r["bonus"]["me"]


@real
def test_reads_real_unit_and_skill_kills():
    s = B.parse_stats(cv2.imread(str(FX / "base_def_stats.png")))
    assert [u[:5] for u in s["def"]["units"]] == [[2997, 0, 5191, 0, 4059], [6818, 0, 0, 0, 6900], [7793, 0, 0, 0, 10176],
                                                  [378, 0, 0, 0, 650]]
    assert len(s["atk"]["units"]) == 5 and ["Đánh thường", False, 4130, 0, 18, 0] in s["atk"]["skills"]


def test_doc_mot_lan_moi_ngay_ke_ca_khi_chua_het(monkeypatch):
    """29/12: het gio ma con bao cao chua doc -> van cho du every_h, khong doc lai sau 30 phut."""
    import time
    from types import SimpleNamespace as NS

    from bot import battle_report as br
    facts, calls = {}, []
    mem = NS(fact=lambda i, k: facts.get(k), set_fact=lambda i, k, v: facts.__setitem__(k, v))
    ctx = NS(cfg={}, dev=NS(idx=3), mem=mem)

    def collect(c, max_s, limit, pages):
        calls.append(max_s)
        c.reports_more = True
        return 2
    monkeypatch.setattr(br, "collect", collect)
    assert br.maybe_run(ctx) == 2
    assert br.maybe_run(ctx) == 0
    assert calls == [120]
    assert facts[br.FACT_NEXT] > time.time() + 23 * 3600
