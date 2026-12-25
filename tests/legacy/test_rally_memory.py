"""25/12 (chu du an): nho to hop 3 tuong da thua Phan quan Co giap."""
import datetime as dt
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from bot import heroes, ocr
from bot import rally_memory as rm
from bot.modules import rebels

FX = Path("tests/fixtures/rebels_combo")
TESS = Path("C:/Program Files/Tesseract-OCR/tesseract.exe")
real = pytest.mark.skipif(not FX.is_dir(), reason="anh that chi co tren may chay bot")
T0 = dt.datetime(2026, 12, 24, 12, 29, 43, tzinfo=dt.UTC).timestamp()     # #5 Xuat chinh 19:29:43 gio VN


def _p(lv=30, at=T0, combo="a+b+c", power=100):
    return {"at": at, "lv": lv, "combo": combo, "power": power, "n": 0}


def _r(dt_s, res, lv=30):
    return {"t": T0 + dt_s, "lv": lv, "res": res}


def test_verdict_and_level():
    assert rm.verdict("Chiến thắng quái") == rm.verdict("Chien thang quai") == "win"
    assert rm.verdict("Tấn công quái thất bại") == rm.verdict("Chiến bại") == "lose"
    assert rm.verdict("Tang cap thanh cong") is None and rm.verdict("") is None
    assert rm.report_level("Quan doi ta tan cong Phan quan Co giap Cap do30") == 30
    assert rm.report_level("Phan quan Co giap Cap dol") == 1 and rm.report_level("Phan quan Co giap") is None


def test_settle_matches_time_and_level():
    assert rm.settle_one(_p(), [_r(190, "lose")]) == "lose"
    assert rm.settle_one(_p(), [_r(190, "lose", lv=25), _r(5000, "win"), _r(-60, "win")]) is None
    assert rm.settle_one(_p(), [_r(190, "lose"), _r(600, "win")]) == "lose"        # 600 s: tap ket nguoi khac
    assert rm.settle_one(_p(), [_r(190, "lose"), _r(200, "win")]) is None          # khong tach duoc -> khong doan


def test_lost_combo_is_blocked_until_stronger_or_won():
    d = rm.learn({}, _p(), "lose", T0)
    assert rm.blocked(d, "a+b+c", 30, 100) == 30 and rm.blocked(d, "a+b+c", 35) == 30
    assert rm.blocked(d, "a+b+c", 25, 100) is None                 # cap thap hon van danh
    assert rm.blocked(d, "a+b+d", 30, 100) is None                 # doi 1 tuong = to hop khac
    assert rm.blocked(d, "a+b+c", 30, 119) == 30 and rm.blocked(d, "a+b+c", 30, 120) is None
    assert rm.blocked(d, "a+b+c", 30, 999, gain_pct=None) == 30
    assert rm.learn(d, _p(), "win", T0)["lost"] == {}


def test_set_name():
    assert heroes.set_name("yuri+apocalypse-tank+be-phong-ten-lua-v3") == "Am sat chinh xac"
    assert heroes.set_name("yuri+apocalypse-tank+gatling-gun") is None


class Mem:
    def __init__(self):
        self.d = {}

    def fact(self, i, k):
        return self.d.get(k)

    def set_fact(self, i, k, v):
        self.d[k] = v


def _ctx(img=None):
    return SimpleNamespace(cfg={"rebels": {}}, mem=Mem(), dev=SimpleNamespace(idx=1), shot=lambda *a, **k: img)


def test_send_report_then_refuse(monkeypatch):
    ctx = _ctx()
    monkeypatch.setattr(heroes, "read_combo", lambda *a: "a+b+c")
    assert not rm.check(ctx, 30, 100)
    rm.sent(ctx, 30)
    p = ctx.mem.d[rm.FACT]["pending"][0]
    assert rm.settle(ctx) == 0                                      # chua du 5 phut -> khong mo thu
    p["at"] -= 600
    monkeypatch.setattr(rm, "_read_reports", lambda c, since: [{"t": p["at"] + 190, "lv": 30, "res": "lose"}])
    assert rm.settle(ctx) == 1 and ctx.mem.d[rm.FACT]["pending"] == []
    assert rm.check(ctx, 30, 100) and not rm.check(ctx, 25, 100)


def test_unknown_result_dropped_after_tries(monkeypatch):
    ctx = _ctx()
    ctx.mem.d[rm.FACT] = {"pending": [_p(at=rm.time.time() - 600)]}
    monkeypatch.setattr(rm, "_read_reports", lambda c, since: [])
    for _ in range(rm.TRIES + 1):
        rm.settle(ctx)
    assert ctx.mem.d[rm.FACT]["pending"] == [] and not ctx.mem.d[rm.FACT].get("lost")


def test_plain_march_never_taps_launch_for_lost_combo(monkeypatch):
    ctx = _ctx()
    ctx.back_out = ctx.ensure_world = lambda *a, **k: None
    monkeypatch.setattr(rm, "check", lambda *a: True)
    monkeypatch.setattr(rebels, "legion_power", lambda img: 100)
    monkeypatch.setattr(rebels, "march_out", lambda *a: pytest.fail("khong duoc Xuat chinh"))
    rec = {}
    assert rebels.plain_march(ctx, {}, rec, 30) == -1 and "30" in rec["fail"]


@real
def test_real_legion_screen():
    assert heroes.read_combo(cv2.imread(str(FX / "legion_yuri.png"))) == "apocalypse-tank+be-phong-ten-lua-v3+yuri"
    assert heroes.read_combo(cv2.imread(str(FX / "legion_empty.png"))) is None


def test_unknown_hero_saved_only_when_still(monkeypatch, tmp_path):
    rng = np.random.default_rng(1)
    a, b = (rng.integers(70, 255, (960, 540, 3), dtype=np.uint8) for _ in range(2))
    monkeypatch.setattr(heroes, "LEARNED", tmp_path)
    monkeypatch.setattr(heroes, "filled", lambda *k: True)
    assert heroes.read_combo(a, b) is None and not list(tmp_path.iterdir())
    c = heroes.read_combo(a, a.copy())
    assert c and len(list(tmp_path.iterdir())) == 3


@real
@pytest.mark.ocr
@pytest.mark.skipif(not TESS.exists(), reason="khong co Tesseract")
def test_real_report_list_matches_bot_log():
    ocr.init(str(TESS))
    got, oldest, odd = rm.read_page(cv2.imread(str(FX / "report_win.png")), T0)
    assert odd == 0 and [(r["lv"], r["res"]) for r in got] == [(1, "win"), (1, "win")]
    assert rm.settle_one(_p(lv=1), got) == "win" and oldest < T0
