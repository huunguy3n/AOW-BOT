"""C1 (docs/strategy/ml-chinh-xac.md): thanh cong cua BUOC theo muc tieu."""
import threading
import time

import numpy as np

from aowbot.domain import stepgoal as G
from bot import learn, screens
from bot.memory import Memory
from bot.runner import Runner


def test_work_counts_return_values():
    assert G.work(3) == 3
    assert G.work(0) == 0
    assert G.work(None) == 0
    assert G.work(True) == 1
    assert G.work("0") == 0
    assert G.work("5") == 5
    assert G.work('{"welfare_daily": 0, "events": 0}') == 0      # notify: dict toan 0 = khong lam gi
    assert G.work('{"welfare": 2, "hero": 0}') == 2
    assert G.work({"a": 1, "b": {"x": 9}}) == 1
    assert G.work("skip") == 0
    assert G.work("started") == 1


def test_judge_verdicts():
    assert G.judge("rewards", "err", 3, 5) == G.ERR
    assert G.judge("rewards", "stuck", 0, 5) == G.ERR
    assert G.judge("rewards", "ok", 2, 5) == G.OK
    assert G.judge("upgrade", "ok", 0, 4, {"build": 1}) == G.OK          # ret 0 nhung cong trinh bat dau
    assert G.judge("heal", "ok", 0, 0) == G.IDLE                        # khong cham gi = khong co viec
    assert G.judge("daily", "ok", 0, 3) == G.FAIL                       # da mo bang, khong nhan gi
    assert G.judge("shield", "ok", 0, 3) == G.IDLE                      # buoc chi kiem tra
    assert G.judge("shield", "warn", 0, 3, {"shield": 1}) == G.OK


def test_nav_taps_not_attempts():
    for who in ("common/btn_to_city", "common/btn_to_world", "key_back", "ctx.ensure_city", "heal.back_out",
                "runner._fill_builders"):
        assert G.is_nav(who)
    for who in ("daily/open_1", "build/btn_upgrade", "rebels.try_target", None):
        assert not G.is_nav(who)


def test_summarize_success_pct_lowest_first():
    rows = [("a", G.OK), ("a", G.FAIL), ("a", G.IDLE), ("b", G.OK), ("b", G.OK), ("c", G.IDLE), ("_x", G.OK)]
    out = G.summarize(rows)
    assert [r["step"] for r in out] == ["a", "b", "c"]
    assert out[0]["success_pct"] == 50.0 and out[0]["runs"] == 3
    assert out[1]["success_pct"] == 100.0
    assert out[2]["success_pct"] is None


def test_step_success_from_db(tmp_path):
    m = Memory(str(tmp_path / "m.db"))
    t = time.time() - 600
    # buoc cu (khong co verdict): daily mo bang, cham ruong khong nhan duoc -> fail; daily chi mo bang -> idle (C2);
    # heal chi ve thanh pho -> idle; rewards co qua -> ok
    m.log_run(1, 0, "daily", t, 10, "ok", ret=0)
    m.log_run(1, 0, "daily", t + 100, 10, "ok", ret=0, verdict="fail", taps=1)
    m.log_run(1, 0, "heal", t + 20, 10, "ok", ret=0)
    m.log_run(1, 0, "rewards", t + 40, 10, "ok", ret=0)
    m.log_run(1, 0, "upgrade", t + 60, 10, "ok", ret=0, verdict="ok", taps=2, goal={"build": 1})
    m.log_exp([{"inst": 0, "at": t + 1, "kind": "tap", "tpl": "daily/open_1", "changed": 1, "outcome": "changed"},
               {"inst": 0, "at": t + 2, "kind": "tap", "why": "daily.<lambda>", "changed": 1, "outcome": "changed"},
               {"inst": 0, "at": t + 3, "kind": "tap", "tpl": "common/btn_close", "changed": 1, "outcome": "changed"},
               {"inst": 0, "at": t + 101, "kind": "tap", "tpl": "daily/open_1", "changed": 1},
               {"inst": 0, "at": t + 21, "kind": "tap", "tpl": "common/btn_to_city", "changed": 1},
               {"inst": 0, "at": t + 41, "kind": "tap", "tpl": "rewards/x", "changed": 1, "outcome": "reward",
                "scr": "panel"}])
    r = learn.step_success(m)
    by = {x["step"]: x for x in r["steps"]}
    assert by["daily"]["fail"] == 1 and by["daily"]["fail_by"] == [{"who": "daily.<lambda>", "n": 1}]
    assert by["daily"]["idle"] == 1           # luu 'fail' theo luat cu nhung chi mo bang -> cham lai idle
    assert by["heal"]["idle"] == 1
    assert by["rewards"]["ok"] == 1
    assert by["upgrade"]["ok"] == 1
    assert r["labeled_pct"] == round(100 / 6, 1)


class _Mem:
    def query(self, *a, **k):
        return []


def test_label_later_sets_scr_in_background(monkeypatch):
    monkeypatch.setattr(screens, "identify", lambda img, v: ("panel", None))
    L = learn.Learner(_Mem(), {"learn": {"label_per_min": 2}})
    rows = [{"kind": "tap"} for _ in range(3)]
    img = np.zeros((960, 540, 3), np.uint8)
    for r in rows:
        L.label_later(r, img, None)
    L.label_wait(rows, timeout=3)
    assert [r.get("scr") for r in rows] == ["panel", "panel", None]   # tran 2 lan / phut
    assert all("_lab" not in r for r in rows)
    back = {"kind": "back"}
    L.label_later(back, img, None)                                     # phim Back: H2 dung nhan cua goto
    assert "_lab" not in back and back.get("scr") is None
    assert any(t.name == "learn-label" for t in threading.enumerate())


def test_runner_verdict_adds_builds_and_never_raises():
    class C:
        builds_started = 3

        def goal_take(self):
            return {"dot": 0}, 4

    v = Runner._verdict(C(), "upgrade", "ok", 0, 1)
    assert v == {"verdict": "ok", "taps": 4, "goal": {"dot": 0, "build": 2}}
    assert Runner._verdict(object(), "upgrade", "ok", 0, 0) == {}     # ctx gia khong co goal_take -> khong lam hong
