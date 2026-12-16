"""Chu du an 2026-11-29: #1 co legion_levels -> tri nho quyet dinh cap Co giap; nha chinh 30 -> khong mo rong lanh tho."""
import time

from bot.modules import expand, rebels

LL = {"rebels": {"levels": [35, 30, 25, 20, 15, 10, 5, 1], "legion_levels": {"1": 30, "2": 25, "3": 25, "4": 25, "5": 25}}}


def test_ladder_ignores_old_prediction_fails_with_legion_levels():
    now = time.time()
    rec = {"best": 20, "fail": {"30": now - 600, "25": now - 600}}
    old = {**LL["rebels"], "pick_tab": True}       # luat cu (chon tab theo legion_levels)
    assert rebels.ladder_levels(old, rec, 12, 4, now) == [30, 25, 20, 15]
    # 16/12 mac dinh: khong chon tab -> cap vua khong du luc chien (fail) bi bo, xuong cap thap hon
    assert rebels.ladder_levels(LL["rebels"], rec, 12, 4, now) == [20, 15, 10, 5]


def test_ladder_without_legion_levels_still_skips_fails():
    now = time.time()
    rc = {"levels": [35, 30, 25, 20]}
    assert rebels.ladder_levels(rc, {"fail": {"30": now - 600}}, 12, 4, now) == [35, 25, 20]


def test_target_ok_memory_mode():
    now = time.time()
    rec = {"best": 20, "fail": {"25": now - 60}, "lvmax": 30}
    assert rebels.target_ok(rec, 25, 12, now) and rebels.target_ok(rec, 30, 12, now)
    assert not rebels.target_ok(rec, 35, 12, now)
    assert "legion_levels" in rebels.target_why(rec, 35, 12, now=now)


def test_target_ok_legacy_unchanged():
    now = time.time()
    assert not rebels.target_ok({"best": 20, "fail": {}}, 25, 12, now)       # > best + 1
    assert not rebels.target_ok({"best": 0, "fail": {"10": now}}, 10, 12, now)


def test_legions_for_weakest_enough():
    assert rebels.legions_for(LL["rebels"], 30) == ["1"]
    assert rebels.legions_for(LL["rebels"], 25)[0] == "2"


def test_expand_hq_done():
    assert expand.hq_done(30, 30) and expand.hq_done("30", 30)
    assert not expand.hq_done(29, 30) and not expand.hq_done(None, 30)


def test_busy_legion_tries_next(monkeypatch):
    """Thu that #1 29/11: quan doan 2 dang thu thap -> Xuat chinh khong roi man -> thu quan doan khac."""
    monkeypatch.setattr(rebels, "pred_win", lambda img: True)      # 08/12: du bao thang -> moi toi buoc Xuat chinh
    from types import SimpleNamespace
    taps, seen = [], {"n": 0}
    rc = {"legion_levels": {"1": 30, "2": 25, "3": 25}, "recommend": False, "pick_tab": True}

    def wait_for(name, timeout=0):
        if name == "rebels/legion_title":
            seen["n"] += 1
            return seen["n"] in (1, 2)          # mo man (1), sau Xuat chinh quan doan 2 van o man (2), roi di (3)
        return False
    ctx = SimpleNamespace(tap_tpl=lambda n, **k: taps.append(n) or True, wait_for=wait_for,
                          find=lambda n, **k: n == "common/btn_to_city", shot=lambda: None,
                          tap=lambda x, y, wait=0: taps.append((x, y)),
                          save_debug=lambda *a: None, back_out=lambda n=1: None, ensure_world=lambda: None,
                          march_sent=lambda: None, mem=None, dev=SimpleNamespace(idx=1), cfg={})
    monkeypatch.setattr(rebels, "rally_started", lambda ctx: True)
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: False)
    rec = {"lvmax": 30}
    assert rebels.launch_rally(ctx, rc, rec, 25) == 1
    assert taps.count("rebels/btn_march_out") == 2 and rec["legion"] == "3"


def test_all_legions_busy_returns_zero(monkeypatch):
    monkeypatch.setattr(rebels, "pred_win", lambda img: True)      # 08/12: du bao thang -> moi toi buoc Xuat chinh
    from types import SimpleNamespace
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: False)
    rc = {"legion_levels": {"1": 30, "2": 25}, "recommend": False}
    ctx = SimpleNamespace(tap_tpl=lambda n, **k: True, wait_for=lambda n, timeout=0: n == "rebels/legion_title",
                          find=lambda *a, **k: None, shot=lambda: None, tap=lambda *a, **k: None, save_debug=lambda *a: None,
                          back_out=lambda n=1: None, ensure_world=lambda: None, march_sent=lambda: None,
                          mem=None, dev=SimpleNamespace(idx=1), cfg={})
    assert rebels.launch_rally(ctx, rc, {"lvmax": 30}, 25) == 0


def test_march_out_stamina_uses_potion_then_sends(monkeypatch):
    from types import SimpleNamespace
    from bot.modules import notify
    st = {"panel": [True, False], "used": 0}
    def find(n, **k):
        if n == "intel/potion_title":
            return st["panel"].pop(0) if st["panel"] else False
        return n == "common/btn_to_city"
    monkeypatch.setattr(notify, "use_potion10", lambda ctx: st.__setitem__("used", st["used"] + 1) or st["used"] <= 1)
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: False)
    ctx = SimpleNamespace(cfg={}, tap_tpl=lambda n, **k: True, find=find, dismiss_reward=lambda: None, shot=lambda: None,
                          tap_first=lambda *a, **k: None, POPUP_CLOSERS=[], wait_for=lambda n, timeout=0: False)
    assert rebels.march_out(ctx, {}, 25) == "sent" and st["used"] >= 1


def test_march_out_no_potion_gives_stamina():
    from types import SimpleNamespace
    ctx = SimpleNamespace(cfg={}, tap_tpl=lambda n, **k: True, find=lambda n, **k: n == "intel/potion_title",
                          dismiss_reward=lambda: None, tap_first=lambda *a, **k: None, POPUP_CLOSERS=[],
                          wait_for=lambda n, timeout=0: False)
    assert rebels.march_out(ctx, {"use_potions": False}, 25) == "stamina"


def test_weak_dialog_text_ocr_variants():
    t = "lyc chien kheng du, hay tang cap tudng va ky nang mue6n mien cueng khieu chien khong?"
    assert rebels.weak_dialog_text(t)
    assert not rebels.weak_dialog_text("Khieu chien")
    assert not rebels.weak_dialog_text("Thuoc The Luc")


def test_all_legions_weak_tries_lower_level(monkeypatch):
    monkeypatch.setattr(rebels, "pred_win", lambda img: True)      # 08/12: du bao thang -> moi toi buoc Xuat chinh
    from types import SimpleNamespace
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: True)
    rc = {"legion_levels": {"1": 30, "2": 25}, "recommend": False}
    ctx = SimpleNamespace(tap_tpl=lambda n, **k: True, wait_for=lambda n, timeout=0: n == "rebels/legion_title",
                          find=lambda *a, **k: None, shot=lambda: None, tap=lambda *a, **k: None,
                          save_debug=lambda *a: None, back_out=lambda n=1: None, ensure_world=lambda: None,
                          march_sent=lambda: None, mem=None, dev=SimpleNamespace(idx=1), cfg={})
    assert rebels.launch_rally(ctx, rc, {"lvmax": 30}, 25) == -1


def _plain_ctx(taps):
    from types import SimpleNamespace
    return SimpleNamespace(tap_tpl=lambda n, **k: taps.append(n) or True, wait_for=lambda n, timeout=0: n == "rebels/legion_title" and not taps.count("rebels/btn_march_out"),
                           find=lambda n, **k: n == "common/btn_to_city", shot=lambda: None,
                           tap=lambda x, y, wait=0: taps.append((x, y)),
                           save_debug=lambda *a: None, back_out=lambda n=1: None, ensure_world=lambda: None,
                           march_sent=lambda: None, mem=None, dev=SimpleNamespace(idx=1), cfg={})


def test_plain_rally_no_tab_no_recommend(monkeypatch):
    """16/12 (chu du an): tap ket khong chon tab, khong bam de xuat - Xuat chinh ngay."""
    taps = []
    monkeypatch.setattr(rebels, "rally_started", lambda ctx: True)
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: False)
    rc = {"legion_levels": {"1": 30, "2": 25}}
    assert rebels.launch_rally(_plain_ctx(taps), rc, {}, 25) == 1
    assert "gather/btn_recommended" not in taps and not any(isinstance(t, tuple) for t in taps)


def test_plain_rally_weak_lowers_level(monkeypatch):
    """Game bao khong du luc chien -> Huy, nho cap nay -> -1 (thang cap thu cap thap hon)."""
    taps = []
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: True)
    rec = {}
    assert rebels.launch_rally(_plain_ctx(taps), {}, rec, 30) == -1
    assert "30" in rec["fail"] and rebels.WEAK_CANCEL in taps
