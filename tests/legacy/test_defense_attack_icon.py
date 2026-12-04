"""02/12 (chu du an): vien nhay do + icon radar 3 may bay do = can cu bi tan cong.

Loi that #1 20:01: runner da thay mep nhay do, defense.run() kiem lai bang anh moi (mep dang tat) -> khong bat khien.
"""
import os
import types

import numpy as np
import pytest

from bot.modules import defense

FIX = "tests/fixtures/attack_city_20261202.png"


def test_edge_hit_rules():
    assert defense.edge_hit((0.96, 0.60))
    assert defense.edge_hit((0.62, 0.45))
    assert not defense.edge_hit((0.49, 0.25))
    assert not defense.edge_hit((0.9, 0.1))     # chi 1 mep do (bang nen do 1 ben)


def test_no_icon_on_plain_or_red_badge_screen():
    img = np.full((960, 540, 3), (40, 120, 60), np.uint8)
    assert defense.attack_icon(img) is None
    img[100:118, 100:118] = (30, 30, 230)        # cham do tron/vuong nho
    assert defense.attack_icon(img) is None
    assert defense.attack_icon("img") is None    # khong phai anh -> khong crash


@pytest.mark.skipif(not os.path.exists(FIX), reason="anh fixture chi co local")
def test_real_attack_screen_detected():
    import cv2
    img = cv2.imread(FIX)
    hit = defense.attack_icon(img)
    assert hit and abs(hit[0] - 434) < 6 and abs(hit[1] - 748) < 6
    assert defense.edge_hit(defense.edge_red(img))   # nguong cu chi ra 49 % / 25 %


def test_run_detected_does_not_recheck(monkeypatch):
    monkeypatch.setattr(defense, "under_attack", lambda ctx: pytest.fail("khong duoc kiem lai"))
    monkeypatch.setattr(defense, "attack_shield", lambda ctx: "peace")
    from bot.modules import warday
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)
    ctx = types.SimpleNamespace(cfg={"defense": {}}, dev=types.SimpleNamespace(idx=1))
    assert defense.run(ctx, detected=True) == "peace"


def test_run_without_detected_still_checks(monkeypatch):
    monkeypatch.setattr(defense, "under_attack", lambda ctx: False)
    ctx = types.SimpleNamespace(cfg={"defense": {}}, dev=types.SimpleNamespace(idx=1))
    assert defense.run(ctx) is None


def _ctx():
    return types.SimpleNamespace(v=types.SimpleNamespace(has=lambda n: True, find=lambda *a, **k: None),
                                 cfg={"defense": {"red_flash": True}}, dev=types.SimpleNamespace(idx=1),
                                 shot=lambda: pytest.fail("khong can chup them"))


def test_icon_plus_red_edge_trusted_in_one_frame(monkeypatch):
    monkeypatch.setattr(defense, "edge_red", lambda img: (0.96, 0.60))
    monkeypatch.setattr(defense, "attack_icon", lambda img: (434, 748, 0.99))
    monkeypatch.setattr(defense, "red_flash", lambda *a: pytest.fail("co icon thi khong can 3 khung"))
    assert defense.under_attack(_ctx(), "img") is True


def test_icon_alone_is_not_attack(monkeypatch):
    # #1 21/11: icon dung yen tren cong trinh nhieu gio, mep khong do
    monkeypatch.setattr(defense, "edge_red", lambda img: (0.01, 0.01))
    monkeypatch.setattr(defense, "attack_icon", lambda img: (437, 680, 0.65))
    assert defense.under_attack(_ctx(), "img") is False


# 04/12 (chu du an: "tan cong chi co 3s de phan ung, he thong phan ung nhu rua"): kiem tren MOI khung chup
def _real_ctx(monkeypatch, hit):
    from bot import ctx as ctxmod
    monkeypatch.setattr(defense, "quick_attack", lambda img: hit)
    dev = types.SimpleNamespace(screencap=lambda: np.zeros((960, 540, 3), np.uint8), idx=3)
    c = ctxmod.Ctx(dev, types.SimpleNamespace(), {"screen": {"width": 540, "height": 960}})
    c.arm_attack_watch(True)
    return c, ctxmod


def test_shot_inside_step_raises_under_attack(monkeypatch):
    c, ctxmod = _real_ctx(monkeypatch, (437, 680, 0.63))
    c.step, c.step_live = "construct", True
    with pytest.raises(ctxmod.UnderAttack):
        c.shot()
    assert c.attack_seen > 0


def test_shot_outside_step_only_marks(monkeypatch):
    c, _ = _real_ctx(monkeypatch, (437, 680, 0.63))
    c.step, c.step_live = "construct", False      # vd follow_guide / observe ngoai khoi buoc
    c.shot()
    assert c.attack_seen > 0


def test_no_interrupt_while_defending_or_quiet(monkeypatch):
    c, _ = _real_ctx(monkeypatch, (437, 680, 0.63))
    c.step_live = True
    c.defending = True
    c.shot()
    c.defending = False
    c.attack_quiet(300)
    c.shot()                                       # vua bat khien xong: mep con nhay -> khong ngat lai


def test_under_attack_exception_not_swallowed_by_modules():
    from bot.ctx import UnderAttack
    assert not issubclass(UnderAttack, Exception)


def test_run_sets_quiet_and_clears_defending(monkeypatch):
    monkeypatch.setattr(defense, "attack_shield", lambda ctx: "shielded")
    from bot.modules import warday
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)
    q = []
    ctx = types.SimpleNamespace(cfg={"defense": {}}, dev=types.SimpleNamespace(idx=3), attack_quiet=q.append)
    assert defense.run(ctx, detected=True) == "shielded"
    assert ctx.defending is False and q == [defense.QUIET_OK_S]
