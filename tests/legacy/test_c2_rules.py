"""C2 luat R1-R6 (docs/strategy/c2-ban-do-logic.md, chu du an duyet 02/12/2026)."""
import time
import types

import numpy as np

from aowbot.domain import blockers
from bot import hang, screens
from bot.modules import daily, play, quests, rebels

NOW = 1_800_000_000.0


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
    # 25/12: tai khoan da tung mo duoc Loi choi -> khong bao gio bi khoa
    assert not play.locked_skip({"hq": 30, "at": NOW - 60, "n": 2}, 30, now=NOW, opened=True)


def test_play_hand_recent():
    class Ctx:
        human_pause = hang.HumanPause()

    assert not play.hand_recent(Ctx(), now=NOW)
    Ctx.human_pause.note(NOW - 2)
    assert play.hand_recent(Ctx(), now=NOW)
    assert not play.hand_recent(Ctx(), now=NOW + 120)


def _rally_ctx():
    calls = []
    ctx = types.SimpleNamespace(
        tap_tpl=lambda name, **k: True, wait_for=lambda name, **k: name == "rebels/legion_title",
        find=lambda name, **k: None, tap=lambda *a, **k: calls.append(("tap", a)),
        shot=lambda: np.zeros((960, 540, 3), np.uint8), back_out=lambda *a: calls.append("back"),
        ensure_world=lambda: None, save_debug=calls.append, close_popups=lambda *a: None, mem=None,
        dev=types.SimpleNamespace(idx=0))
    return ctx, calls


def test_farm_rally_marches_without_power_check(monkeypatch):
    """08/12 (thay R3): man tap ket khong co du bao -> toi uu roi Xuat chinh, khong so luc chien."""
    ctx, _ = _rally_ctx()
    monkeypatch.setattr(rebels, "recommend", lambda c: True)
    monkeypatch.setattr(rebels, "march_out", lambda c, rc, lv: "sent")
    sent = []
    monkeypatch.setattr(rebels, "_rally_sent", lambda c, rec, lv, legion, pw, record: sent.append(lv) or 1)
    assert rebels.launch_rally(ctx, {}, {"fail": {}}, 20, "22280000") == 1 and sent == [20]


def test_r3_game_weak_dialog_counts_as_loss(monkeypatch):
    ctx, _ = _rally_ctx()
    monkeypatch.setattr(rebels, "recommend", lambda c: True)
    monkeypatch.setattr(rebels, "march_out", lambda c, rc, lv: "weak")
    rec = {"fail": {}}
    assert rebels.launch_rally(ctx, {}, rec, 1, "230000") == -1 and "1" in rec["fail"]
