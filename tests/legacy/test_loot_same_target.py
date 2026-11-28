"""29/11 #1: xe '(VNA)Skyper1' 161.005.348 bi bo "da bo trong 12h (ho ve manh hon)" vi xe KHAC '(S88)REAPERDAA'
160.511.338 (bo vi chi con 1/2 luot bi cuop) lech 0,3 % luc chien. Hai ten doc duoc -> chi so ten."""
import time

from bot.modules import play

NOW = time.time()


def test_khac_ten_khong_phai_cung_xe():
    rec = {"name": "(S88)REAPERDAA", "power": 160511338}
    assert not play.same_target("(VNA)Skyper1", 161005348, rec, 0.01)
    assert play.same_target("(S88)REAPERDAA", 1, rec, 0.01)


def test_mat_ten_thi_so_luc_chien():
    assert play.same_target("", 161005348, {"name": "(S88)REAPERDAA", "power": 160511338}, 0.01)
    assert play.same_target("(VNA)Skyper1", 161005348, {"name": "", "power": 160511338}, 0.01)
    assert not play.same_target("", 170000000, {"name": "x", "power": 160511338}, 0.01)


def test_skyper1_khong_con_bi_bo():
    lm = {"skip": [{"name": "(S88)REAPERDAA", "power": 160511338, "at": NOW - 3600}],
          "lost": [{"name": "(VNS)Tiger*", "power": 213291348, "at": NOW - 3600}],
          "lose_min": 213291348, "legion": 218965035, "ratio_bad": 0.974, "ratio_ok": 0.2645}
    assert not play._skipped(lm, "(VNA)Skyper1", 161005348, NOW)
    ok, why = play.loot_ok(lm, 161005348, "(VNA)Skyper1", lm["legion"], now=NOW)
    assert ok, why
