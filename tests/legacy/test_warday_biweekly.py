"""Chu du an 05/12/2026: thu 7 05/12 KHONG phai ngay chien tranh (bang 'Dang phoi hop Chien Khu manh nhat'),
thu 7 tuan sau 12/12 moi la. 28/11 da la ngay chien tranh -> SVS 2 tuan 1 lan."""
import calendar

import yaml

from aowbot.domain import warday as W


def _t(y, m, d, h=12):
    return float(calendar.timegm((y, m, d, h, 0, 0)))


C = {**W.DEFAULTS, "every_weeks": 2, "anchor": "2026-12-12"}


def _is_war(now, c=C):
    return W.window_now(c, None, now) is not None


def test_today_not_war_next_saturday_war():
    assert not _is_war(_t(2026, 12, 5))
    assert _is_war(_t(2026, 12, 12))
    assert _is_war(_t(2026, 11, 28))      # 2 tuan truoc anchor
    assert not _is_war(_t(2026, 12, 19))
    assert _is_war(_t(2026, 12, 26))


def test_lead_window_before_next_war():
    assert _is_war(_t(2026, 12, 11, 23))   # lead_h 2 gio truoc 0h UTC thu 7
    assert not _is_war(_t(2026, 12, 4, 23))


def test_no_anchor_or_one_week_keeps_every_saturday():
    assert _is_war(_t(2026, 12, 5), {**W.DEFAULTS})
    assert _is_war(_t(2026, 12, 5), {**W.DEFAULTS, "every_weeks": 2})          # thieu anchor -> giu khien
    assert _is_war(_t(2026, 12, 5), {**W.DEFAULTS, "every_weeks": 1, "anchor": "2026-12-12"})


def test_manual_on_still_wins():
    assert _is_war(_t(2026, 12, 5), {**C, "mode": "on"})


def test_config_biweekly():
    with open("config.yaml", encoding="utf-8") as f:
        c = yaml.safe_load(f)["warday"]
    assert c["every_weeks"] == 2 and str(c["anchor"]) == "2026-12-12"
