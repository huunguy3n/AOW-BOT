"""C2 luat R1-R6 (docs/strategy/c2-ban-do-logic.md, chu du an duyet 02/12/2026)."""
import time
import types

import numpy as np

from aowbot.domain import blockers
from bot import screens
from bot.modules import daily, play, quests, rebels

NOW = 1_800_000_000.0


# ---------- R3: may farm xuat chinh theo luc chien de xuat ----------
def test_power_ok_needs_margin_and_numbers():
    assert rebels.power_ok(413_421, 230_000, 0.1)            # #0 Lv.1: 413k >= 230k x 1,1
    assert not rebels.power_ok(240_000, 230_000, 0.1)        # du suc nhung khong du bien
    assert not rebels.power_ok(None, 230_000) and not rebels.power_ok(413_421, None)


def test_ladder_skips_levels_known_too_strong():
    rec = {"pw": {"35": 900_000_000, "30": 200_000_000, "25": 60_000_000, "20": 22_280_000, "1": 230_000},
           "ours": 413_421}
    assert rebels.too_strong(rec, 30) and not rebels.too_strong(rec, 1) and not rebels.too_strong(rec, 15)
    assert rebels.ladder_levels({}, rec, now=NOW) == [15, 10, 5, 1]   # cap chua biet de xuat van thu
    assert rebels.ladder_levels({}, {}, now=NOW) == [35, 30, 25, 20]  # chua co tri nho: nhu cu


# ---------- R4: #1 bo cap khi moi quan doan du cap dang ban / yeu ----------
I1 = {"legion_levels": {"1": 30, "2": 25, "3": 25, "4": 25, "5": 25}}


def test_level_blocked_when_all_candidates_busy():
    rec = {}
    for leg in ("2", "3", "4", "5"):
        rebels.mark_busy(rec, leg, now=NOW - 60)
    assert not rebels.level_blocked(I1, rec, 25, now=NOW)        # quan doan 1 chua biet -> van thu
    rebels.mark_busy(rec, "1", 25, now=NOW - 60)                 # quan doan 1 luc chien khong du cho Lv.25
    assert rebels.level_blocked(I1, rec, 25, now=NOW)
    assert not rebels.level_blocked(I1, rec, 20, now=NOW)        # yeu cho 25 khong co nghia yeu cho 20
    assert not rebels.level_blocked(I1, rec, 25, now=NOW + 31 * 60)   # het 30 phut -> thu lai
    assert not rebels.level_blocked({}, rec, 25, now=NOW)        # may farm khong co bang -> khong ap dung
    assert rebels.ladder_levels(I1, rec, now=NOW) == [30, 20, 15, 10]


def test_mem_keeps_new_fields():
    store = {}
    m = types.SimpleNamespace(fact=lambda i, k: store.get(k), set_fact=lambda i, k, v: store.__setitem__(k, v))
    ctx = types.SimpleNamespace(mem=m, dev=types.SimpleNamespace(idx=0))
    _, rec = rebels._mem(ctx)
    rec["pw"]["5"] = 1000
    rebels.mark_busy(rec, "2", now=NOW)
    rebels._save(ctx, rec)
    _, rec2 = rebels._mem(ctx)
    assert rec2["pw"] == {"5": 1000} and rec2["busy"] == {"2": NOW}


# ---------- R1 / R2: chan dong nhiem vu ----------
def test_new_block_reasons_have_ttl():
    assert blockers.DEFAULT_TTL_S[blockers.BlockReason.HERO] == 12 * 3600
    assert blockers.DEFAULT_TTL_S[blockers.BlockReason.NO_RES] == 6 * 3600
    b = blockers.block("k", blockers.BlockReason.NO_RES, NOW)
    assert blockers.load(blockers.dump({"k": b}), NOW)["k"].reason is blockers.BlockReason.NO_RES


def test_res_gained():
    snap = {"gold": 30_000, "metal": 1_000_000}
    assert not quests.res_gained(snap, {"gold": 33_000, "metal": 1_100_000})
    assert quests.res_gained(snap, {"gold": 36_000, "metal": 900_000})
    assert not quests.res_gained(None, {"gold": 1})
    assert not quests.res_gained({"gold": 0}, {"gold": 0})


class _Store:
    def __init__(self, d):
        self.d = d

    def inst(self, idx):
        return self.d

    def update(self, idx, **kw):
        self.d.update(kw)


def test_release_nores_when_resources_grow():
    keep = blockers.block("a", blockers.BlockReason.NO_RES, NOW)
    other = blockers.block("b", blockers.BlockReason.PREREQ, NOW)
    st = _Store({"resources": {"gold": 50_000}, "quest_nores": {"a": {"gold": 30_000}, "b": {"gold": 1}}})
    ctx = types.SimpleNamespace(store=st, dev=types.SimpleNamespace(idx=1))
    blocks = {"a": keep, "b": other}
    assert quests.release_nores(ctx, blocks, 20) == 1
    assert list(blocks) == ["b"]                                  # chi chan vi thieu tai nguyen duoc mo lai
    assert "a" not in st.d["quest_nores"]


# ---------- R5: ruong moc da nhan trong ngay ----------
def test_day_key_uses_reset_hour():
    t = time.mktime((2026, 12, 2, 0, 30, 0, 0, 0, 0)) - time.timezone   # 00:30 UTC
    assert daily.day_key(t, 0) == "2026-12-02"
    assert daily.day_key(t, 1) == "2026-12-01"
    assert daily.done_today({"day": "2026-12-02", "done": [10, 30]}, "2026-12-02") == {10, 30}
    assert daily.done_today({"day": "2026-12-01", "done": [10]}, "2026-12-02") == set()


def test_claim_chests_remembers_claimed_and_already_claimed(monkeypatch):
    pts = [(181, 290), (251, 290), (321, 286)]                  # moc 10, 30, 50
    claimable = {321}
    last = {"x": None, "taps": []}
    monkeypatch.setattr(daily, "read_score", lambda img: 55)
    monkeypatch.setattr(daily, "ready_chests", lambda img: list(pts))
    monkeypatch.setattr(screens, "same", lambda a, b: False)
    facts = {}
    mem = types.SimpleNamespace(fact=lambda i, k: facts.get(k), set_fact=lambda i, k, v: facts.__setitem__(k, v))

    def tap(x, y):
        last["x"] = x
        last["taps"].append(x)
        return True
    ctx = types.SimpleNamespace(
        v=types.SimpleNamespace(list=lambda p: [], find_all=lambda img, c: []),
        shot=lambda: np.zeros((960, 540, 3), np.uint8), mem=mem, dev=types.SimpleNamespace(idx=2), cfg={},
        tap_tpl=lambda name, **k: last["x"] in claimable,
        claim_buttons=lambda max_taps=1: 0, dismiss_reward=lambda: None,
        tap_first=lambda *a, **k: None, POPUP_CLOSERS=[])
    assert daily.claim_chests(ctx, by_color=True, tap=tap) == 1
    assert sorted(facts["daily_chests"]["done"]) == [10, 30, 50]
    last["taps"].clear()
    assert daily.claim_chests(ctx, by_color=True, tap=tap) == 0
    assert last["taps"] == []                                   # lan ghe sau cung ngay: khong cham lai


def test_claim_chests_unknown_score_not_remembered(monkeypatch):
    monkeypatch.setattr(daily, "read_score", lambda img: None)
    monkeypatch.setattr(daily, "ready_chests", lambda img: [(181, 290)])
    monkeypatch.setattr(screens, "same", lambda a, b: False)
    facts = {}
    mem = types.SimpleNamespace(fact=lambda i, k: facts.get(k), set_fact=lambda i, k, v: facts.__setitem__(k, v))
    ctx = types.SimpleNamespace(
        v=types.SimpleNamespace(list=lambda p: [], find_all=lambda img, c: []),
        shot=lambda: np.zeros((960, 540, 3), np.uint8), mem=mem, dev=types.SimpleNamespace(idx=2), cfg={},
        tap_tpl=lambda name, **k: False, claim_buttons=lambda max_taps=1: 0, dismiss_reward=lambda: None,
        tap_first=lambda *a, **k: None, POPUP_CLOSERS=[], tap=lambda *a, **k: None)
    daily.claim_chests(ctx, by_color=True)
    assert "daily_chests" not in facts                          # co the chua du diem -> khong nho


# ---------- R6: Loi choi chua mo khoa ----------
def test_play_locked_skip():
    assert not play.locked_skip(None, 9, now=NOW)
    assert not play.locked_skip({"hq": 9, "at": NOW - 60, "n": 1}, 9, now=NOW)       # 1 lan hut: van thu
    assert play.locked_skip({"hq": 9, "at": NOW - 60, "n": 2}, 9, now=NOW)
    assert not play.locked_skip({"hq": 9, "at": NOW - 60, "n": 2}, 10, now=NOW)      # nha chinh len cap -> thu
    assert not play.locked_skip({"hq": 30, "at": NOW - 25 * 3600, "n": 5}, 30, now=NOW)  # #1: toi da 24 h


def _rally_ctx():
    calls = []
    ctx = types.SimpleNamespace(
        tap_tpl=lambda name, **k: True, wait_for=lambda name, **k: name == "rebels/legion_title",
        find=lambda name, **k: None, tap=lambda *a, **k: calls.append(("tap", a)),
        shot=lambda: np.zeros((960, 540, 3), np.uint8), back_out=lambda *a: calls.append("back"),
        ensure_world=lambda: None, save_debug=calls.append, close_popups=lambda *a: None, mem=None,
        dev=types.SimpleNamespace(idx=0))
    return ctx, calls


def test_r3_launch_rally_marches_on_power(monkeypatch):
    ctx, _ = _rally_ctx()
    monkeypatch.setattr(rebels, "recommend", lambda c: True)
    monkeypatch.setattr(rebels, "wait_pred", lambda c, **k: False)
    monkeypatch.setattr(rebels, "legion_power", lambda img: 413_421)
    monkeypatch.setattr(rebels, "march_out", lambda c, rc, lv: "sent")
    sent = []
    monkeypatch.setattr(rebels, "_rally_sent", lambda c, rec, lv, legion, pw, record: sent.append(lv) or 1)
    rec = {"fail": {}}
    assert rebels.launch_rally(ctx, {}, rec, 1, "230000") == 1
    assert sent == [1] and rec["pw"] == {"1": 230000} and rec["ours"] == 413_421


def test_r3_launch_rally_too_weak_or_unreadable(monkeypatch):
    monkeypatch.setattr(rebels, "recommend", lambda c: True)
    monkeypatch.setattr(rebels, "wait_pred", lambda c, **k: False)
    monkeypatch.setattr(rebels, "legion_power", lambda img: 413_421)
    monkeypatch.setattr(rebels, "march_out", lambda *a: (_ for _ in ()).throw(AssertionError("khong duoc xuat chinh")))
    for pw in ("22280000", ""):                                 # qua suc / khong doc duoc de xuat -> khong xuat chinh
        ctx, _ = _rally_ctx()
        rec = {"fail": {}}
        assert rebels.launch_rally(ctx, {}, rec, 20, pw) == -1
        assert "20" in rec["fail"]


def test_r3_game_weak_dialog_counts_as_loss(monkeypatch):
    ctx, _ = _rally_ctx()
    monkeypatch.setattr(rebels, "recommend", lambda c: True)
    monkeypatch.setattr(rebels, "wait_pred", lambda c, **k: False)
    monkeypatch.setattr(rebels, "legion_power", lambda img: 413_421)
    monkeypatch.setattr(rebels, "march_out", lambda c, rc, lv: "weak")
    rec = {"fail": {}}
    assert rebels.launch_rally(ctx, {}, rec, 1, "230000") == -1 and "1" in rec["fail"]
