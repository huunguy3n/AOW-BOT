"""Danh sach tuy chon hien tren web. ready=False: da co cho cai dat nhung tinh nang chua lam (sap co)."""

MODULES = [  # cung thu tu chay (bot/runner.py ORDER). Buoc BAT BUOC (config modules_required) khong co o day (chu du an 09/12)
    # 20/12: upgrade = cong tac chung cho ca construct + quests (config modules_merged)
    ("warday", "Ngày chiến tranh + mốc thể lực"), ("tutorial", "Tân thủ"), ("shield", "Khiên sớm (ngày thường)"),
    ("teams", "Tạo đội (tướng theo bậc + máy bay)"), ("play", "Lối chơi (mỏ, đấu trường)"),
    ("heal", "Chữa thương binh"), ("upgrade", "Xây dựng (nhà chính, công trình mới, nhiệm vụ)"),
    ("expand", "Mở rộng thành phố (viền sáng, ổ khóa mở)"),
    ("gather", "Gửi quân (cuối lượt)"),
]

# Tuy chon dat RIENG tung may (panel may tren web) -> data/settings.json instances.<idx>; khong co o trang Tuy chon
MINE_TYPES = [["alloy", "Hợp kim"], ["metal", "Kim loại"], ["oil", "Dầu"], ["food", "Thực phẩm"]]
INSTANCE_OPTIONS = [
    # chu du an 24/12: tick nhieu tai khoan chinh (mac dinh siphon.main_idx)
    dict(key="account.main", label="Tài khoản chính: không hút tài nguyên, không đăng nhập khi đang hút, nhà chính "
         "nâng tới 30, giữ đội hình tự xếp khi thu thập", type="bool", ready=True),
    dict(key="notify.intel_only_gold", label="Tình báo: chỉ làm ghim vàng / tím (mọi biểu tượng, kể cả hộp tiếp tế; bỏ mọi ghim xanh)",
         type="bool", ready=True),
    # chu du an 02/12: uu tien loai mo theo tung may (chua dat -> dung thu tu chung o trang Tuy chon)
    dict(key="gather.priority", label="Ưu tiên loại mỏ", type="order", choices=MINE_TYPES, ready=True),
    # chu du an 31/12: tran cap mo rieng tung tai khoan; chua dat -> gather.max_level trong config.yaml (8)
    dict(key="gather.max_level", label="Thu thập: cấp mỏ tối đa (chưa đặt = 8)", type="select",
         choices=[[n, f"Cấp {n}"] for n in range(8, 0, -1)], ready=True),
    # chu du an 02/12: cap Co giap DUOC PHEP (#1 = 30, 25); chua dat -> leo tu cap 1
    dict(key="rebels.levels", label="Phản quân Cơ giáp: chỉ đánh các cấp (chưa đặt = leo từ cấp 1)", type="order",
         choices=[[str(x), f"Cấp {x}"] for x in (35, 30, 25, 20, 15, 10, 5, 1)], ready=True),
    # chu du an 05/12: bo "Farm: cho phep hut" theo may - nut tong "Hut tai nguyen" o dau trang chon may
    # chu du an 04/12: #1 khong cho bot dung vao tuong - tat ca hai (tang cap rieng 1 cong tac)
    dict(key="notify.hero_levelup", label="Tướng: tự tăng cấp (Lv) + dùng EXP Tướng", type="bool", ready=True),
    dict(key="notify.hero_upgrade", label="Tướng: tăng sao / kỹ năng / cường hóa, rèn trang bị", type="bool", ready=True),
    # chu du an 31/12: muc huan luyen rieng tung tai khoan (can ca bac lan so luong)
    dict(key="train.goal_tier", label="Huấn luyện: bậc lính mục tiêu", type="select",
         choices=[[0, "Không đặt"], *([n, f"T{n}"] for n in range(3, 11))], ready=True),
    dict(key="train.goal_count", label="Huấn luyện: số lượng mỗi loại (Tank / Xe tăng / Quân lính)", type="int",
         min=0, max=10_000_000, ready=True),
    dict(key="chat.hello", label="Gửi lời chào trong chat Liên minh", type="bool", ready=True),
    # chu du an 24/12: cuop xe va thue ho tro dat rieng tung tai khoan
    dict(key="loot.enabled", label="Cướp xe khai thác", type="bool", ready=True),
    # thua khong mat luot (game van 4/4) -> nguoi dung chi can gioi han so tran thu moi luot ghe
    dict(key="loot.max_fights", label="Cướp xe: số lần đánh thử tối đa mỗi lượt ghé", type="select",
         choices=[[n, f"{n} lần"] for n in (1, 2, 3, 4, 5, 6, 8, 10, 12)], ready=True),
    dict(key="loot.rarity", label="Cướp xe: loại xe", type="order",
         choices=[["SSR", "SSR (cam)"], ["SR", "SR (tím)"], ["R", "R (xanh dương)"], ["N", "N (xanh lá)"]], ready=True),
    dict(key="loot.crystal_only", label="Cướp xe: chỉ xe chở tinh thể", type="bool", ready=True),
    dict(key="mine_trucks.min_support_power", label="Xe SR/SSR: chỉ thuê hỗ trợ có lực chiến trên", type="select",
         choices=[[n * 1_000_000, f"{n}M"] for n in (100, 200, 300, 400, 500, 600, 700, 800)], ready=True),
]

# Chi giu thu NGUOI DUNG quyet dinh va hay doi (chu du an duyet 30/11/2026). Muc khong co o day van doc tu
# config.yaml / data/settings.json nhu cu; gia tri dang luu trong settings.json duoc web liet ke (server.hidden_saved).
# also: khoa ghi kem cung gia tri (gop nhieu khoa thanh 1 cong tac). Cong tac agent.enabled o tab "Hoc & Agent".
GROUPS = [
    ("Quân & tài nguyên", [
        dict(key="gather.priority", label="Ưu tiên loại mỏ", hint="Chung cho mọi máy; đặt riêng từng máy ở tab Máy", type="order",
             choices=MINE_TYPES, ready=True),
    ]),
    ("Đánh trận", [
        dict(key="rebels.daily_target", label="Phản quân: lượt mỗi ngày", type="int", min=0, max=50, ready=True),
        dict(key="rebels.join_mech_rally", label="Tham gia tập kết liên minh", hint="Công tắc tự gia nhập trong game; tốn thể lực", type="bool",
             ready=True),
        dict(key="alliance.boss_attack", label="Đánh BOSS liên minh", hint="Robo sen đỏ: chỉ đánh khi đếm ngược còn dưới 1 giờ, cần 1 quân đoàn rảnh", type="bool",
             ready=True),
        dict(key="campaign.only_predicted_win", label="Chiến dịch: chỉ đánh khi chắc thắng", hint="Dự đoán \"Thắng toàn diện\"", type="bool",
             ready=True),
        dict(key="notify.intel_use_potions", label="Tình báo: dùng thuốc thể lực", hint="Khi hết năng lượng; không mua", type="bool",
             ready=True),
        dict(key="notify.intel_max_potions", label="Thuốc thể lực tối đa mỗi lượt", type="int", min=0, max=100,
             ready=True),
    ]),
    ("Dùng vật phẩm", [
        dict(key="recruit.use_tickets", label="Dùng phiếu chiêu mộ", type="bool", ready=True),
        dict(key="rewards.use_vip_items", also=["rewards.use_vip_points"],
             label="Dùng vật phẩm VIP đã có", hint="Thời gian + điểm; không mua", type="bool", ready=True),
    ]),
    ("Khiên & kim cương", [
        dict(key="defense.shield_on_attack", label="Bật khiên khi bị tấn công", hint="Cần ảnh cảnh báo", type="bool", ready=True),
        dict(key="defense.shield_hours", label="Loại khiên khi bị tấn công", type="select",
             choices=[[1, "1 giờ (💎500)"], [12, "12 giờ (💎4.800)"], [72, "3 ngày (💎25.200)"]], ready=True),
        dict(key="defense.shield_buy_gems", label="Mua khiên bằng kim cương", hint="Khi bị tấn công và hết vật phẩm; trong trần ngày", type="bool", ready=True),
        dict(key="defense.gem_cap_daily", label="Trần kim cương mỗi ngày thường", hint="Mỗi tài khoản", type="int", min=0,
             max=100000, ready=True),
        dict(key="defense.evacuate_troops", label="Bị tấn công: sơ tán quân", hint="Chỉ khi không bật được khiên: gửi quân đi thu thập", type="bool", ready=True),
        dict(key="warday.mode", label="Ngày chiến tranh", hint="Công tắc tay", type="select",
             choices=[["auto", "Tự động (thứ 7)"], ["on", "BẬT hôm nay"], ["off", "TẮT (khi chắc chắn)"]], ready=True),
        dict(key="warday.buy_gems", label="Ngày chiến tranh: mua khiên", hint="Khi hết vật phẩm; không giới hạn kim cương",
             type="bool", ready=True),
        dict(key="warday.renew_before_min", label="Gia hạn khiên trước khi hết (phút)", hint="Ngày chiến tranh", type="int", min=5,
             max=120, ready=True),
    ]),
    ("Lịch chạy", [
        dict(key="schedule.mode", label="Chế độ chạy", type="select",
             choices=[["fixed", "Cố định: mọi máy"], ["smart", "Thông minh: khi có việc"]], ready=True),
        dict(key="schedule.parallel", label="Số máy chạy cùng lúc", hint="Tối thiểu 1. Không chạy quá số máy LDPlayer đang dùng", type="int", min=1,
             ready=True),
        dict(key="schedule.max_gap_min", label="Lâu nhất không ghé máy (phút)", type="int", min=30, max=720, ready=True),
        dict(key="schedule.gather_retry_min", label="Thử gửi quân lại sau (phút)", hint="Khi còn đội rảnh mà không gửi được", type="int", min=10,
             max=240, ready=True),
        dict(key="speed.wait_scale", label="Hệ số chờ sau mỗi lần chạm", hint="Nhỏ = nhanh, 1 = như cũ", type="float", min=0.5, max=1.5,
             step=0.05, ready=True),
    ]),
]
