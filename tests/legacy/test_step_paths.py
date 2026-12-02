"""C2 (docs/strategy/ml-chinh-xac.md): ban do logic tung buoc - cham mo / xem, duong, cho re."""
from aowbot.domain import stepgoal as G
from aowbot.domain import steppath as P


def test_probe_taps_are_not_work():
    for who in ("daily/open_1", "daily/tab_2_main", "play/btn_open", "play/card_mine", "gather/btn_search",
                "gather/btn_search_go", "gather.select_tab", "gather.type_level", "play.open_menu"):
        assert G.is_probe(who) and not G.is_work(who)
    for who in ("quests.run", "btn:nhan", "build/btn_upgrade", "rebels.try_target", "daily/btn_chest_claim",
                "quests.claim_dot_tabs", "rebels/btn_march_out"):
        assert G.is_work(who)
    assert not G.is_work("common/btn_to_city") and not G.is_work(None)


def test_compress_drops_nav_and_repeats():
    assert P.compress(["daily/open_1", "daily/open_1", "common/btn_x", "btn:nhan", None, "btn:nhan"]) == \
        ["daily/open_1", "btn:nhan"]


def test_fork_found_where_fail_runs_split():
    ok = [("ok", ["a", "b", "claim"])] * 6
    fail = [("fail", ["a", "b"])] * 8 + [("fail", ["a", "x"])] * 2
    r = P.analyze(ok + fail + [("idle", ["a"])], min_n=5)
    assert r["n_ok"] == 6 and r["n_fail"] == 10
    top = r["forks"][0]
    assert top["at"] == "b" and top["fail_to"] == P.END and top["fail_n"] == 8
    assert top["ok_to"] == [{"to": "claim", "n": 6}]
    assert r["dead_ends"][0] == {"at": "b", "n": 8}
    assert r["fail_paths"][0] == {"path": "a > b", "n": 8}


def test_loops_counted_once_per_run():
    r = P.analyze([("fail", ["a", "b", "a", "b"])] * 5 + [("ok", ["a", "c"])] * 5, min_n=5)
    f = next(x for x in r["forks"] if x["at"] == "a")
    assert f["fail_to"] == "b" and f["fail_n"] == 5
