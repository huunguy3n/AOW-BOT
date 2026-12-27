"""Chu du an 24/12 (#1): bo do ghim Tinh bao vang / tim, giu quan doan vo ich cho phan quan,
Phuc loi nhan 1 trong 2 dong."""
import time
import types

import cv2
import numpy as np
import pytest
from test_intel_separate_limits import Ctx, Mem, run  # noqa: F401

from bot import intel_watch, tapguard
from bot.ctx import Ctx as RealCtx
from bot.modules import gather, notify, rebels, warday
from bot.vision import Vision

NOW = 1_800_000_000.0


def test_new_pin_on_same_spot_gets_its_own_retry_after_potion(run):  # noqa: F811
    c = Ctx({(334, 625): "guns-purple"})
    n = []

    def result(cls, ctx):
        n.append(cls)
        if len(n) == 2:                      # tran 1 thang -> ghim MOI hien dung cho cu o lan quet lai
            ctx.later = True
        return "retry" if len(n) in (1, 3) else "win"
    find_all = c.v.find_all

    def reappear(img, name, **k):
        if getattr(c, "later", False) and not c.pins:
            c.later = False
            c.pins[(334, 625)] = "guns-purple"
        return find_all(img, name, **k)
    c.v.find_all = reappear
    run(c, result)
    assert len(n) == 4                       # thuoc, thang, thuoc, thang (truoc day dung o lan 3)


@pytest.mark.parametrize("cls,left", [("skull-gold", True), ("guns-purple", True), ("skull-blue", False)])
def test_gold_purple_left_does_not_lock_until_refresh(run, cls, left):  # noqa: F811
    m = Mem(intel_next_refresh=NOW + 8 * 3600)
    run(Ctx({(100, 200): cls}, mem=m), lambda *_: "unknown_target")
    until = m.fact(0, "intel_empty_until")
    # 27/12: het viec -> cho moc ghim moi (co the la moc sinh ghim giua dot), khong phai thu lai sau 20 phut
    assert bool(m.fact(0, "intel_left")) is left
    assert (until < NOW + 3600) if left else until == min(NOW + 8 * 3600 + 30, intel_watch.next_spawn(NOW))


def test_left_retries_are_limited_per_refresh():
    m = Mem(intel_next_refresh=NOW + 8 * 3600)
    ctx = types.SimpleNamespace(mem=m, dev=types.SimpleNamespace(idx=0))
    assert intel_watch.mark_left(ctx, now=NOW) == NOW + 1200
    m.set_fact(0, "intel_next_refresh", NOW + 8 * 3600 + 4)       # doc lai dong ho lech vai giay = cung dot
    assert intel_watch.mark_left(ctx, now=NOW + 3600)
    assert intel_watch.mark_left(ctx, now=NOW + 7200) is None
    m.set_fact(0, "intel_next_refresh", NOW + 16 * 3600)          # dot moi -> dem lai
    assert intel_watch.mark_left(ctx, now=NOW + 9 * 3600)


def test_lost_class_is_not_left(monkeypatch):
    monkeypatch.setattr(notify, "blocked_classes", lambda c: {"guns-gold": (1, 1)})
    monkeypatch.setattr(notify, "locked_classes", lambda c: {"crate-purple": 1})
    heads = [types.SimpleNamespace(cls=k, color=k.split("-")[1], x=1, y=1)
             for k in ("guns-gold", "crate-purple", "skull-gold")]
    assert notify.pins_left(None, "img", heads) == ["skull-gold"]


def test_no_reserve_when_every_level_is_locked(monkeypatch):
    monkeypatch.setattr(warday, "gather_day", lambda cfg, now=None: False)
    now = time.time()
    rc = {"daily_target": 10, "levels": ["30", "25"]}
    m = Mem(hq_level=30, rebels_starved=now, rebels_levels={"best": 30, "fail": {"30": now, "25": now}})
    m.query = lambda *a: []
    ctx = types.SimpleNamespace(cfg={"rebels": rc, "modules": {"rebels": True}}, mem=m,
                                dev=types.SimpleNamespace(idx=0))
    assert gather.rebels_reserve(ctx) == 0
    m.facts["rebels_levels"]["fail"].pop("25")                    # con Lv.25 danh duoc -> van de danh
    assert gather.rebels_reserve(ctx) == 1


def test_reserve_kept_with_legion_table_or_lock_ending_soon():
    now = time.time()
    m = Mem(rebels_levels={"best": 30, "fail": {"30": now, "25": now}})
    assert rebels.can_attack_soon(m, 0, {"levels": [30, 25], "legion_levels": {"1": 30}})
    m.facts["rebels_levels"]["fail"]["25"] = now - 11.5 * 3600     # con 30 phut het khoa
    assert rebels.can_attack_soon(m, 0, {"levels": [30, 25]})


def _popup(noise):
    """Khung gia: chu "Chuc mung nhan duoc" dung cho (100, 218) tron voi nen -> diem khop thap nhu anh that."""
    rng = np.random.default_rng(0)
    img = np.full((960, 540, 3), 60, np.uint8)
    t = cv2.imread("templates/common/msg_reward.png")
    bg = cv2.GaussianBlur(rng.integers(0, 255, t.shape, np.uint8), (0, 0), 3)
    bg = cv2.normalize(bg, None, 0, 255, cv2.NORM_MINMAX)
    img[218:218 + t.shape[0], 100:100 + t.shape[1]] = cv2.addWeighted(t, 1 - noise, bg, noise, 0)
    return img


def test_weak_reward_text_at_its_place_is_recognised():
    c = types.SimpleNamespace(v=Vision("templates"),
                              REWARD_MSG_ROI=RealCtx.REWARD_MSG_ROI, REWARD_MSG_TH=RealCtx.REWARD_MSG_TH)
    for noise in (0.3, 0.4, 0.5, 0.6, 0.7):
        img = _popup(noise)
        s = c.v.best(img, "common/msg_reward")[2]
        if 0.5 <= s < 0.72:
            break
    else:
        pytest.fail("khong tao duoc khung khop yeu")
    assert c.v.find(img, "common/msg_reward", th=0.75) is None    # luat cu: bo sot
    assert RealCtx.reward_msg(c, img)
    assert not RealCtx.reward_msg(c, np.full((960, 540, 3), 60, np.uint8))


def test_second_welfare_row_moving_up_is_claimed(monkeypatch):
    rows = [1, 1]
    monkeypatch.setattr(notify, "glow_tiles", lambda img: [(138, 728)] if rows else [])
    monkeypatch.setattr(notify, "nhan_tiles", lambda img: [])
    monkeypatch.setattr(notify, "epic_header", lambda img: None)
    monkeypatch.setattr(notify, "tile_locked", lambda img, x, y: False)
    c = types.SimpleNamespace(mem=None, dev=types.SimpleNamespace(idx=1), tap_guard=tapguard.TapGuard(),
                              shot=lambda: None,
                              tap=lambda *a, **k: rows.pop(), tap_tpl=lambda *a, **k: False, dismiss_reward=lambda: 1)
    assert notify.claim_glow_tiles(c) == 2 and not rows
