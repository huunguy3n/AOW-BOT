from aowbot.domain import gatherrace as D

R = D.Rules()
T0 = 1_799_020_800.0            # 04/01/2027 00:00 UTC, thu 2
DAY = 86400


def test_race_is_monday_of_the_war_week() -> None:
    sat = T0 + 5 * DAY
    assert D.starts([sat], "svs", T0 - 3600) == [T0]
    assert D.current([T0], T0 - 3600, 12 * 3600, R) == T0
    assert D.current([T0], T0 - 13 * 3600, 12 * 3600, R) is None
    assert D.starts([], "weekly", T0 + 60) == [T0, T0 + 7 * DAY]


def test_points_only_count_when_the_legion_leaves_the_mine_after_midnight() -> None:
    trip = D.Trip(10_000, 300)
    now = T0 + R.aim_s - trip.leave
    assert D.judge(now, T0, trip, trip.leave, R).kind is D.Kind.ON_TIME
    # ve nha sau 0h nhung dao xong truoc 0h -> khong duoc
    before = D.judge(T0 - trip.leave - 60, T0, trip, trip.leave, R)
    assert T0 - trip.leave - 60 + trip.total > T0 and before.kind is D.Kind.EARLY
    assert before.wait == R.aim_s + 60
    assert D.judge(now + 900, T0, trip, trip.leave, R).kind is D.Kind.LATE


def test_unsure_speed_waits_longer_and_is_then_accepted() -> None:
    trip = D.Trip(12_000, 300, 2_400)
    v = D.judge(T0 - trip.leave, T0, trip, trip.leave, R)
    assert v.kind is D.Kind.EARLY and v.wait == R.aim_s + 2_400
    assert D.judge(T0 - trip.leave + v.wait, T0, trip, trip.leave, R).kind is D.Kind.ON_TIME


def test_arrange_prefers_on_time_then_waits_before_going_late() -> None:
    big, mid, small = ("metal", 8), ("metal", 5), ("metal", 1)
    opts = [(big, D.Trip(12_000, 300)), (mid, D.Trip(5_000, 300)), (small, D.Trip(600, 100))]
    assert D.arrange(opts, T0 - 12_000, T0, R)[0] == [big]
    assert D.arrange(opts, T0 - 5_000, T0, R)[0] == [mid]
    order, at = D.arrange(opts, T0 - 13_000, T0, R)
    assert order == [] and at == T0 + R.aim_s - 12_300
    assert D.arrange(opts, T0 - 9 * 3600, T0, R)[0] == [big, mid, small]
    assert D.arrange(opts[:1], T0 - 3_600, T0, R) == ([big], None)      # chi con cach xong muon: van du diem


def test_points_are_load_so_same_level_is_worth_the_same() -> None:
    assert D.points("metal", 1_320_000) == D.points("alloy", 82_500) == D.points("oil", 330_000) == 1_320_000


def test_best_order_prefers_points_per_hour_and_fills_the_end_of_the_day() -> None:
    metal, alloy, small = ("metal", 8), ("alloy", 8), ("metal", 5)
    opts = [(alloy, D.Trip(16_000, 300), 1_320_000.0), (metal, D.Trip(12_500, 300), 1_320_000.0),
            (small, D.Trip(5_300, 300), 560_000.0)]
    assert D.best_order(opts, DAY, 600)[0] == metal
    assert D.best_order(opts, 2 * 3600, 600)[0] == small       # chi con 2 gio: mo nho moi ve kip
    assert D.best_order(opts, 600, 600)[0] == small            # khong gi ve kip -> van co thu tu
    assert D.best_order([], DAY, 600) == []


def test_missing_big_mine_still_sets_the_deadline_for_filler_trips() -> None:
    small = [(("metal", 1), D.Trip(1_800, 300))]
    now = T0 - 14_000
    assert D.arrange(small, now, T0, R)[0] == [("metal", 1)]
    assert D.arrange(small, now, T0, R, longest=12_300)[0] == []


def test_finale_lists_legions_leaving_inside_the_window() -> None:
    rows = [D.Row("gathering", 9000, 300), D.Row("returning", 700, 300), D.Row("gathering", 900, 200),
            D.Row("gathering", 60, 100)]
    assert D.finale(rows, T0 - 600, T0, R) == [D.Step(2, T0 + 500)]
    assert [x.index for x in D.finale(rows, T0 + 10, T0, R)] == [1, 2, 3]


def test_buff_text_is_the_owner_sentence() -> None:
    t = "Quân đoàn thu thập sẽ về trong {x} phút, kính xin Tổng thống phong chức Đệ Nhất phu nhân. {toa_do}"
    assert D.buff_text(t, 1000 + 185, 1000, 32, (468, 476)) == \
        "Quân đoàn thu thập sẽ về trong 3 phút, kính xin Tổng thống phong chức Đệ Nhất phu nhân. #32 (468,476)"
    assert D.buff_text("First Lady buff, pls. {toa_do}", 0, 0, 32, (468, 476)) == "First Lady buff, pls. #32 (468,476)"
