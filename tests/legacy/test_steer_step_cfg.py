from bot import steer


def test_step_limit_defaults_unchanged():
    assert abs(steer.step_limit(False, 0.45) - 120 * 0.45 * 1.2) < 1e-6
    assert steer.step_limit(True, 0.45) == min(steer.DODGE_STEP, 120 * 0.45 * 2.0)


def test_step_limit_raised_by_opts():
    a = steer.step_limit(False, 0.45, 180, 180, 120)
    b = steer.step_limit(True, 0.45, 180, 180, 120)
    assert a > steer.step_limit(False, 0.45) and b > steer.step_limit(True, 0.45)
    assert a <= 120 and b <= 180


def test_battle_opts_reads_config():
    o = steer.battle_opts({"vx_s": 200, "squad_step": 130, "dodge_step": 190})
    assert (o["vx_s"], o["squad_step"], o["dodge_step"]) == (200.0, 130.0, 190.0)
    d = steer.battle_opts({})
    assert d["vx_s"] == steer.VX_S and d["dodge_step"] == steer.DODGE_STEP
