"""Danh sach tuy chon hien tren web. ready=False: da co cho cai dat nhung tinh nang chua lam (sap co)."""

MODULES = [  # cung thu tu chay (bot/runner.py ORDER)
    ("warday", "Ngày chiến tranh + mốc thể lực"), ("tutorial", "Tân thủ"), ("shield", "Khiên sớm (ngày thường)"),
    ("alliance", "Liên minh"), ("reddots", "Quét hết chấm đỏ"), ("notify", "Chấm đỏ"), ("rewards", "Nhận quà"), ("mission", "Sự kiện Sứ mệnh (NV hằng ngày + quà miễn phí)"),
    ("collect_city", "Nhặt tài nguyên"), ("teams", "Tạo đội (tướng theo bậc + máy bay)"), ("play", "Lối chơi (mỏ, đấu trường)"), ("intel", "Tình báo"),
    ("rebels", "Phản quân tập kích"), ("heal", "Chữa thương binh"), ("train", "Huấn luyện"),
    ("upgrade", "Xây theo nhà chính"), ("expand", "Mở rộng thành phố (viền sáng, ổ khóa mở)"), ("mainquest", "NV chính"), ("construct", "Xây công trình mới"),
    ("quests", "Xây theo NV"), ("research", "Nghiên cứu"),
    ("campaign", "Chiến dịch"), ("daily", "Nhiệm vụ"), ("gather", "Gửi quân (cuối lượt)"),
]

# Tuy chon dat RIENG tung may (panel may tren web) -> data/settings.json instances.<idx>; khong co o trang Tuy chon
MINE_TYPES = [["alloy", "Hợp kim"], ["metal", "Kim loại"], ["oil", "Dầu"], ["food", "Thực phẩm"]]
INSTANCE_OPTIONS = [
    dict(key="notify.intel_only_gold", label="Tình báo: chỉ làm ghim vàng / tím (mọi biểu tượng, kể cả hộp tiếp tế; bỏ mọi ghim xanh)",
         type="bool", ready=True),
    # chu du an 02/12: uu tien loai mo theo tung may (chua dat -> dung thu tu chung o trang Tuy chon)
    dict(key="gather.priority", label="Ưu tiên loại mỏ", type="order", choices=MINE_TYPES, ready=True),
    # chu du an 02/12: cap Co giap DUOC PHEP (#1 = 30, 25); chua dat -> leo tu cap 1
    dict(key="rebels.levels", label="Phản quân Cơ giáp: chỉ đánh các cấp (chưa đặt = leo từ cấp 1)", type="order",
         choices=[[str(x), f"Cấp {x}"] for x in (35, 30, 25, 20, 15, 10, 5, 1)], ready=True),
    # chu du an 03/12: may farm -> hien nut "Hut tai nguyen" (cam trai het quan doan, dung goi tai nguyen)
    # chu du an 04/12: #1 khong cho bot dung vao tuong - tat ca hai (tang cap rieng 1 cong tac)
    dict(key="notify.hero_levelup", label="Tướng: tự tăng cấp (Lv) + dùng EXP Tướng", type="bool", ready=True),
    dict(key="notify.hero_upgrade", label="Tướng: tăng sao / kỹ năng / cường hóa trang bị", type="bool", ready=True),
    dict(key="siphon.farm", label="Farm: cho phép hút tài nguyên về tài khoản chính", type="bool", ready=True),
]

# Chi giu thu NGUOI DUNG quyet dinh va hay doi (chu du an duyet 30/11/2026). Muc khong co o day van doc tu
# config.yaml / data/settings.json nhu cu; gia tri dang luu trong settings.json duoc web liet ke (server.hidden_saved).
# also: khoa ghi kem cung gia tri (gop nhieu khoa thanh 1 cong tac). Cong tac agent.enabled o tab "Hoc & Agent".
GROUPS = [
    ("Quân & tài nguyên", [
        dict(key="gather.priority", label="Ưu tiên loại mỏ (chung; từng máy đặt riêng được ở tab Máy)", type="order",
             choices=MINE_TYPES, ready=True),
        dict(key="train.tier", label="Cấp lính huấn luyện", type="int", min=1, max=4, ready=True),
        dict(key="train.troops_per_march", label="Số T3 mỗi đội thu thập", type="int", min=100, max=100000, ready=True),
    ]),
    ("Đánh trận", [
        dict(key="rebels.daily_target", label="Phản quân: số lượt mỗi ngày", type="int", min=0, max=50, ready=True),
        dict(key="rebels.join_mech_rally", label="Phản quân: tham gia tập kết của liên minh (cần ảnh mẫu)", type="bool",
             ready=True),
        dict(key="campaign.only_predicted_win", label="Chiến dịch: chỉ đánh khi dự đoán \"Thắng toàn diện\"", type="bool",
             ready=True),
        dict(key="notify.intel_use_potions", label="Tình báo: hết năng lượng thì dùng thuốc (không mua)", type="bool",
             ready=True),
        dict(key="notify.intel_max_potions", label="Tình báo: số thuốc thể lực tối đa mỗi lượt", type="int", min=0, max=100,
             ready=True),
    ]),
    ("Dùng vật phẩm", [
        dict(key="recruit.use_tickets", label="Dùng phiếu chiêu mộ", type="bool", ready=True),
        dict(key="rewards.use_vip_items", also=["rewards.use_vip_points"],
             label="Dùng vật phẩm VIP đã có: thời gian + điểm (không mua)", type="bool", ready=True),
    ]),
    ("Khiên & kim cương", [
        dict(key="defense.shield_on_attack", label="Bật khiên khi bị tấn công (cần ảnh cảnh báo)", type="bool", ready=True),
        dict(key="defense.shield_hours", label="Loại khiên khi bị tấn công", type="select",
             choices=[[1, "1 giờ (💎500)"], [12, "12 giờ (💎4.800)"], [72, "3 ngày (💎25.200)"]], ready=True),
        dict(key="defense.shield_buy_gems", label="Bị tấn công, hết vật phẩm khiên: mua bằng kim cương (trong trần ngày)", type="bool", ready=True),
        dict(key="defense.gem_cap_daily", label="Trần kim cương mỗi ngày thường (mỗi tài khoản)", type="int", min=0,
             max=100000, ready=True),
        dict(key="defense.evacuate_troops", label="Bị tấn công: gửi toàn bộ quân đi thu thập", type="bool", ready=True),
        dict(key="warday.mode", label="Ngày chiến tranh: công tắc tay", type="select",
             choices=[["auto", "Tự động (thứ 7)"], ["on", "BẬT hôm nay"], ["off", "TẮT (khi chắc chắn)"]], ready=True),
        dict(key="warday.buy_gems", label="Ngày chiến tranh: hết vật phẩm thì mua khiên (không giới hạn kim cương)",
             type="bool", ready=True),
        dict(key="warday.renew_before_min", label="Ngày chiến tranh: gia hạn khiên trước khi hết (phút)", type="int", min=5,
             max=120, ready=True),
    ]),
    ("Lịch chạy", [
        dict(key="schedule.mode", label="Chế độ chạy", type="select",
             choices=[["fixed", "Cố định: mọi máy"], ["smart", "Thông minh: khi có việc"]], ready=True),
        dict(key="schedule.max_gap_min", label="Tối đa không ghé một máy (phút)", type="int", min=30, max=720, ready=True),
        dict(key="schedule.gather_retry_min", label="Còn đội rảnh mà không gửi được: thử lại sau (phút)", type="int", min=10,
             max=240, ready=True),
        dict(key="speed.wait_scale", label="Hệ số chờ sau mỗi lần chạm (nhỏ = nhanh, 1 = như cũ)", type="float", min=0.5, max=1.5,
             step=0.05, ready=True),
    ]),
]
