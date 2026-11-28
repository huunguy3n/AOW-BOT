"""Chu du an 2026-11-29 (anh "Chien dich 365 - Kho danh thang loi"): man kho van danh, chi chap nhan thua khi thua
lien tiep 3 lan."""
import types

from bot.modules import campaign


def test_only_win_now():
    cc = {"only_predicted_win": True}
    assert campaign.only_win_now(cc, 0, 3) is False
    assert campaign.only_win_now(cc, 2, 3) is False
    assert campaign.only_win_now(cc, 3, 3) is True
    assert campaign.only_win_now(cc, 0, 0) is True                       # 0 = luat cu
    assert campaign.only_win_now({"only_predicted_win": False}, 5, 3) is False


class Mem:
    def __init__(self, f=None):
        self.f = dict(f or {})

    def fact(self, idx, k):
        return self.f.get(k)

    def set_fact(self, idx, k, v):
        self.f[k] = v

    def query(self, *a):
        return [(1e9 - 60,)]          # buoc vua chay 1 phut truoc (khong kich "lau chua kiem tra")


class Ctx:
    def __init__(self, mem):
        self.cfg = {"campaign": {"max_fights": 5, "hard_retry_losses": 3}}
        self.mem, self.dev = mem, types.SimpleNamespace(idx=1)

    def ensure_city(self):
        pass

    def tap_tpl(self, *a, **k):
        return True

    def wait_for(self, *a, **k):
        return True

    def back_out(self, *a):
        pass


def _run(monkeypatch, mem, results):
    seen = []
    res = iter(results)
    monkeypatch.setattr(campaign, "claim_idle", lambda ctx: False)
    monkeypatch.setattr(campaign, "fight_one", lambda ctx, only_win: seen.append(only_win) or next(res))
    campaign.run(Ctx(mem))
    return seen


def test_thua_chua_du_3_lan_van_danh_khong_cho_luc_chien(monkeypatch):
    mem = Mem({"resources": {"power": 1000}})
    assert _run(monkeypatch, mem, ["lose"]) == [False]
    assert mem.f["campaign_lose_streak"] == 1 and mem.f.get("campaign_need_power") is None
    _run(monkeypatch, mem, ["lose"])
    assert mem.f["campaign_lose_streak"] == 2 and mem.f.get("campaign_need_power") is None


def test_thua_lan_3_thi_cho_luc_chien_va_ve_luat_du_doan(monkeypatch):
    mem = Mem({"resources": {"power": 1000}, "campaign_lose_streak": 2})
    _run(monkeypatch, mem, ["lose"])
    assert mem.f["campaign_lose_streak"] == 3 and mem.f["campaign_need_power"] == 1050
    assert _run(monkeypatch, mem, ["skip"]) == [True]                  # du 3 lan: chi danh khi du doan thang


def test_thang_thi_dat_lai(monkeypatch):
    mem = Mem({"resources": {"power": 1000}, "campaign_lose_streak": 2})
    assert _run(monkeypatch, mem, ["win", "lose"]) == [False, False]
    assert mem.f["campaign_lose_streak"] == 1


def test_stepgate_khong_chan_khi_chua_thua_du(monkeypatch):
    from bot import stepgate
    mem = Mem({"campaign_need_power": 2000, "campaign_lose_streak": 1, "campaign_idle_at": 9e12})
    monkeypatch.setattr(stepgate, "power", lambda m, i: 1000)
    cfg = {"campaign": {"hard_retry_losses": 3}}
    assert stepgate.check(mem, 1, "campaign", cfg, now=1e9).run
    mem.f["campaign_lose_streak"] = 3
    assert not stepgate.check(mem, 1, "campaign", cfg, now=1e9).run
