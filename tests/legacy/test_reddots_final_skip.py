from bot.modules import reddots


def test_rcfg_final_defaults():
    rc = reddots.rcfg({})
    assert rc["final_skip_idle"] is True
    assert rc["final_max_s"] == 60


def test_rcfg_final_skip_off():
    rc = reddots.rcfg({"reddots": {"final_skip_idle": False}})
    assert rc["final_skip_idle"] is False


def test_timeout_skip_roundtrip():
    now = 1000.0
    raw = reddots.skip_add({}, [(100, 200), (300, 400)], {reddots._key((300, 400))}, now, 45)
    assert list(raw) == [reddots._k2s(reddots._key((100, 200)))]
    assert reddots.skip_active(raw, now + 60) == {reddots._key((100, 200))}
    assert reddots.skip_active(raw, now + 45 * 60 + 1) == set()


def test_timeout_skip_drops_expired_and_bad():
    raw = {"1,1": 10.0, "2,2": "x", "3,3": 5000.0}
    out = reddots.skip_add(raw, [], set(), 1000.0, 45)
    assert out == {"3,3": 5000.0}


def test_gather_sent():
    assert reddots.gather_sent({"gather": 2}) is True
    assert reddots.gather_sent({"gather": 0}) is False
    assert reddots.gather_sent({"intel": 1}) is False
    assert reddots.gather_sent(None) is False
