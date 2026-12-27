"""26/12 (chu du an): tu tim Co giap tren ban do tu trung tam (280,280), chia o vuong, nho toa do."""
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from bot import rebelmap as R
from bot.modules import rebels
from bot.vision import Vision

FX = Path("tests/fixtures/rebelmap")
real = pytest.mark.skipif(not FX.is_dir(), reason="anh that chi co tren may chay bot")
NOW = 1_800_000_000.0


def test_parse_bar():
    assert R.parse_bar("#32X:220Y:324") == (220, 324)
    assert R.parse_bar("X:227Y2355") == (227, 355)            # OCR doc ':' thanh 2 (that 26/12)
    assert R.parse_bar("") is None and R.parse_bar("X:227") is None


def test_dropped_digit_is_not_a_place(monkeypatch):
    assert R.misread((236, 32), (236, 372))                   # that 26/12: "372" doc ra "32"
    assert not R.misread((236, 366), (236, 372)) and not R.misread((198, 314), (236, 372))
    reads = iter(["X:236Y:32", "X:236Y:372"])
    monkeypatch.setattr(R.ocr, "text", lambda *a, **k: next(reads, ""))
    assert R.camera(np.zeros((960, 540, 3), np.uint8), near=(236, 372)) == (236, 372)


def test_tile_of_label():
    assert R.tile_of((220, 324), (245, 496)) == (220, 324)
    assert R.tile_of((238, 361), (442, 282)) == (242, 365)    # ben phai = X tang, phia tren = Y tang


def test_note_busy_and_candidates():
    d = {}
    R.note(d, (304, 321), 30, NOW)
    R.note(d, (305, 322), 30, NOW + 5)                        # lech 1 o = van con do
    assert len(d["spots"]) == 1 and R.candidates(d, 30, NOW + 10) == [(305, 322)]
    assert R.candidates(d, 25, NOW + 10) == []
    R.note(d, (304, 321), 30, NOW + 20, hit=True)
    assert R.busy(d, (304, 321), NOW + 60) and R.candidates(d, 30, NOW + 60) == []
    assert R.candidates(d, 30, NOW + 20 + R.HIT_S) == [(304, 321)]      # lan sau nhay lai cho da tung danh
    d["spots"][0]["miss"] = NOW + 2000
    assert R.candidates(d, 30, NOW + 2100) == []


def test_scan_starts_at_center_then_guesses_ring():
    assert R.next_cell({}, {30}, None, NOW) == R.cell_of(R.CENTER) == "35-35"
    d = {}
    R.note(d, (287, 298), 35, NOW)
    R.note(d, (220, 324), 25, NOW)
    r = R.start_ring(d, {30})
    assert R.ring((287, 298)) < r < R.ring((220, 324))        # cap cang cao cang gan trung tam
    first = R.next_cell(d, {30}, (304, 321), NOW)
    assert R.ring(R.cell_mid(first)) == r
    d["scan"] = {first: NOW}
    assert R.next_cell(d, {30}, (304, 321), NOW + 60) != first
    assert R.next_cell(d, {30}, (304, 321), NOW + R.RESCAN_S + 1) == first
    assert R.cell_of((284, 284)) in R.in_view((284, 284))


def test_same_enemy_message():
    assert rebels.same_enemy_text("Cùng một kẻ địch, chỉ có thể tạo một đơn vị quân đội")
    assert not rebels.same_enemy_text("Quân đội của bạn xuất phát từ Maxxx đã trở về")
    assert rebels.use_map({"legion_levels": {"1": 30}}) and not rebels.use_map({})


@real
def test_real_screens():
    v, img = Vision("templates", 0.82), cv2.imread(str(FX / "lv25_220_324.png"))
    # man nay co ca "26 Phien quan" lan "25 Phan quan Co giap" -> chi nhan Co giap (chu du an 26/12)
    labels = v.find_all(img, "rebels/label_mech", th=0.75, roi=R.VIEW)
    assert len(labels) == 1 and R.label_level(img, *labels[0][:2]) == 25
    center = cv2.imread(str(FX / "center.png"))               # chi co "30 Phien quan"
    assert v.find_all(center, "rebels/label_mech", th=0.75, roi=R.VIEW) == []
    assert R.coord_box(cv2.imread(str(FX / "coord_box.png"))) and not R.coord_box(center) and not R.coord_box(img)


def test_look_remembers_every_mech(monkeypatch):
    monkeypatch.setattr(R, "camera", lambda img, near=None: (220, 324))
    monkeypatch.setattr(R, "label_level", lambda img, x, y: 25)
    ctx = SimpleNamespace(v=SimpleNamespace(find_all=lambda *a, **k: [(245, 496, 0.9), (400, 230, 0.9)]))
    d = {}
    got = R.look(ctx, None, d, NOW)
    assert [h[1] for h in got] == [(220, 324), (223, 329)] and len(d["spots"]) == 2 and d["scan"]


def test_legion_still_rallying_stays_busy():
    rec = {"busy": {"1": NOW - 15, "2": NOW - 700, "3": NOW - 500}}
    assert rebels.drop_stale_busy(rec, (1, 5), 30, NOW) and rec["busy"] == {"1": NOW - 15}
    assert not rebels.drop_stale_busy(rec, (0, 5), 30, NOW)
