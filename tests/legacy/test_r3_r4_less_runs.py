"""R3 + R4 (chu du an 13/12): bo luot chay rong (nha chinh cho tai nguyen, nhiem vu rong) + gian buoc gia tri thap."""
import types

from aowbot.domain import hqplan as H
from aowbot.domain import stepvalue as SV
from bot import learngap, stepgate
from bot.modules import upgrade

NOW = 1_800_000_000.0


class Mem:
    def __init__(self, runs=()):
        self.f, self.runs = {}, list(runs)      # runs: (step, started, dur, verdict)

    def fact(self, idx, key, default=None):
        v = self.f.get((idx, key))
        return default if v is None else v

    def set_fact(self, idx, key, value):
        self.f[(idx, key)] = value

    def query(self, sql, args=()):
        if "FROM runs" in sql:
            rows = sorted((r for r in self.runs if r[0] == args[1]), key=lambda r: -r[1])
            if "dur, verdict" in sql:
                return [(r[1], r[2], r[3]) for r in rows[: args[2]]]
            return [(r[1],) for r in rows[:1]]
        return []


# ---------- R3: nha chinh cho tai nguyen ----------
def test_wait_resources_blocks_until_wake_or_growth():
    p = H.record(None, "blocked", NOW, res=1000.0)
    assert p.status is H.Status.WAIT_RESOURCES and p.res_mark == 1000.0
    assert H.should_attempt(p, NOW + 600)[0]                         # luat cu (khong gain_pct): van thu
    ok, why = H.should_attempt(p, NOW + 600, 1100.0, 20)
    assert not ok and "thieu tai nguyen" in why
    assert H.should_attempt(p, NOW + 600, 1250.0, 20)[0]             # tai nguyen tang 25 %
    assert H.should_attempt(p, p.wake_at + 1, 1000.0, 20)[0]         # toi gio thuc day
    assert H.HqPlan.from_json(p.to_json()).res_mark == 1000.0


def test_old_plan_json_without_res_mark_loads():
    d = H.record(None, "blocked", NOW).to_json()
    d.pop("res_mark")
    p = H.HqPlan.from_json(d)
    assert p.res_mark == 0.0
    assert not H.should_attempt(p, NOW + 60, 5000.0, 20)[0]          # khong co moc -> chi cho gio thuc day


# ---------- R3: quests vao stepgate, tran rieng, nha chinh doi cap ----------
CFG = {"stepgate": {"steps": ["quests"], "base_min_by_step": {"quests": 30}, "cap_h_by_step": {"quests": 2}}}


def test_quests_backoff_uses_per_step_base_and_cap():
    m = Mem()
    m.set_fact(0, "hq_level", 10)
    assert stepgate.record(m, 0, "quests", "ok", 0, CFG, NOW) == 0          # lan 1 rong: chua gian
    u = stepgate.record(m, 0, "quests", "ok", 0, CFG, NOW)
    assert u == NOW + 30 * 60
    for _ in range(6):
        u = stepgate.record(m, 0, "quests", "ok", 0, CFG, NOW)
    assert u == NOW + 2 * 3600                                               # tran 2 gio
    assert not stepgate.check(m, 0, "quests", CFG, NOW + 60).run
    m.set_fact(0, "hq_level", 11)                                            # nha chinh len cap -> bo gian
    g = stepgate.check(m, 0, "quests", CFG, NOW + 60)
    assert g.run and "doi cap" in g.why


def test_quests_work_clears_backoff():
    m = Mem()
    for _ in range(3):
        stepgate.record(m, 0, "quests", "ok", 0, CFG, NOW)
    stepgate.record(m, 0, "quests", "ok", 2, CFG, NOW)
    assert stepgate.check(m, 0, "quests", CFG, NOW + 60).run


# ---------- R4: gian buoc gia tri thap ----------
def _rows(verdicts, dur=30.0, every=600):
    return [(NOW - 60 - i * every, dur, v) for i, v in enumerate(verdicts)]


def test_learned_gap_skips_low_value_step():
    d = SV.learned_gap(_rows(["idle"] * 8), NOW)
    assert d.skip and d.gap_min == 80
    assert not SV.learned_gap(_rows(["idle"] * 8), NOW + 80 * 60).skip     # qua khoang cach -> chay thu


def test_learned_gap_keeps_step_that_works_or_is_cheap_or_new():
    assert not SV.learned_gap(_rows(["ok"] + ["idle"] * 7), NOW).skip      # lan gan nhat lam duoc
    assert not SV.learned_gap(_rows(["idle"] * 6 + ["ok", "ok"]), NOW).skip  # 2/8 > 15 %
    assert not SV.learned_gap(_rows(["idle"] * 8, dur=3), NOW).skip        # re (< 10 s)
    assert not SV.learned_gap(_rows(["idle"] * 4), NOW).skip               # chua du lich su
    assert not SV.learned_gap(_rows(["idle"] * 8), NOW, {"enabled": False}).skip


def test_learngap_exempt_stepgate_shadow_and_hq_change():
    runs = [("daily", r[0], r[1], r[2]) for r in _rows(["fail"] * 8)] + \
           [("upgrade", r[0], r[1], r[2]) for r in _rows(["fail"] * 8)] + \
           [("quests", r[0], r[1], r[2]) for r in _rows(["idle"] * 8)]
    m = Mem(runs)
    cfg = {"stepgate": {"steps": ["quests"]}, "learned_gap": {}}
    assert learngap.check(m, 0, "daily", cfg, NOW).skip
    assert not learngap.check(m, 0, "upgrade", cfg, NOW).skip        # trigger rieng (tho ranh)
    assert not learngap.check(m, 0, "quests", cfg, NOW).skip         # stepgate quan ly
    assert not learngap.check(m, 0, "daily", {"learned_gap": {"shadow": True}}, NOW).skip
    m.set_fact(0, "hq_level_changed_at", NOW - 120)                  # nha chinh vua len cap
    assert not learngap.check(m, 0, "daily", cfg, NOW).skip


def test_recenter_skipped_when_nothing_moved():
    calls = []
    dev = types.SimpleNamespace(idx=0, act_seq=5)
    ctx = types.SimpleNamespace(cfg={}, dev=dev, mem=None, world_ready=lambda: True,
                                ensure_world=lambda: calls.append("world"), ensure_city=lambda: calls.append("city"))
    assert upgrade.recenter_hq(ctx) and calls == ["world", "city"]
    assert upgrade.recenter_hq(ctx) and calls == ["world", "city"]   # khong cham / keo -> khong ra the gioi lai
    dev.act_seq = 6
    assert upgrade.recenter_hq(ctx) and calls == ["world", "city", "world", "city"]
