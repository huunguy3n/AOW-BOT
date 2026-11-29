"""Chu du an 2026-11-29 #1: dong 4-5 khung Hanh quan bi che -> keo ban do doc lai, gop dong; tim kiem keo nhe ban do."""
from types import SimpleNamespace

from bot import ocr
from bot.modules import gather, observe


def test_merge_rows_fills_none():
    old = [{"remaining": 10}, {"remaining": None}, {"remaining": None}]
    new = [{"remaining": 9}, {"remaining": 5000}, {"remaining": None}]
    assert [r["remaining"] for r in observe.merge_march_rows(old, new)] == [10, 5000, None]
    assert observe.merge_march_rows(old, new[:2]) == old


def test_reread_nudges_until_all_read(monkeypatch):
    swipes = []
    dev = SimpleNamespace(swipe=lambda *a: swipes.append(a))
    ctx = SimpleNamespace(cfg={}, W=540, dev=dev, shot=lambda: None)
    reads = iter([[{"remaining": 1}, {"remaining": 2}, {"remaining": None}],
                  [{"remaining": 1}, {"remaining": 2}, {"remaining": 7}]])
    monkeypatch.setattr(ocr, "marches", lambda img, n: next(reads))
    monkeypatch.setattr(gather.time, "sleep", lambda s: None)
    rows = [{"remaining": 1}, {"remaining": None}, {"remaining": None}]
    out = observe.reread_hidden_rows(ctx, rows, 3)
    assert [r["remaining"] for r in out] == [1, 2, 7]
    assert len(swipes) == 2                      # 2 lan keo 1 chieu (khong keo ve)


def test_nudge_back_and_forth_keeps_target():
    swipes = []
    ctx = SimpleNamespace(cfg={}, W=540, dev=SimpleNamespace(swipe=lambda *a: swipes.append(a)))
    gather.time.sleep, orig = (lambda s: None), gather.time.sleep
    try:
        gather.nudge_map(ctx)
    finally:
        gather.time.sleep = orig
    (a, b) = swipes
    assert a[0] == b[2] and a[2] == b[0]          # keo qua roi ve dung cho cu


def test_overlays_to_move_only_on_hidden_rows():
    assert [o[0] for o in observe.overlays_to_move([4, 5])] == ["chat", "tro_ly"]
    assert observe.overlays_to_move([]) == []
    assert [o[0] for o in observe.overlays_to_move([5], done=["chat"])] == ["tro_ly"]
    assert observe.overlays_to_move([4], done=["chat", "tro_ly"]) == []


def test_reread_moves_overlay_first(monkeypatch):
    moved = []
    ctx = SimpleNamespace(cfg={}, W=540, dev=SimpleNamespace(swipe=lambda *a: None), shot=lambda: None)
    monkeypatch.setattr(observe, "move_overlays", lambda c, miss: moved.append(miss) or 1)
    monkeypatch.setattr(ocr, "marches", lambda img, n: [{"remaining": 1}, {"remaining": 2}])
    out = observe.reread_hidden_rows(ctx, [{"remaining": 1}, {"remaining": None}], 2)
    assert moved == [[2]] and [r["remaining"] for r in out] == [1, 2]
