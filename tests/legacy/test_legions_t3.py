"""27/12 (chu du an): suc chua quan doan tang -> them linh T3 moi loai toi 20.000 roi Luu."""
import types
from pathlib import Path

import cv2
import pytest

from bot import build, ocr, squad
from bot.modules import legions

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "legions"
TESS = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
real = pytest.mark.skipif(not FIX.exists() or not TESS.exists(), reason="anh / Tesseract chi co tren may chu du an")


def _img(name):
    ocr.init(str(TESS))
    return cv2.imread(str(FIX / name))


def test_short_kinds():
    assert legions.short_kinds([(20000, 27025), (20190, 27025), (19000, 27025)]) == {2: 1000}
    assert legions.short_kinds([(4625, 5650), (5650, 5650), (0, 0)]) == {0: 1025}
    assert legions.short_kinds([None, (23000, 111398), (0, 27025)]) == {2: 20000}


def test_presses_step_follows_stock():
    assert legions.presses(20000, 66240) == (20, 1000)
    assert legions.presses(20000, 271805) == (2, 10000)
    assert legions.presses(19810, 66240) == (20, 1000)                 # con 190 linh bac khac -> 20.190
    assert legions.presses(20000, 354) is None and legions.presses(20000, 20000) is None


class Mem(dict):
    def fact(self, idx, k, d=None):
        return self.get(k, d)


def test_due_reasons():
    cfg, now = {"teams": {}}, 1e9
    m = Mem(t3_fill={"at": now - 60, "ups": 5, "short": True, "lack": {"0": 5}}, hero_ups=5)
    assert legions.due(m, 0, cfg, now) is None
    assert "len cap" in legions.due(Mem(m, hero_ups=6), 0, cfg, now)
    assert "Sanh" in legions.due(Mem(m, war_hall_done=now - 5), 0, cfg, now)
    assert legions.due(Mem(m, war_hall_done=now + 500), 0, cfg, now) is None        # dang xay
    assert "thieu" in legions.due(m, 0, cfg, now + 4 * 3600)
    assert legions.due(m, 0, {"teams": {"t3_per_slot": 0}}, now + 9e6) is None


def test_war_hall_title():
    assert build.is_war_hall("sanh chien tranh") and not build.is_war_hall("tt thu thanh")
    assert not build.is_war_hall("xuong kien truc")


@real
def test_tier_three_rows():
    img = _img("setup_t3.png")
    assert [legions.is_t3(img, y) for y, _ in squad.rows(img)] == [True] * 3
    img = _img("setup_iv_iii_ii.png")
    assert [legions.is_t3(img, y) for y, _ in squad.rows(img)] == [False, True, False]


@real
def test_counts_on_both_screens():
    assert legions.setup_counts(_img("setup_t3.png")) == [(20000, 56375), (20190, 27025), (20000, 27025)]
    img = _img("list.png")
    assert legions.card_counts(img, legions.card_top(1)) == [(0, 27025), (20000, 27025), (19000, 27025)]
    assert legions.card_counts(img, legions.card_top(2)) == [(0, 27025), (20000, 27025), (12000, 27125)]


class Game:
    """Man quan doan gia: 3 hang T3, keo / bam "+" doi so linh."""
    def __init__(self, monkeypatch, have, cap, stock, msg="luu thanh cong"):
        self.have, self.cap, self.stock, self.saved = list(have), cap, stock, False
        self.t3 = [0, 0, 0]
        self.dev = types.SimpleNamespace(idx=0, tap=self.press, act_seq=0)
        ys = [563, 668, 773]
        monkeypatch.setattr(legions.time, "sleep", lambda s: None)
        monkeypatch.setattr(legions, "setup_counts",
                            lambda img: [(h + t, c) for h, t, c in zip(self.have, self.t3, cap)])
        monkeypatch.setattr(legions, "is_t3", lambda img, y: True)
        monkeypatch.setattr(squad, "settled_rows", lambda ctx: [(y, 212) for y in ys])
        monkeypatch.setattr(squad, "row_kind", lambda img, y: ys.index(y))
        monkeypatch.setattr(squad, "row_count", lambda img, y: (self.t3[ys.index(y)], stock[ys.index(y)]))
        monkeypatch.setattr(squad, "handle_x", lambda img, y: 212 if not self.t3[ys.index(y)] else 436)
        monkeypatch.setattr(squad, "drag_row", lambda ctx, y, full: self.set(ys.index(y), 10 ** 9 if full else 0))
        monkeypatch.setattr(legions.ocr, "text", lambda *a, **k: msg)
        monkeypatch.setattr(legions, "card_counts", lambda img, top: legions.setup_counts(img) if msg else None)
        monkeypatch.setattr(legions.teams, "is_list", lambda t: True)
        self.ys = ys

    def set(self, k, v):
        self.t3[k] = max(0, min(v, self.stock[k], self.cap[k] - self.have[k]))

    def press(self, x, y):
        k = self.ys.index(y)
        self.set(k, self.t3[k] + (1 if x > 300 else -1) * (10000 if self.stock[k] > 100000 else 1000))

    def shot(self):
        return None

    def tap(self, x, y, wait=1.0):
        assert (x, y) == legions.SAVE
        self.saved = True

    def save_debug(self, *a):
        pass


def test_fill_to_limit_and_save(monkeypatch):
    g = Game(monkeypatch, (0, 190, 0), (56375, 27025, 5650), (300000, 66240, 51000))
    assert legions.fill_card(g) == (True, {})
    assert g.t3 == [20000, 20000, 5650] and g.saved


def test_short_of_soldiers_saves_what_exists(monkeypatch):
    g = Game(monkeypatch, (0, 0, 0), (27025,) * 3, (354, 43239, 12000))
    assert legions.fill_card(g) == (True, {0: 19646, 2: 8000}) and g.t3 == [354, 20000, 12000]


def test_nothing_added_is_not_saved(monkeypatch):
    g = Game(monkeypatch, (0, 20000, 20000), (27025,) * 3, (0, 0, 0))
    assert legions.fill_card(g) == (False, {0: 20000}) and not g.saved


@real
def test_saved_seen_on_the_card():
    ctx = types.SimpleNamespace(shot=lambda: _img("saved_i3.png"))
    assert legions.saved_ok(ctx, 0, [(6775, 6775)] * 3)
    assert not legions.saved_ok(ctx, 0, [(6775, 6775), (6775, 6775), (0, 6775)])


@real
def test_only_allowed_legions_are_filled():
    from bot.modules import teams
    img = _img("saved_i3.png")                                  # doi 1, 2 du tuong; doi 3, 4 trong
    assert teams.empty_slots(img, 2) == [] and len(teams.empty_slots(img, 3)) == 3


@real
def test_hero_detail_reading():
    from bot.modules import teams
    from bot.vision import Vision
    ctx = types.SimpleNamespace(v=Vision("templates", 0.82))
    for f, name, lv, y in (("hero_a.png", "phao dai chien dau", 2, 85), ("hero_s.png", "sat thu tank", 20, 142)):
        img = _img(f)
        assert (teams._title(img), legions.hero_level(img)) == (name, lv)
        assert abs(legions.reset_button(ctx, img)[1] - y) <= 2


def test_in_team_is_fuzzy():
    names = {"tank ao anh", "gatling gun", "he thong phong khong"}
    assert legions.in_team("tank a0 anh", names) and legions.in_team("he thong phong khon", names)
    assert not legions.in_team("tank te giac", names) and not legions.in_team("tesla tank", names)


def test_save_when_the_total_grows():
    cap = 6775
    p = lambda *v: [(x, cap) for x in v]                                              # noqa: E731
    assert legions.better(p(800, 150, 6775), p(280, 6775, 6775))                      # #2 28/12
    assert not legions.better(p(4198, 5450, 5450), p(240, 5450, 5450))                # #7: linh dang di ngoai
    assert not legions.better(p(4000, 4000, 4000), p(5450, 5450, 1000), sure=False)   # #10: hang doc hong
    assert not legions.better(p(1, 1, 1), p(1, 1, 1)) and not legions.better(p(1, 1, 1), [None, (9, cap), (9, cap)])


@real
def test_card_must_be_in_place():
    img = _img("list.png")
    assert all(legions.card_at(img, legions.card_top(k)) for k in range(3))
    assert not any(legions.card_at(img, legions.card_top(k) + d) for k in range(3) for d in (20, 40, 100))


def _mem(now, until=-60, tier=3, kind="0"):
    return Mem({"t3_fill": {"at": now - 7200, "ups": 0, "short": True, "lack": {"0": 900}, "need": {"0": 13550}},
                "train_busy": {kind: {"tier": tier, "until": now + until}}})


def test_finished_t3_batch_refills_the_teams():
    """28/12/2026 (chu du an): luyen xong T3 loai dang thieu -> chinh lai doi ngay."""
    now = 1_000_000.0
    assert legions.troops_grew(_mem(now), 1, now) == "luyen xong linh T3"
    assert legions.troops_grew(_mem(now, until=600), 1, now) is None           # chua xong
    assert legions.troops_grew(_mem(now, tier=4), 1, now) is None              # khong phai T3
    assert legions.troops_grew(_mem(now, kind="1"), 1, now) is None            # loai nay khong thieu
    assert legions.troops_grew(_mem(now, until=-9000), 1, now) is None         # xong truoc lan them linh gan nhat


def test_schedule_wakes_when_the_batch_is_done(monkeypatch):
    from bot import scheduler
    now, ran = 1_000_000.0, [None]
    monkeypatch.setattr(scheduler, "_last", lambda m, i, s: (ran[0], None, None))
    p = scheduler.plan_teams(_mem(now, until=600), 1, {}, now)
    assert not p.ready and p.at == now + 600
    assert scheduler.plan_teams(_mem(now), 1, {}, now).ready
    ran[0] = now - 30                                                          # vua chay ma khong them duoc -> cach ra
    assert scheduler.plan_teams(_mem(now), 1, {}, now).at == now - 30 + 3600
    assert scheduler.plan_teams(_mem(now, tier=4), 1, {}, now) is None
