"""Cong thuc sat thuong: hai tran that voi nguoi choi (26/12/2026) phai ra dung ben thang va gan dung so linh mat."""
from aowbot.domain import damage as D

ME = dict(tank_atk=532.9, tank_def=404.25, tank_hp=166.65, tank_dmg=66, tank_red=66, car_atk=473.2, car_def=374.35,
          car_hp=134.1, car_dmg=54, car_red=54, inf_atk=494.1, inf_def=377.3, inf_hp=148.9, inf_dmg=58, inf_red=58,
          all_atk=149.27, all_def=162.27, all_hp=135.27)
FOE1 = dict(tank_atk=609.2, tank_def=489.8, tank_hp=160.75, tank_dmg=126, tank_red=126, car_atk=609.2, car_def=486.85,
            car_hp=157.8, car_dmg=114, car_red=114, inf_atk=603.1, inf_def=483.9, inf_hp=157.8, inf_dmg=114,
            inf_red=114, all_atk=166.72, all_def=169.72, all_hp=142.72)
FOE2 = dict(tank_atk=453.5, tank_def=421, tank_hp=73.5, tank_dmg=126, tank_red=126, car_atk=438.5, car_def=421,
            car_hp=58.5, car_dmg=114, car_red=114, inf_atk=393.5, inf_def=381, inf_hp=53.5, inf_dmg=114, inf_red=114,
            all_atk=139.01, all_def=142.01, all_hp=110.71)


def test_two_real_fights():
    a, b, _ = D.simulate([20000] * 3, ME, [30000] * 3, FOE1, skill1=(1, 2.7, 4.92), skill2=(1, 2.2, 3.36))
    assert sum(a) == 0 and abs(90000 - sum(b) - 11066) < 4000          # that: ta mat het, dich mat 11.066
    a, b, _ = D.simulate([30000] * 3, ME, [30000] * 3, FOE2, skill1=(1, 2.32, 3.93), skill2=(1, 1, 2.14))
    assert sum(b) == 0 and abs(90000 - sum(a) - 27123) < 5000          # that: ta mat 27.123, dich mat het


RAID_ME = dict(ME, inf_atk=499.1, inf_def=382.3, all_atk=144.27, all_def=157.27, crit=19.67, crit_res=25.11)
RAID_FOE = dict(tank_atk=524.8, tank_def=415.2, tank_hp=159.2, tank_dmg=54, tank_red=54, car_atk=470.15, car_def=377.3,
                car_hp=134.1, car_dmg=52, car_red=52, inf_atk=513.75, inf_def=401.3, inf_hp=141.5, inf_dmg=54,
                inf_red=54, all_atk=133.72, all_def=153.72, all_hp=116.72, crit=25.11, crit_res=17.58)
_SAME = {"atk": 842.55, "def": 599, "hp": 278.55, "dmg": 150, "red": 150}
SAME = {f"{t}_{s}": v for t in D.TYPES for s, v in _SAME.items()}


def test_two_mine_raids_not_used_for_fitting():
    """Hai bao cao cuop mo chu du an gui 29/12."""
    a, b, _ = D.simulate([111398] * 3, RAID_ME, [110348] * 3, RAID_FOE, skill1=(1, 2.8, 3.94), skill2=(1, 2.51, 3.94))
    assert sum(b) == 0 and abs(334194 - sum(a) - 154510) < 40000       # that: ta mat 154.510, dich mat het
    a, b, n = D.simulate([132200] * 3, dict(SAME, all_atk=193.75, all_def=196.75, all_hp=174.75), [130400] * 3,
                         dict(SAME, all_atk=193.47, all_def=196.47, all_hp=169.47),
                         skill1=(1, 2.88, 4.55), skill2=(1, 2.96, 4.61), rounds=D.MAX_ROUNDS)
    assert n == D.MAX_ROUNDS and sum(a) > sum(b) > 0                   # that: hoa sau 25 luot, ben cong con nhieu hon
    assert abs(396600 - sum(a) - 329865) < 40000 and abs(391200 - sum(b) - 368669) < 55000


def test_base_stats_explain_the_t9_infantry():
    """SocNhim co linh T9 (va mot phan xe T9): tinh theo chi so goc thi gan so that hon."""
    kw = dict(skill1=(1, 2.8, 3.94), skill2=(1, 2.51, 3.94), rounds=D.MAX_ROUNDS)
    real, side = 154510, ([111398] * 3, RAID_ME, [110348] * 3, RAID_FOE)
    old = 334194 - sum(D.simulate(*side, **kw)[0])
    new = 334194 - sum(D.simulate(*side, tiers=((10, 10, 10), (10, 10, 9)), **kw)[0])
    assert abs(new - real) < abs(old - real) and abs(new - real) < 0.15 * real


def test_crit_is_chance_minus_foe_resistance():
    assert round(D.crit_chance(RAID_ME, RAID_FOE), 2) == 2.09 and D.crit_chance(RAID_FOE, RAID_ME) == 0


def test_smallest_stat_is_worth_most():
    g = D.gains(ME)
    assert {g[0][0], g[1][0]} == {"dmg", "red"} and g[-1][0] == "atk"
    assert 19 < D.troop_gain(10) < 20.5
