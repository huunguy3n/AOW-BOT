"""26/12: so nho theo bieu tuong cua cham do (bot/iconbook.py), cua thep chuyen canh, kho man la xoay vong."""
import json
import os
import types

import cv2
import numpy as np
import pytest

from bot import iconbook, screens

CFG = {"base_min": 60, "cap_min": 360}
NOON = 20000 * 86400 + 43200


def _city(num=None, seed=1):
    img = np.random.default_rng(seed).integers(0, 90, (960, 540, 3), np.uint8)
    img[300:340, 490:525] = np.random.default_rng(9).integers(0, 255, (40, 35, 3), np.uint8)
    cv2.circle(img, (527, 298), 8, (20, 20, 250), -1)
    if num is not None:
        cv2.putText(img, str(num), (523, 302), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 255), 1)
    return img


def test_badge_signature_ignores_background():
    a, b = _city(2, seed=1), _city(2, seed=5)
    assert iconbook.same_badge(iconbook.badge_sig(a, 527, 298), iconbook.badge_sig(b, 528, 298))
    assert not iconbook.same_badge(iconbook.badge_sig(a, 527, 298), iconbook.badge_sig(_city(3), 527, 298))
    assert iconbook.badge_sig(_city(), 527, 298) == ""
    assert iconbook.badge_sig(a, 2, 2) is None


def test_open_rules():
    s2, s3 = iconbook.badge_sig(_city(2), 527, 298), iconbook.badge_sig(_city(3), 527, 298)

    def go(e, sig, dt):
        return iconbook.should_open(e and {"at": NOON, "fails": 0, **e}, sig, NOON + dt, CFG)[0]
    assert go(None, s2, 0)
    assert go({"left": None}, s2, 60)                       # da tat, nay hien lai
    assert not go({"left": s2}, s2, 600)                    # so khong doi
    assert go({"left": s2}, s3, 600)                        # so doi
    assert go({"left": s2}, s2, 3601)
    assert not go({"left": s2, "fails": 3}, s2, 3601)       # rong 3 lan -> cho 4 gio
    assert not go({"left": s2, "fails": 3}, s3, 600)        # so nhay ma lan nao cung rong
    assert go({"left": s2, "fails": 9}, s2, 43300)          # sang ngay game moi
    assert iconbook.wait_s(9, CFG) == 360 * 60


def test_book_roundtrip(monkeypatch):
    facts = {}
    mem = types.SimpleNamespace(fact=lambda i, k: facts.get(k), set_fact=lambda i, k, v: facts.update({k: json.loads(json.dumps(v))}))
    ctx = types.SimpleNamespace(cfg={}, mem=mem, dev=types.SimpleNamespace(idx=3))
    now = [NOON]
    monkeypatch.setattr(iconbook.time, "time", lambda: now[0])
    b, img = iconbook.Book(ctx), _city(2)
    assert b.check(img, 527, 298)[0]
    b.note(img, img, 527, 298, "generic", False, 30, [(527, 298)])
    now[0] += 600
    assert not iconbook.Book(ctx).check(img, 527, 298)[0]
    assert iconbook.Book(ctx).changed(_city(3), 527, 298)
    b.note(img, _city(), 527, 298, "generic", True, 10, [])
    assert facts["iconbook"][0] | {"h": 0} == {"cell": "12,7", "h": 0, "kind": "generic", "opens": 2, "useful": 1, "secs": 40,
                                               "fails": 0, "left": None, "at": NOON + 600}
    ctx.cfg = {"iconbook": {"enabled": False}}
    assert iconbook.Book(ctx).check(img, 527, 298)[0]


def test_gate_by_steel_bands():
    img = np.full((960, 540, 3), (60, 160, 60), np.uint8)
    assert not screens.is_gate(img)
    for (a, b), f in zip(screens.GATE_ROWS, screens.GATE):
        img[a:b, :round(540 * f)] = (140, 140, 140)
    assert screens.is_gate(img)
    img[:60], img[900:] = 140, 140                          # man doi hinh Chien dich: xam ca dai
    assert not screens.is_gate(img)


def test_unknown_store_rotates_and_counts(tmp_path, monkeypatch):
    monkeypatch.setattr(screens, "UNKNOWN_DIR", str(tmp_path))
    monkeypatch.setattr(screens, "UNKNOWN_MAX", 3)

    def pic(s):
        return cv2.resize(np.random.default_rng(s).integers(0, 255, (8, 9, 3), np.uint8), (540, 960), interpolation=cv2.INTER_NEAREST)
    first = screens.save_unknown(pic(0), 1, "quests")
    assert first and screens.save_unknown(pic(0), 2) is None
    assert json.load(open(tmp_path / "index.json"))[os.path.basename(first)]["n"] == 2
    os.utime(first, (1, 1))
    assert all(screens.save_unknown(pic(s), 1) for s in (1, 2, 3))
    assert len(list(tmp_path.glob("*.png"))) == 3 and not os.path.exists(first)


@pytest.mark.parametrize("moving", [True, False])
def test_goto_waits_for_moving_unknown(monkeypatch, moving):
    from bot.ctx import Ctx
    seq = iter(range(99))
    acts = []
    ctx = Ctx.__new__(Ctx)
    monkeypatch.setattr(Ctx, "learner", None)
    ctx.nav, ctx.dev, ctx.v, ctx.cfg = [], types.SimpleNamespace(idx=1), None, {}
    monkeypatch.setattr(Ctx, "shot", lambda self: np.full((960, 540, 3), (next(seq) * 10 % 250) if moving else 5, np.uint8))
    n = iter(range(99))
    monkeypatch.setattr(screens, "nav_action", lambda i, v, t: ("city", "done", None) if next(n) >= 2 else ("unknown", "back", None))
    monkeypatch.setattr(screens, "save_unknown", lambda *a: acts.append("save"))
    monkeypatch.setattr(Ctx, "_follow_unknown_guide", lambda self, img: False)
    monkeypatch.setattr(Ctx, "safe_back", lambda self: acts.append("back"))
    monkeypatch.setattr("bot.ctx.time.sleep", lambda s: None)
    assert ctx.goto("city")
    assert acts == ([] if moving else ["save", "back"] * 2)


def test_icon_memory_ignores_moving_background():
    from bot import deadspots
    rng = np.random.default_rng(1)
    icon = cv2.resize(rng.integers(0, 255, (6, 6, 3), np.uint8), (40, 40))

    def shot():
        img = rng.integers(0, 255, (960, 540, 3), np.uint8)
        img[170:210, 488:528] = icon
        return img
    e = iconbook.update([], iconbook.Book._key(shot(), 526, 172), "generic", False, 1, "", 0)
    assert deadspots.match(e, iconbook.Book._key(shot(), 526, 172)) is e[0]


def test_badge_is_a_round_disc_not_hospital_cross():
    from bot.badges import is_badge
    from bot.modules import reddots
    img = _city(2)
    assert is_badge(img, 527, 298) and is_badge(img, 528, 298)
    cv2.rectangle(img, (95, 548), (125, 568), (70, 70, 250), -1)     # chu thap do tren mai benh vien
    cv2.rectangle(img, (102, 540), (118, 576), (70, 70, 250), -1)
    assert not is_badge(img, 110, 558)
    assert not is_badge(img, 2, 2)                                   # sat mep khong loi
    assert [d for d in reddots._left(img) if d[1] < 500] and not [d for d in reddots._left(img) if 500 < d[1] < 600]


def test_long_fact_survives(tmp_path):
    from bot.memory import Memory
    m, v = Memory(str(tmp_path / "m.db")), [{"cell": f"{i},1", "left": "a" * 60} for i in range(60)]
    m.set_fact(1, "iconbook", v)
    assert m.fact(1, "iconbook") == v
