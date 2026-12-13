"""R1 + R2 (chu du an 13/12): bot bam du thua - cho cham vo ich, lop ghim du doan thua, quet cham do moi."""
import time
import types

import numpy as np

from bot import deadspots
from bot.modules import notify, reddots

NOW = 1_800_000_000.0


def _img(seed=0):
    rng = np.random.default_rng(seed)
    return rng.integers(0, 255, (960, 540, 3), dtype=np.uint8)


# ---------- deadspots ----------
def test_spot_dead_after_two_noops_then_forgotten_on_change():
    img = _img()
    k = deadspots.key(img, 200, 300)
    e = deadspots.note([], k, False, NOW)
    assert not deadspots.is_dead(e, k, NOW)          # 1 lan chua du
    e = deadspots.note(e, k, False, NOW)
    assert deadspots.is_dead(e, k, NOW + 60)
    assert not deadspots.is_dead(e, k, NOW + 13 * 3600)  # het han ttl 12 gio
    e = deadspots.note(e, k, True, NOW)               # cham an -> quen
    assert not deadspots.is_dead(e, k, NOW + 60)


def test_spot_same_cell_other_look_not_dead():
    a, b = _img(1), _img(2)
    ka = deadspots.key(a, 200, 300)
    e = deadspots.note(deadspots.note([], ka, False, NOW), ka, False, NOW)
    assert deadspots.is_dead(e, deadspots.key(a, 200, 300), NOW)
    assert not deadspots.is_dead(e, deadspots.key(b, 200, 300), NOW)   # cung o, vat khac (trang khac)
    assert not deadspots.is_dead(e, deadspots.key(a, 400, 300), NOW)   # o khac


def test_spots_class_without_memory_uses_ctx():
    ctx = types.SimpleNamespace(cfg={}, dev=types.SimpleNamespace(idx=0))
    s = deadspots.Spots(ctx, "t")
    img = _img()
    s.note(img, 100, 100, False)
    s.note(img, 100, 100, False)
    assert s.dead(img, 100, 100) and s.skipped == 1
    ctx.cfg = {"deadspots": {"enabled": False}}
    assert not deadspots.Spots(ctx, "t").dead(img, 100, 100)


# ---------- Tinh bao: lop ghim du doan khong thang ----------
def _ictx():
    return types.SimpleNamespace(cfg={"notify": {}}, dev=types.SimpleNamespace(idx=0), mem=None)


def test_pred_class_blocked_after_streak_and_cleared_on_fight():
    ctx = _ictx()
    notify.note_pred(ctx, "skip", "guns-gold")
    assert notify.pred_blocked(ctx, None, NOW + 1) == {}
    notify.note_pred(ctx, "lose_pred", "guns-gold")
    assert "guns-gold" in notify.pred_blocked(ctx, None, time.time())
    notify.note_pred(ctx, "win", "guns-gold")
    assert notify.pred_blocked(ctx, None, time.time()) == {}


def test_pred_class_expires_after_hours():
    ctx = _ictx()
    ctx._intel_pred = {"skull-gold": {"power": None, "at": NOW - 7 * 3600, "n": 3}}
    assert notify.pred_blocked(ctx, None, NOW) == {}
    assert ctx._intel_pred == {}


def test_pred_memory_off():
    ctx = _ictx()
    ctx.cfg["notify"]["intel_pred_memory"] = False
    notify.note_pred(ctx, "skip", "a")
    notify.note_pred(ctx, "skip", "a")
    assert not getattr(ctx, "_intel_pred", None)


# ---------- cham do: quet theo dau van tay ----------
def test_due_with_max_interval_skips_when_nothing_new():
    last = NOW - 70 * 60          # 70 phut: luat cu da quet
    assert reddots.due(last, NOW, 30, False, [])[0]
    assert not reddots.due(last, NOW, 30, False, [], 180)[0]
    assert reddots.due(last, NOW, 30, False, [(500, 300)], 180)[0]
    assert reddots.due(last, NOW, 30, True, [], 180)[0]
    assert reddots.due(NOW - 181 * 60, NOW, 30, False, [], 180)[0]
    assert reddots.due(None, NOW, 30, False, [], 180)[0]


def test_seen_keys_only_tried_and_not_temp():
    a, b, c = (100, 100), (300, 500), (500, 800)
    tried = {reddots._key(a), reddots._key(c)}
    temp = {reddots._key(c)}
    assert reddots.seen_keys([a, b, c], tried, temp) == [reddots._k2s(reddots._key(a))]
