"""19/12 (chu du an: "cach doc thoi gian thu mo van dang sai"): doi dang thu thap phai gan voi lan gui THAT cua no."""
from aowbot.domain.marches import link_dispatches
from bot import ocr

H = 3600.0
NOW = 100 * H


def d(t, travel=400, tab="1", level=3):
    return {"t": t, "travel": travel, "type": "metal", "level": level, "tab": tab}


def got(rows, disp, prev=(), now=NOW):
    return [h and (h[0]["t"], h[1]) for h in link_dispatches(rows, disp, prev, now)]


def test_gathering_uses_newest_not_oldest():
    """#4 23:31: gui 23:10 nhung truoc day gan lan gui 17:38."""
    disp = [d(NOW - 6 * H), d(NOW - 1200)]
    assert got([{"state": "gathering", "gather_done": NOW + 2700}], disp) == [(NOW - 1200, True)]


def test_one_active_dispatch_per_tab():
    disp = [d(NOW - 2 * H, tab="1"), d(NOW - 3 * H, tab="2"), d(NOW - 4 * H, tab="1")]
    rows = [{"state": "gathering", "gather_done": NOW + 60 * k} for k in (1, 2, 3)]
    assert got(rows, disp) == [(NOW - 3 * H, False), (NOW - 2 * H, False), None]


def test_marching_must_match_arrival():
    """Dong 'tap ket' / doc sai khong duoc muon lan gui cua doi thu thap."""
    assert got([{"state": "marching", "arrive_at": NOW + 205}], [d(NOW - 200)]) == [(NOW - 200, True)]
    assert got([{"state": "marching", "arrive_at": NOW + 2 * H}], [d(NOW - 200)]) == [None]


def test_link_kept_between_observations():
    prev = [{"link": "sure", "depart_at": NOW - 2 * H, "gather_done": NOW + 900, "return_at": NOW + 1300}]
    disp = [d(NOW - 2 * H, tab="1"), d(NOW - H, tab="2")]
    rows = [{"state": "gathering", "gather_done": NOW + 1500}, {"state": "gathering", "gather_done": NOW + 903}]
    assert got(rows, disp, prev) == [(NOW - H, True), (NOW - 2 * H, True)]
    assert got([{"state": "returning", "return_at": NOW + 1290}], disp, prev) == [(NOW - 2 * H, True)]


def test_old_links_without_mark_are_ignored():
    prev = [{"depart_at": NOW - 6 * H, "gather_done": NOW + 900}]       # state.json truoc khi sua
    disp = [d(NOW - 6 * H, tab="2"), d(NOW - 1200)]
    assert got([{"state": "gathering", "gather_done": NOW + 900}], disp, prev) == [(NOW - 1200, True)]


def test_tens_of_hours_misread():
    assert ocr.fix_tens_hour(108130) == 130 and ocr.fix_tens_hour(75937) == 3937          # "30:02:10", "21:05:37"
    assert ocr.fix_tens_hour(3590) == 3590 and ocr.fix_tens_hour(None) is None


def test_read_timer_both_rois_wrong(monkeypatch):
    monkeypatch.setattr(ocr, "vote_clock", lambda read, *a, **k: 108130)
    assert ocr.read_timer(None, 0) == 130
