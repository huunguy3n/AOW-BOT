import json

from bot import intel_watch as W
from bot.intel_pins import Pin


class FakeMem:
    def __init__(self):
        self.snaps, self.changes = [], []

    def query(self, sql, args=()):
        if "FROM intel_snap" in sql:
            idx, now = args
            r = [(a, p, s) for (i, a, p, s) in self.snaps if i == idx and a < now]
            return sorted(r, reverse=True)[:1]
        return []

    def _exec(self, sql, args=()):
        if "INTO intel_change" in sql:
            self.changes.append(args)


def pin(x, y, color="gold"):
    return Pin(x, y, "guns", color, 0.9)


def test_signature_and_compare():
    a = W.signature([pin(100, 200), pin(300, 400, "grey")])
    b = W.signature([pin(102, 201), pin(300, 400, "grey"), pin(50, 60, "purple")])
    changed, added, removed = W.compare(a, b)
    assert changed and added == ["guns-purple@2,2"] and removed == []
    changed, _, removed = W.compare(b, W.signature([pin(102, 201)]))
    assert not changed and removed          # chi mat ghim (da xong / het han) -> khong tinh la lam moi


def test_pair_event_only_after_end():
    m = FakeMem()
    m.snaps.append((1, 100.0, "end", json.dumps(["guns-gold@1,1"])))
    r = W.pair_event(m, 1, 200.0, "start", ["guns-gold@1,1", "crate-blue@5,5"])
    assert r and r[0] is True and len(m.changes) == 1
    m2 = FakeMem()
    m2.snaps.append((1, 100.0, "start", json.dumps([])))
    assert W.pair_event(m2, 1, 200.0, "start", []) is None


def test_analyze_isolates_two_refresh_times():
    # refresh that 02:00 va 14:00 UTC; cac khoang ghe ngau nhien
    import random
    rnd = random.Random(1)
    ev = []
    for day in range(8):
        t = day * 86400 + rnd.randint(0, 3000)
        while t < (day + 1) * 86400 - 4000:
            nxt = t + rnd.randint(1800, 3 * 3600)
            ch = any(t < day * 86400 + h * 3600 <= nxt for h in (2, 14))
            ev.append((t, nxt, ch))
            t = nxt + rnd.randint(600, 1800)
    r = W.analyze(ev, cell_min=10)
    assert r["k"] == 2 and r["conflicts"] == 0
    sol = r["solutions"][0]
    cells = {W.fmt_cell(c0, 10) + "-" + W.fmt_cell(c1 + 1, 10) for c0, c1 in sol}
    lo = [(c0 * 10, (c1 + 1) * 10) for c0, c1 in sol]
    assert any(a <= 120 <= b + 10 for a, b in lo) and any(a <= 840 <= b + 10 for a, b in lo), cells


def test_analyze_no_events():
    assert W.analyze([])["k"] is None


def test_refresh_slots_group_samples():
    """13/12: mau 'Lam moi lan sau' cach nhau vai giay -> 1 moc; moc khac gio -> moc rieng."""
    day = 86400
    got = W.refresh_slots([57599, 57601 + day, 57598 + 2 * day, 14403])
    assert [(t, n) for t, n in got] == [(14403, 1), (57599, 3)]
