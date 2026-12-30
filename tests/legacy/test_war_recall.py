"""26/12 (chu du an): linh o mo sau 0h UTC ngay chien tranh se bi tan cong -> khong gui doi ve muon, goi doi dang o mo ve."""
import calendar
import types

from bot import scheduler
from bot import war_recall as R
from bot.memory import Memory

DAY = calendar.timegm((2026, 12, 26, 0, 0, 0))
CFG = {"warday": {"every_weeks": 2, "anchor": "2026-12-12", "weekdays": [5], "lead_h": 2, "recall_margin_min": 5}}


def test_deadlines(tmp_path):
    m = Memory(str(tmp_path / "m.db"))
    assert R.deadline(m, 1, CFG, DAY - 3600) == DAY - 300
    assert R.deadline(m, 1, CFG, DAY - 3 * 3600) is None            # cua so chua mo
    assert R.next_deadline(m, 1, CFG, DAY - 5 * 3600) == DAY - 300   # nhung da chan gui doi ve muon
    assert R.next_deadline(m, 1, CFG, DAY - 13 * 3600) is None
    assert R.next_deadline(m, 1, CFG, DAY + 7 * 86400 - 3600) is None   # tuan khong co chien tranh


def test_too_long():
    dead = DAY - 300
    assert not R.too_long(3, DAY - 4 * 3600, dead)
    assert R.too_long(8, DAY - 4 * 3600, dead) and R.too_long(4, DAY - 2.5 * 3600, dead)
    assert not R.too_long(8, DAY, None)


def test_late_rows_real_i1():
    """#1 26/12 06:19: 3 doi, dong 1 con 2779 s, dong 2 con 7006 s -> goi ve; dong dang tro ve khong dung."""
    now, dead = DAY - 2460, DAY - 300
    rows = [{"state": "gathering", "remaining": 2779}, {"state": "gathering", "remaining": 7006},
            {"state": "returning", "remaining": 400}, {"state": "gathering", "remaining": 600}]
    assert R.late_rows(rows, [493, 427], now, dead) == [0, 1]
    assert R.late_rows([{"state": "gathering", "remaining": None}], [], now, dead) == [0]


def test_scheduler_visits_late_marches(tmp_path):
    m, now = Memory(str(tmp_path / "m.db")), DAY - 3600
    plan = lambda: scheduler.plan_step(m, 1, "gather", scheduler.sched_cfg(CFG), now, {}, CFG)   # noqa: E731
    assert not plan().ready
    m.log_observation(1, 1, {"march_used": 1, "march_total": 2, "marches": [
        {"state": "gathering", "type": "alloy", "return_at": DAY + 1800}]})
    assert plan().ready
    m.set_fact(1, R.AT_FACT, now - 60)
    assert not plan().ready and plan().at == now - 60 + R.RETRY_S


def test_run_taps_only_late_row(monkeypatch, tmp_path):
    m, taps = Memory(str(tmp_path / "m.db")), []
    seq = iter([[{"state": "gathering", "remaining": 9000}], [{"state": "returning", "remaining": 300}]])
    ctx = types.SimpleNamespace(
        cfg=CFG, mem=m, store=None, dev=types.SimpleNamespace(idx=1, tap=lambda x, y: taps.append((x, y))),
        ensure_world=lambda: None, ensure_city=lambda: None, read_marches=lambda: (1, 5), shot=lambda: None,
        v=types.SimpleNamespace(find=lambda i, t: (270, 582, 1.0)), tap=lambda x, y, **k: taps.append((x, y)))
    monkeypatch.setattr(R.ocr, "marches", lambda img, n: next(seq))
    monkeypatch.setattr(R.ocr, "text", lambda *a, **k: "Xac nhan muon quan doi quay ve?")
    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    monkeypatch.setattr(R.time, "time", lambda: DAY - 3600)
    assert R.run(ctx) == 1 and taps == [(173, 187), (270, 582)]
    assert R.run(ctx, now=DAY - 10 * 3600) == 0
