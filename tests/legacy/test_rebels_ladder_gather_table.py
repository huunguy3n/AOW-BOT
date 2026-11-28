"""Chu du an 2026-11-28:
- 5 luot/ngay TAP KET PHAN QUAN CO GIAP; #1 log khong co (dem nham "Gui Qua Thuong" = moi phan quan). Thang cap
  rb35 -> 30 -> 25 ... -> 1; #1: quan doan 1 thang rb30, 2-5 thang rb25, khong bam "Doi hinh de xuat".
- Thu thap: tru luong mo CO DINH theo bang, chi ghi nhan tai trong quan doan -> bat dau tu cap vua tai trong."""
import time

import yaml

from bot import gather_rules as G
from bot import scheduler
from bot.modules import rebels as R

I1 = {"legion_levels": {"1": 30, "2": 25, "3": 25, "4": 25, "5": 25}, "recommend": False}


def test_ladder_from_top_skips_recent_fail_and_caps_by_legions():
    now = 1_000_000.0
    assert R.ladder_levels({}, {}, now=now) == [35, 30, 25, 20]
    rec = {"fail": {"35": now - 3600, "30": now - 20 * 3600}}
    assert R.ladder_levels({}, rec, now=now)[:2] == [30, 25]       # 35 vua thua (< 12h) bo; 30 thua tu lau -> thu lai
    assert R.ladder_levels(I1, {}, now=now)[0] == 30                # #1: khong thu cao hon quan doan manh nhat


def test_main_account_legion_choice():
    assert R.legions_for(I1, 30) == ["1"]
    assert R.legions_for(I1, 25) == ["2", "3", "4", "5", "1"]           # yeu nhat du truoc
    assert R.legions_for({"legion_levels": {"Odin": 30}}, 30) == ["1"]  # ten cu van nhan
    assert R.legion_no("Hulk") == "5" and R.legion_no(3) == "3" and R.legion_no("x") == "1"
    assert R.legions_for({}, 10) == [None]


def test_daily_count_ignores_alliance_gift_proxy():
    class M:
        def query(self, sql, args=()):
            if "FROM runs" in sql:
                return [("1",), ("1",)]
            return [("18", time.time())]                          # "Gui Qua Thuong" -> 18 phan quan (moi loai)
    assert scheduler.rebels_done_today(M(), 1) == 2


def test_gather_table_matches_owner_and_best_level():
    caps = yaml.safe_load(open("config.yaml", encoding="utf-8"))["gather"]["mine_caps"]
    assert caps["alloy"][6] == 65000 and caps["oil"][4] == 140000
    assert caps["metal"] == [40000, 80000, 160000, 320000, 560000, 800000, 1040000, 1320000]
    assert G.best_level(caps, "metal", 600_000, 8, 1) == 5
    assert G.best_level(caps, "alloy", 60_000, 8, 1) == 6
    assert G.best_level(caps, "oil", 150_000, 8, 1) == 5
    assert G.best_level(caps, "food", 30_000, 8, 1) is None          # khong cap nao vua -> bo loai
    assert G.best_level(caps, "alloy", None, 8, 1) == 8              # chua biet tai trong -> do tu tren
