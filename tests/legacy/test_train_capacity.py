"""23/12 chu du an: muc luyen theo suc chua quan doan (nha chinh + so quan doan), khong con T3 co dinh 1200 / doi."""
import types
from pathlib import Path

import cv2
import pytest

from bot import ocr
from bot.modules import gather, train

ROOT = Path(__file__).resolve().parents[2]
TESS = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")


class Mem(dict):
    def __bool__(self):          # tri nho that luon "co", dict rong thi khong
        return True

    def fact(self, i, k, d=None):
        return self.get((i, k), d)

    def set_fact(self, i, k, v):
        self[(i, k)] = v


def _ctx(hq, march_total, caps=None, tab=0):
    m = Mem()
    ctx = types.SimpleNamespace(mem=m, dev=types.SimpleNamespace(idx=5), _train_tab=tab,
                                store=types.SimpleNamespace(inst=lambda i: {"hq_level": hq, "march_total": march_total}))
    if caps:
        gather.note_caps(ctx, caps, now=1000)
    return ctx


def test_targets_by_corps_and_main_corps():
    ctx = _ctx(12, 2, [4250, 4000, None])
    assert train.target_for(ctx, {}, 3) == 8500           # duoi 19: 2 quan doan
    assert train.target_for(ctx, {}, 5) == 4250           # T4+: 1 quan doan chinh
    ctx._train_tab = 1
    assert train.target_for(ctx, {}, 3) == 8000
    assert train.target_for(_ctx(19, 2, [5000] * 3), {}, 3) == 15000
    assert train.target_for(_ctx(30, 5, [100000] * 3), {}, 3) == 500000


def test_account_goal_replaces_capacity_for_t3_only():
    ctx = _ctx(30, 5, [100000] * 3)
    ctx.cfg = {"train": {"goal_tier": 3, "goal_count": 1000000}}
    assert train.target_for(ctx, {}, 3) == 1000000
    assert train.target_for(ctx, {}, 10) == 100000        # bac khac: van 1 quan doan
    ctx.cfg = {"train": {"goal_tier": 10, "goal_count": 200000}}
    assert train.target_for(ctx, {}, 10) == 200000
    assert train.target_for(ctx, {}, 3) == 500000
    ctx.cfg = {"train": {"goal_tier": 0, "goal_count": 200000}}
    assert train.goal(ctx.cfg) is None


def test_unknown_capacity_no_limit():
    """23/12 chu du an "tat config gioi han quan doan": khong con moc co dinh, ke ca gia tri cu trong settings.json."""
    assert train.target_for(_ctx(12, 2), {"troops_per_march": 6001}, 3) is None


def test_note_caps_keeps_biggest_until_old():
    ctx = _ctx(12, 2, [4250, None, 3000])
    gather.note_caps(ctx, [2000, 4000, None], now=2000)
    assert ctx.mem.fact(5, gather.CAP_FACT)["cap"] == [4250, 4000, 3000]
    gather.note_caps(ctx, [2000, None, None], now=1000 + gather.LOAD_WINDOW_S + 1)
    assert ctx.mem.fact(5, gather.CAP_FACT)["cap"] == [2000, 4000, 3000]


def test_parse_cap():
    assert gather.parse_cap("5111398/111,398") == 111398
    assert gather.parse_cap("0/0") is None
    assert gather.parse_cap("111398") is None


@pytest.mark.parametrize("name,y,want", [("loot_legion_i1", 423, [111398] * 3), ("legion_empty_i1", 445, [None] * 3)])
def test_read_caps_real(name, y, want):
    f = ROOT / "tests" / "fixtures" / f"{name}.png"
    if not f.exists() or not TESS.exists():
        pytest.skip("anh / Tesseract chi co tren may chu du an")
    ocr.init(str(TESS))
    assert gather.read_caps(cv2.imread(str(f)), y) == want


def test_goal_account_revisits_when_batch_ends(monkeypatch):
    from bot import scheduler
    m = Mem()
    m.set_fact(5, "train_busy", {"1": {"tier": 3, "until": 2000.0}, "2": {"tier": 3, "until": 500.0}})
    monkeypatch.setattr(scheduler, "_last", lambda *a: (1000.0, "ok", 1))
    cfg = {"train": {"goal_tier": 3, "goal_count": 1000000}}
    p = scheduler.plan_train(m, 5, cfg, 1500.0)
    assert (p.at, p.ready) == (2000.0, False)          # me 500 da duoc buoc train (luc 1000) xu ly
    assert scheduler.plan_train(m, 5, {"train": {}}, 1500.0) is None


def test_goal_account_keeps_revisiting_until_goal_reached(monkeypatch):
    from bot import scheduler
    m = Mem()
    m.set_fact(5, "train_busy", {"0": {"tier": 3, "until": 500.0}, "1": {"tier": 3, "until": 90000.0}})
    monkeypatch.setattr(scheduler, "_last", lambda *a: (1000.0, "ok", 0))
    cfg = {"train": {"goal_tier": 3, "goal_count": 10}}
    assert scheduler.plan_train(m, 5, cfg, 1500.0).at == 1000.0 + 3600     # loai 0, 2 khong biet gio xong
    m.set_fact(5, "train_nores", {"until": 7000.0})
    assert scheduler.plan_train(m, 5, cfg, 1500.0).at == 7000.0
    for k in range(3):
        m.set_fact(5, f"train_goal_full:{k}", {"at": 1200.0, "goal": [3, 10]})
    assert scheduler.plan_train(m, 5, cfg, 1500.0) is None                 # dat du ca 3 loai


@pytest.mark.parametrize("owned,focus,want_tier", [("50,000", 10, 8), ("300,000", 10, None), ("50,000", 8, 8)])
def test_pick_goal_trains_until_count(monkeypatch, owned, focus, want_tier):
    ctx = _ctx(30, 5)
    ctx.shot = lambda: None
    monkeypatch.setattr(train, "select_tier", lambda *a: True)
    monkeypatch.setattr(train, "back_to_focus", lambda *a: True)
    monkeypatch.setattr(ocr, "text", lambda *a, **k: owned)
    assert train.pick_goal(ctx, {}, focus, (8, 200000)) == want_tier
    assert train.goal_full_recent(ctx, {}, (8, 200000)) is (want_tier is None)
    assert not train.goal_full_recent(ctx, {}, (9, 200000))     # doi muc -> kiem lai
