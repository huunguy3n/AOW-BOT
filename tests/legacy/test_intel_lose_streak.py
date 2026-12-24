"""Chu du an 2026-11-29: "Tinh bao lam hay bi bo" - thua 1 tran la bo ca lop ghim (#0 bo guns-green, guns-purple,
crate-blue). Nay: chi bo khi thua LIEN TIEP 3 lan; het quan doan -> tiep te truoc, roi tran chien dich."""
import types

from bot import intel_rules as IR
from bot.modules import notify


def _ctx():
    return types.SimpleNamespace(cfg={"notify": {}}, dev=types.SimpleNamespace(idx=0))


def test_ba_lan_thua_lien_tiep_moi_bo_lop():
    c = _ctx()
    notify.note_fight(c, "lose", "crate-purple")
    notify.note_fight(c, "lose", "crate-purple")
    assert notify.blocked_classes(c) == {}
    notify.note_fight(c, "lose", "crate-purple")
    assert list(notify.blocked_classes(c)) == ["crate-purple"]


def test_thang_dat_lai_chuoi_thua():
    c = _ctx()
    notify.note_fight(c, "lose", "crate-blue")
    notify.note_fight(c, "lose", "crate-blue")
    notify.note_fight(c, "win", "crate-blue")
    notify.note_fight(c, "lose", "crate-blue")
    assert notify.blocked_classes(c) == {}


def test_ban_ghi_cu_khong_co_n_khong_con_chan():
    assert not IR.lose_blocked({"power": 1, "at": 0}, 3)
    assert IR.lose_blocked({"power": 1, "at": 0}, 1)


def test_het_quan_tiep_te_truoc_chien_dich():
    order = sorted(["guns-green", None, "crate-blue", "guns-purple", "crate-gold"], key=IR.no_legion_rank)
    assert order[:2] == ["crate-blue", "crate-gold"] and order[2:4] == ["guns-green", "guns-purple"]


def test_retry_khong_phai_ghim_chet():
    assert IR.RETRY in IR.SKIP and not IR.dead_pin(IR.RETRY)
