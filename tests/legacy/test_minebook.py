"""31/12: so toa do mo - nhin moi mo tren ban do, nho theo server, nhay thang toi khi dua thu thap."""
import types
from pathlib import Path

import cv2
import numpy as np
import pytest

from bot import minebook as B
from bot.modules import gather

NOW = 1_800_000_000.0
CAM = (300, 300)


def board(*mines):
    """Khung co gia, dan anh mau mo that vao (loai, cap, x, y)."""
    img = np.full((960, 540, 3), (60, 110, 95), np.uint8)
    for ty, n, x, y in mines:                            # vat o xa nho hon (phoi canh)
        k = B.scale(y)
        p = np.full((90, 72, 3), (60, 110, 95), np.uint8)
        p[25:59, 6:64] = B._tpls()[1][ty]
        d = cv2.imread(str(B.TPL / f"lv{n}.png"))
        yy, xx = np.mgrid[0:31, 0:31]
        inside = abs(xx - 15) + abs(yy - 15) <= 14
        p[55:86, 21:52][inside] = d[inside]
        x0, x1, y0, y1 = round(x - 36 * k), round(x + 36 * k), round(y - 70 * k), round(y + 20 * k)
        img[y0:y1, x0:x1] = cv2.resize(p, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
    return img


def test_every_mine_on_screen_is_read_with_type_and_level():
    want = [("metal", 8, 273, 469), ("alloy", 7, 380, 400), ("food", 6, 250, 620), ("oil", 5, 330, 250)]
    got = sorted((t, n, *at) for t, n, at, busy in B.spots(board(*want)))
    assert [q[:2] for q in got] == [q[:2] for q in sorted(want)]
    assert all(abs(a - b) <= 2 for q, w in zip(got, sorted(want)) for a, b in zip(q[2:], w[2:]))
    assert B.spots(np.full((960, 540, 3), 90, np.uint8)) == []


def test_occupied_mine_is_seen_by_the_blue_pointer():
    img = board(("metal", 8, 273, 469))
    assert not B.spots(img)[0][3]
    cv2.fillPoly(img, [np.array([[255, 400], [285, 400], [269, 415]])], (255, 190, 140))
    assert B.spots(img)[0][3]


def test_tile_and_screen_are_inverse():
    for xy in ((300, 300), (303, 297), (297, 305)):
        assert B.tile(CAM, B.screen(CAM, xy)) == xy
    assert B.tile((344, 401), (226, 229)) == (343, 407)          # hai mo that tren anh 29-31/12
    assert B.tile((337, 382), (153, 572)) == (335, 380)


def test_book_merges_forgets_and_picks_nearest_free():
    def at(x, y):
        return B.screen(CAM, (x, y))

    b = B.merge({}, CAM, [("metal", 8, at(300, 300), False), ("metal", 8, at(302, 303), True), ("alloy", 8, at(301, 298), False)], NOW)
    assert B.pick(b, "metal", 8, NOW) == [(300, 300)] and B.pick(b, "alloy", 8, NOW) == [(301, 298)]
    assert (302, 303) in B.pick(b, "metal", 8, NOW + B.BUSY_S + 1)
    b["mines"]["250,250"] = {"t": "metal", "lv": 8, "seen": NOW, "busy": None, "miss": 0}
    assert B.pick(b, "metal", 8, NOW, base=(245, 245))[0] == (250, 250)
    for _ in range(2):                                   # nhin dung cho do 2 lan khong thay -> xoa; ngoai tam nhin -> giu
        B.merge(b, CAM, [], NOW + 60)
    assert list(b["mines"]) == ["250,250"]
    assert B.merge(b, (100, 100), [], NOW + B.SEEN_S + 1)["mines"] == {}


def test_mine_whose_digger_portrait_is_covered_is_not_recorded():
    assert B.hidden(273, 140) and B.hidden(150, 380) and not B.hidden(273, 469) and not B.hidden(330, 250)
    assert B.spots(board(("metal", 8, 300, 130))) == []


def test_travel_time_follows_the_straight_distance():
    base = (220, 334)
    sent = [{"xy": [220 + d, 334], "travel": 6 * d ** B.TRAVEL_P} for d in (10, 30, 60)]
    assert abs(B.pace(sent, base) - 6) < 0.01 and B.pace([], base) == B.TRAVEL_C
    b = {"mines": {k: {"t": "metal", "lv": 8, "seen": NOW, "busy": None} for k in ("250,364", "220,298")}}
    assert B.pick(b, "metal", 8, NOW, base)[0] == (220, 298)      # 36 o thang gan hon 42 o cheo


def test_scan_stays_in_the_ring_of_that_level():
    name = B.next_cell({}, [8], None, (468, 476), NOW)
    r = B.rebelmap.far(B.rebelmap.cell_mid(name), B.rebelmap.CENTER)
    assert 30 <= r <= 56                                 # mep vanh cap 8 phia can cu
    assert B.next_cell({"scan": {name: NOW}}, [8], None, (468, 476), NOW) != name
    r4 = B.rebelmap.far(B.rebelmap.cell_mid(B.next_cell({}, [4], None, None, NOW)), B.rebelmap.CENTER)
    assert 196 <= r4 <= 230


class Mem:
    def fact(self, i, k, d=None):
        return {"profile": {"server": 32}, "base_xy": [468, 476]}.get(k, d)


def test_book_file_is_shared_by_accounts_of_a_server(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "DIR", tmp_path / "mines")
    monkeypatch.setattr(B.time, "time", lambda: NOW)
    monkeypatch.setattr(gather, "own_tile", lambda *a: False)
    a, b = (types.SimpleNamespace(mem=Mem(), dev=types.SimpleNamespace(idx=i)) for i in (1, 5))
    assert B.see(a, board(("metal", 8, 273, 469)), CAM) == 1
    assert B.options(b, "metal", 8) == [CAM]
    B.mark(a, CAM)
    assert B.options(b, "metal", 8) == []
    B.mark(a, CAM, taken_=False)
    assert B.load(32)["mines"] == {}


def test_from_book_walks_the_saved_mines_before_searching(monkeypatch):
    from bot import gather_race
    c = types.SimpleNamespace(cfg={"gather": {}}, ensure_world=lambda: None)
    marks, spots = [], [(1, 1), (2, 2), (3, 3), (4, 4)]
    monkeypatch.setattr(B, "options", lambda *a: spots)
    monkeypatch.setattr(B, "goto", lambda ctx, xy, *a: None if xy == (1, 1) else "img")
    monkeypatch.setattr(B, "mark", lambda ctx, xy, taken_=True: marks.append((xy, taken_)))
    res = {(2, 2): gather.OCCUPIED, (3, 3): gather.OK}
    monkeypatch.setattr(gather, "try_dispatch", lambda ctx, t, lv, mx, at: res[at[0]])
    monkeypatch.setattr(gather_race, "racing", lambda ctx: False)
    assert gather.from_book(c, "metal", 8, 8) is None and not marks
    monkeypatch.setattr(gather_race, "racing", lambda ctx: True)
    assert gather.from_book(c, "metal", 8, 8) == gather.OK
    assert marks == [((2, 2), True), ((3, 3), True)]


FULL = Path("logs/shots/20261231-164814-i17-no_march_panel_unknown.png")       # kim loai cap 8 day 1.320.000
DUG = Path("logs/shots/20261231-044820-i7-no_gather_btn_food4.png")            # luong thuc cap 4 con 318.934, dang co nguoi


@pytest.mark.skipif(not (FULL.exists() and DUG.exists()), reason="anh that chi co tren may nay")
def test_real_screens():
    img, dug = cv2.imread(str(FULL)), cv2.imread(str(DUG))
    assert ("metal", 8, (273, 469), False) in B.spots(img)
    assert {("food", 4, True), ("metal", 4, True)} <= {(t, n, busy) for t, n, _, busy in B.spots(dug)}
    assert B.full(img, 1_320_000) and not B.full(dug, 320_000)
