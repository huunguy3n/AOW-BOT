"""31/12: kinh nghiem cua agent, nghi ngo so doc sai, tu suy ra loai tai nguyen dang thieu."""
import dataclasses

import pytest

from aowbot.app.config import load_agent_config
from aowbot.application.decide import decide
from aowbot.application.execute import ActionResult, SessionDeps, Status, run_session
from aowbot.application.world_view import build_account_state
from aowbot.domain import belief, shortage
from aowbot.domain.actions import ActionName
from aowbot.domain.events import Event, EventType
from aowbot.domain.experience import Attempt, LearnSettings, chance, evidence
from aowbot.domain.freshness import Fact
from aowbot.domain.marches import MarchObservation
from aowbot.infrastructure.sqlite.agent_store import SqliteAgentStore
from tests.fakes import FakeClock, InMemoryStateSource

NOW = 1_800_000_000.0
H = 3600.0
CFG = load_agent_config({"build": {"max_builders": 1}})
EV = Event(14, EventType.MANUAL, "visit", NOW, "t")
SIG = "1/3 doi ranh"


def state(used=2, total=3):
    src = InMemoryStateSource()
    src.facts[14, "hq_level"], src.facts[14, "march_total"] = Fact(25, "t", NOW, 0.8), Fact(total, "t", NOW, 0.8)
    src.march_obs[14] = MarchObservation(total, used, NOW, [])
    return build_account_state(14, src, FakeClock(NOW), CFG.world)


def fails(n, sig=SIG, age=H):
    return [Attempt(NOW - age, False, sig)] * n


def option(d, name="dispatch_gather"):
    return next(o for o in d.options if o.action == name)


# ---------------------------------------------------------------- kinh nghiem
def test_no_history_keeps_the_old_score():
    a, b = decide(EV, state(), CFG.decide), decide(EV, state(), dataclasses.replace(CFG.decide, learn=None))
    assert a.action is b.action is ActionName.DISPATCH_GATHER and option(a).score == option(b).score


def test_repeated_failure_stops_the_retry_and_says_why():
    d = decide(EV, state(), CFG.decide, history={ActionName.DISPATCH_GATHER: fails(8)})
    assert d.action is None and "khong dang lam" in option(d).policy and "0/8" in d.why


def test_new_situation_or_old_evidence_is_tried_again():
    for h in (fails(8, sig="3/3 doi ranh"), fails(8, age=60 * H)):
        assert decide(EV, state(), CFG.decide, history={ActionName.DISPATCH_GATHER: h}).action \
            is ActionName.DISPATCH_GATHER


def test_success_restores_confidence():
    s = LearnSettings()
    low = chance(fails(6), NOW, SIG, s).p
    assert chance([*fails(6), Attempt(NOW, True, SIG)], NOW, SIG, s).p > low


@pytest.mark.parametrize("outcome, got", [
    ("ok: gui 1 doi: 0 -> 1/3", True), ("unverified: x", True), ("failed: khong gui duoc doi nao", False),
    ("failed: buoc train vua chay trong luot ghe nay", None), ("failed: buoc gather dang tat", None),
    ("failed: giu tai nguyen cho nha chinh", None), ("ok: hanh quan da day 2/2 - khong gui", None), (None, None)])
def test_only_real_tries_count(outcome, got):
    assert evidence(outcome) is got


def test_session_learns_from_what_the_store_recorded(tmp_path):
    store, tries = SqliteAgentStore(tmp_path / "m.db"), []

    class Runner:
        def run(self, action):
            tries.append(action)
            return ActionResult(Status.FAILED, "khong gui duoc doi nao")

    def visit():
        tries.clear()
        run_session(EV, SessionDeps(state, Runner(), store, CFG.decide,
                                    history=lambda: store.attempts(14, NOW - CFG.learn_window_s)))
        return tries.count(ActionName.DISPATCH_GATHER)

    runs = [visit() for _ in range(4)]
    assert runs[0] > 0 and runs[-1] == 0
    assert store.attempts(14, 0)[ActionName.DISPATCH_GATHER][0].sig == SIG
    assert not store.attempts(13, 0)              # kinh nghiem rieng tung tai khoan


def test_learn_config_is_checked_and_can_be_switched_off():
    assert load_agent_config({"agent": {"learn": {"enabled": False}}}).decide.learn is None
    with pytest.raises(ValueError):
        load_agent_config({"agent": {"learn": {"nua_doi": 1}}})


# ---------------------------------------------------------------- nghi ngo so doc
@pytest.mark.parametrize("key, new, prev, got", [
    ("metal", 277, 277_200_000, 277_000_000), ("metal", 28, 27_400_000, 28_000_000), ("metal", 5, 4_900_000, 5_000_000),
    ("gems", 46_863, 468_631, 468_631),
    ("food", 311, 1_300_000, 311),            # tieu that: khong co dau vet doc sai
    ("metal", 394, 394_000, 394),             # duoi 1 trieu khong phan biet duoc -> tin so doc
    ("gems", 4, 3374, 4), ("metal", None, 5_000_000, None), ("metal", 0, 5_000_000, 0)])
def test_only_reading_errors_are_repaired(key, new, prev, got):
    assert belief.reconcile({key: new}, {key: prev})[0][key] == got


def test_same_low_gems_twice_is_believed():
    out, doubt, notes = belief.reconcile({"gems": 11_490}, {"gems": 114_716})
    assert out["gems"] == 114_716 and notes
    assert belief.reconcile({"gems": 11_490}, out, doubt)[0]["gems"] == 11_490


# ---------------------------------------------------------------- suy ra loai dang thieu
RICH_METAL = {"metal": 25_100_000, "food": 755}


def test_empty_food_next_to_full_metal_is_the_bottleneck():
    s = shortage.infer(RICH_METAL, {}, ["huan luyen"], ["metal", "food", "alloy"])
    assert s.kind == "food" and "huan luyen" in s.why


def test_food_already_on_the_way_is_counted():
    m = [{"type": "food", "amount": 320_000}, {"state": "marching"}, {"type": "metal", "amount": 800_000}]
    assert shortage.incoming(m) == {"food": 320_000, "metal": 800_000}
    assert shortage.infer(RICH_METAL, shortage.incoming(m), [], ["metal", "food"]) is None
    assert shortage.infer(RICH_METAL, shortage.incoming(m), ["huan luyen"], ["metal", "food"]).kind == "food"


def test_no_guess_without_reason():
    both = ["metal", "food"]
    assert shortage.infer({"metal": 7_800_000, "food": 15_100_000}, {}, ["x"], both) is None
    assert shortage.infer({"metal": 5_000, "food": 9_000}, {}, [], both) is None       # ca hai deu can
    assert shortage.infer({"metal": None, "food": 9_000}, {}, [], both) is None
    assert shortage.infer(None, {}, [], both) is None
    assert shortage.infer(RICH_METAL, {}, [], ["alloy", "metal"]) is None              # chu du an khong cho di loai nay
