"""12/12: Hiep uoc dang chuan bi (1h) -> chi khien 1h; het Hiep uoc moi khien 12h."""
from aowbot.domain import warday as W

C = {**W.DEFAULTS} if hasattr(W, "DEFAULTS") else {}


def _plan(now, peace_at):
    day = 1_000_000.0
    days = [day]
    return W.shield_plan(now, days, None, C or None, peace_at), day


def test_prep_shield_during_peace_prep():
    day = 1_000_000.0
    now = day + 3600
    p = W.shield_plan(now, [day], None, None, now - 1200)      # Hiep uoc bat 20 phut truoc, con 40 phut chuan bi
    assert p.action == "prep_shield" and 2300 < p.need_s < 2500


def test_after_prep_off_goes_back_to_normal_shield():
    day = 1_000_000.0
    now = day + 3 * 3600
    p = W.shield_plan(now, [day], None, None, now - 2 * 3600)  # chuan bi da xong ma man hinh 'off'
    assert p.action != "prep_shield"
