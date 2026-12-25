"""Chu du an 25/12: #1 phai co 4 quan doan danh duoc Lv.25, 1 quan doan danh duoc Lv.30 -> bot tu xep quan (bot/squad.py)."""
import time
from pathlib import Path

import cv2
import pytest

from bot import ocr, squad
from bot.modules import rebels

FX = Path("tests/fixtures/squad")
LL = {"legion_levels": {"1": 30, "2": 25}}


class Mem:
    def __init__(self, **f):
        self.f = f

    def fact(self, idx, k):
        return self.f.get(k)


def shot(n):
    p = FX / f"{n}.png"
    if not p.exists():
        pytest.skip("khong co anh that")
    return cv2.imread(str(p))


def test_parse_pair():
    assert squad.parse_pair("23000/111398") == (23000, 111398)
    assert squad.parse_pair("5111398/111,398") == (111398, 111398)      # dinh icon
    assert squad.parse_pair("57985/52225") == (57985, 52225)            # vua thao may bay
    assert squad.parse_pair("abc") is None and squad.parse_pair("12/") is None


def test_is_full_tolerates_last_digits():
    assert squad.is_full((67200, 67206)) and squad.is_full((57985, 52225))
    assert not squad.is_full((71752, 111398)) and not squad.is_full(None)


def test_kind_of():
    assert [squad.kind_of(t) for t in ("doi hang truoc", "doi hang giua", "doi hang sau", "")] == [0, 1, 2, None]


def test_real_plane_and_rows():
    assert squad.plane_empty(shot("m2b")) and squad.plane_empty(shot("go2")) and squad.plane_empty(shot("k0"))
    assert not squad.plane_empty(shot("m2")) and not squad.plane_empty(shot("d3")) and not squad.plane_empty(shot("d1"))
    rs = squad.rows(shot("o1"))
    assert [round(y / 100) for y, _ in rs] == [5, 6, 7, 8][:len(rs)] and len(rs) >= 3
    assert rs[0][1] > 260 and rs[1][1] <= 216


def test_real_numbers():
    import yaml
    if not ocr.init(yaml.safe_load(open("config.yaml", encoding="utf-8"))["gather"].get("tesseract_cmd")):
        pytest.skip("khong co tesseract")
    assert squad.counts(shot("d3")) == [(61423, 61423)] * 3
    assert squad.counts(shot("o1"))[0] == (71752, 111398)
    assert squad.stamina(shot("a")) == 4 and squad.stamina(shot("h4")) == 30
    assert squad.target_gone(shot("c4")) and not squad.target_gone(shot("h4"))
    assert [squad.row_kind(shot("d1"), y) for y, _ in squad.rows(shot("d1"))[:3]] == [0, 1, 2]


def test_target_gone_text():
    assert squad.target_gone_text("Tieu hao the luc:0 G)")
    assert not squad.target_gone_text("Tieu hao the luc:30 G)") and not squad.target_gone_text("")


def test_only_table_accounts_use_squad():
    assert rebels.use_squad(LL) and not rebels.use_squad({})
    assert not rebels.use_squad({**LL, "squad": False})


def test_no_stamina_does_not_hold_strongest_legion():
    now = time.time()
    far = Mem(rebels_stamina={"at": now, "ready": now + 7800})
    near = Mem(rebels_stamina={"at": now, "ready": now + 1200})
    assert not rebels.can_attack_soon(far, 1, LL, now)
    assert rebels.can_attack_soon(near, 1, LL, now) and rebels.can_attack_soon(Mem(), 1, LL, now)
    assert rebels.stamina_wait(far, 1, LL, now) and rebels.stamina_wait(far, 1, {}, now) is None
    assert squad.stamina_ready_at(4, now) == now + 26 * 300


def test_prepare_never_presses_recommend(monkeypatch):
    """Chu du an 25/12: chi xep quan - doi yeu thi thoi, khong bam "Doi hinh de xuat" (doi tuong + may bay)."""
    calls = []
    monkeypatch.setattr(squad, "arm", lambda ctx, planes: calls.append(tuple(planes)))
    monkeypatch.setattr(rebels, "recommend", lambda ctx: calls.append("recommend"))
    monkeypatch.setattr(rebels, "legion_power", lambda img: 50_478_404)
    assert rebels.prepare(type("C", (), {"shot": lambda self: None})(), LL, "73000000") == 50_478_404 and calls == [()]


def test_fresh_weak_expires():
    rec = {"weak": {"3:25": 1000}}
    assert rebels.fresh_weak(rec, "3", 25, 60, now=2000) and not rebels.fresh_weak(rec, "3", 25, 60, now=5000)
    assert not rebels.fresh_weak(rec, "4", 25, 60, now=2000) and not rebels.fresh_weak(rec, "3", 20, 60, now=2000)


def _launch(monkeypatch, **patch):
    from types import SimpleNamespace
    taps, facts, armed = [], {}, []
    monkeypatch.setattr(squad, "arm", lambda ctx, planes: armed.append(tuple(planes)))
    monkeypatch.setattr(rebels, "legion_power", lambda img: 90_000_000)
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: False)
    monkeypatch.setattr(rebels, "rally_started", lambda ctx: True)
    monkeypatch.setattr(squad, "stamina", lambda img: patch.get("stamina", 60))
    monkeypatch.setattr(squad, "target_gone", lambda img: patch.get("gone", False))
    monkeypatch.setattr(rebels, "stamina_refill", lambda ctx, rc: 0)
    monkeypatch.setattr(rebels.rally_memory, "check", lambda *a: False)
    monkeypatch.setattr(rebels.rally_memory, "sent", lambda *a: None)
    mem = SimpleNamespace(fact=lambda i, k: facts.get(k), set_fact=lambda i, k, v: facts.__setitem__(k, v))
    ctx = SimpleNamespace(tap_tpl=lambda n, **k: taps.append(n) or True, find=lambda n, **k: n == "common/btn_to_city",
                          wait_for=lambda n, timeout=0: n == "rebels/legion_title" and "rebels/btn_march_out" not in taps,
                          shot=lambda: None, tap=lambda x, y, wait=0: taps.append((x, y)), save_debug=lambda *a: None,
                          back_out=lambda n=1: None, ensure_world=lambda: None, march_sent=lambda: None, mem=mem,
                          dev=SimpleNamespace(idx=1), cfg={})
    return rebels.launch_rally(ctx, LL, {"lvmax": 30}, 25, "73000000"), taps, facts, armed


def test_launch_arms_tab_then_marches(monkeypatch):
    r, taps, _, armed = _launch(monkeypatch)
    assert r == 1 and armed == [()] and (rebels.LEGION_TABS["2"], 424) in taps


def test_launch_target_gone_searches_again(monkeypatch):
    r, taps, _, _ = _launch(monkeypatch, gone=True)
    assert r == -3 and "rebels/btn_march_out" not in taps


def test_launch_without_stamina_waits_without_arming(monkeypatch):
    r, taps, facts, armed = _launch(monkeypatch, stamina=4)
    assert r == 0 and not armed and "rebels/btn_march_out" not in taps
    assert facts["rebels_stamina"]["ready"] > time.time() + 7000


def test_row_count_reads_stock():
    if not ocr.init(r"C:\Program Files\Tesseract-OCR\tesseract.exe"):
        pytest.skip("khong co tesseract")
    assert squad.row_count(shot("o1"), squad.rows(shot("o1"))[0][0]) == (71752, 271805)
    assert squad.row_count(shot("d1"), squad.rows(shot("d1"))[1][0]) == (111398, 111691)


def _sim(monkeypatch, stock, miss):
    """Danh sach gia: hang (loai, bac) cao -> thap; `miss`: so lan keo dau tien cua hang 0 khong an."""
    cap, put, fails = 111398, [0] * len(stock), [miss]
    kinds = [i % 3 for i in range(len(stock))]
    ys = [528 + 99 * i for i in range(len(stock))]

    def drag(ctx, y, full):
        i = ys.index(y)
        if i == 0 and fails[0]:
            fails[0] -= 1
            return
        used = sum(p for p, k in zip(put, kinds) if k == kinds[i])
        put[i] = min(stock[i], put[i] + cap - used)
    monkeypatch.setattr(squad, "to_top", lambda ctx: None)
    monkeypatch.setattr(squad, "down", lambda ctx: None)
    monkeypatch.setattr(squad, "drag_row", drag)
    monkeypatch.setattr(squad, "rows", lambda img: [(y, 212) for y in ys])
    monkeypatch.setattr(squad, "row_kind", lambda img, y: kinds[ys.index(y)])
    monkeypatch.setattr(squad, "row_count", lambda img, y: None)
    monkeypatch.setattr(squad, "handle_x", lambda img, y: squad.TRACK[1] if put[ys.index(y)] == stock[ys.index(y)] else 212)
    monkeypatch.setattr(squad, "counts", lambda img: [(sum(p for p, k in zip(put, kinds) if k == j), cap) for j in range(3)])
    monkeypatch.setattr(squad.time, "sleep", lambda s: None)
    cs = squad.fill(type("C", (), {"shot": lambda self: None})())
    return put, cs


def test_missed_drag_never_falls_to_lower_tier(monkeypatch):
    """25/12 19:24: tank bac 10 con 271.805 nhung cu keo dau khong an -> van phai la bac 10, khong lap bac 9."""
    put, cs = _sim(monkeypatch, [271805, 111691, 120656, 155172, 0, 0], miss=2)
    assert put[0] == 111398 and put[3] == 0 and all(squad.is_full(c) for c in cs)


def test_lower_tier_only_when_stock_runs_out(monkeypatch):
    put, cs = _sim(monkeypatch, [40000, 111691, 120656, 155172, 0, 0], miss=0)
    assert put[0] == 40000 and put[3] == 71398 and all(squad.is_full(c) for c in cs)


def test_to_top_scrolls_until_list_stops(monkeypatch):
    """25/12 19:38: danh sach dang o xa dau (7 cu vuot) -> van phai len toi dau, khong dung sau 3 cu."""
    import numpy as np
    pos = [7]
    rng = np.random.default_rng(0).integers(0, 255, (1400, 540, 3), dtype=np.uint8)

    class Dev:
        def swipe(self, x1, y1, x2, y2, ms):
            assert not squad.TRACK[0] - 10 <= x1 <= squad.TRACK[1] + 10      # khong cham thanh truot
            pos[0] = max(0, pos[0] - 1)
    monkeypatch.setattr(squad.time, "sleep", lambda s: None)
    ctx = type("C", (), {"dev": Dev(), "shot": lambda self: rng[pos[0] * 50:pos[0] * 50 + 960]})()
    assert squad.to_top(ctx) and pos[0] == 0
    assert not squad.list_still(shot("d1"), shot("d3"))


def _run(monkeypatch, results, done, table=True):
    from types import SimpleNamespace

    from bot import scheduler
    seq = list(results)
    monkeypatch.setattr(rebels, "attack", lambda ctx: seq.pop(0) if seq else 0)
    monkeypatch.setattr(scheduler, "rebels_done_today", lambda *a: done)
    rc = {"daily_target": 5, **({"legion_levels": {"1": 30, "2": 25, "3": 25}} if table else {})}
    ctx = SimpleNamespace(cfg={"rebels": rc}, mem=None, dev=SimpleNamespace(idx=1), ensure_city=lambda: None)
    return rebels.run(ctx)


def test_one_visit_sends_every_able_legion(monkeypatch):
    assert _run(monkeypatch, [1, 1, 0, 1], 0) == 2              # doi 1 + doi 2 di, doi 3 yeu -> dung
    assert _run(monkeypatch, [1, 1, 1], 3) == 2                 # con 2 luot trong ngay
    assert _run(monkeypatch, [1, 1, 1], 0, table=False) == 1    # farm: van 1 doi / lan ghe


def test_weak_legion_remembered_longer_than_busy():
    rc = {"legion_levels": {"1": 25, "2": 25}, "table_retry_min": 60}
    assert rebels.weak_ttl(rc) == 180 and rebels.busy_ttl(rc) == 60
    rec = {"busy": {"1": 1000}, "weak": {"2:25": 1000}}
    assert rebels.level_blocked(rc, rec, 25, 1000 + 3000, 60, 180)
    assert not rebels.level_blocked(rc, rec, 25, 1000 + 4000, 60, 180)      # doi 1 het 'ban' -> thu lai
