# ruff: noqa: E501, RUF001, RUF002
"""Ten hien thi cua lop nhan dien theo ngon ngu cua tro choi (tieng Viet), de gan nhan bang thuat ngu quen thuoc.

Id lop (vd "intel/btn_attack") la khoa on dinh cho benchmark/ảnh mau; ten hien thi chi dung cho giao dien:
"<Nhom> › <Ten>". Lop do nguoi dung tu go (khong co trong bang) giu nguyen van ban lam id.
Moi anh mau trong templates/ phai co ten o day (tests/unit/test_perception_names.py giu dong bo).
"""
from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

SEP = " › "

GROUPS: Mapping[str, str] = MappingProxyType({
    "heroes": "Thẻ tướng",
    "ally": "Liên minh", "badge": "Chấm đỏ", "build": "Xây dựng", "campaign": "Chiến dịch", "city": "Thành phố",
    "common": "Chung", "daily": "Nhiệm vụ hằng ngày", "defense": "Khiên bảo hộ", "event": "Sự kiện",
    "gather": "Thu thập", "hero": "Tướng", "intel": "Tình báo", "notify": "Thông báo", "play": "Lối chơi",
    "quest": "Nhiệm vụ", "planes": "Máy bay", "mines": "Mỏ", "rebels": "Phản quân", "recruit": "Chiêu mộ", "research": "Nghiên cứu",
    "train": "Huấn luyện", "tutorial": "Tân thủ", "welfare": "Phúc lợi", "mission": "Sứ mệnh", "beauty": "Sự kiện cô gái",
    "map": "Bản đồ", "menu": "Menu", "ui": "Giao diện", "steer": "Lái quân trong trận", "siphon": "Hút tài nguyên",
})

NAMES: Mapping[str, str] = MappingProxyType({
    # --- Liên minh
    "ally/boss_title": "Tiêu đề Boss liên minh", "ally/btn_donate_gold": "Nút Quyên góp (vàng)",
    "ally/btn_gift_claim_all": "Nút Nhận tất cả quà", "ally/btn_open": "Nút mở Liên minh",
    "ally/gift_title": "Tiêu đề Quà liên minh", "ally/icon_gift": "Biểu tượng Quà",
    "ally/mine_collect": "Nút Thu hoạch mỏ liên minh", "ally/mine_go": "Nút Đến mỏ liên minh",
    "ally/tab_affairs": "Thẻ Sự vụ", "ally/tab_main": "Thẻ Chính", "ally/tab_tech": "Thẻ Công nghệ",
    "ally/tech_recommended": "Công nghệ đề xuất", "ally/tile_boss": "Ô Boss", "ally/tile_gifts": "Ô Quà",
    "ally/tile_help": "Ô Trợ giúp", "ally/tile_quests": "Ô Nhiệm vụ", "ally/title": "Tiêu đề Liên minh",
    # --- Chấm đỏ
    "badge/activity": "Chấm đỏ Hoạt động", "badge/bubble": "Bong bóng thông báo", "badge/hero": "Chấm đỏ Tướng",
    "badge/intel": "Chấm đỏ Tình báo", "badge/recruit": "Chấm đỏ Chiêu mộ", "badge/welfare": "Chấm đỏ Phúc lợi",
    # --- Xây dựng
    "build/btn_bar_close": "Nút đóng thanh Xây dựng", "build/btn_construct": "Nút Xây dựng",
    "build/btn_jump": "Nút Nhảy tới", "build/btn_place_ok": "Nút ✓ Đặt công trình", "build/btn_upgrade": "Nút Nâng cấp",
    "build/heal_bubble": "Bong bóng chữa trị (bệnh viện)", "build/btn_upgrade_icon": "Biểu tượng Nâng cấp", "build/card_lock": "Thẻ công trình bị khóa", "build/plot_lock": "Ổ khóa lô đất (chưa mở)", "build/plot_unlock": "Ổ khóa mở (mở rộng thành phố)",
    "build/res_food": "Nhà tài nguyên: Xưởng Thực Phẩm", "build/res_tower": "Nhà tài nguyên: tháp đèn xanh",
    "build/icon_builder": "Biểu tượng Thợ xây", "build/icon_hammer": "Biểu tượng Búa xây dựng",
    "build/wrench_bubble": "Bong bóng cờ lê (công trình nâng được ngay)",
    "build/msg_no_builder": "Thông báo hết thợ xây", "build/title_construct": "Tiêu đề bảng Xây dựng",
    "build/title_hq": "Tiêu đề Nhà chính",
    "build/hq_emblem_a": "Huy hiệu cánh Nhà chính (kiểu mái vòm)",
    "build/hq_emblem_b": "Huy hiệu cánh Nhà chính (kiểu cửa gara)",
    "steer/block_roller": "Con lăn gai (vật cản trận chạy đường)",
    "steer/block_roller_fire": "Con lăn gai bị lửa che (vật cản trận chạy đường)",
    "steer/roller": "Con lăn gai, mẫu gộp dò theo phối cảnh (vật cản trận chạy đường)",
    "build/hq_emblem_halloween": "Nhà chính skin bí ngô Halloween (sân tròn tím)",
    # --- Chiến dịch
    "campaign/battle_hud": "Giao diện trận đánh", "campaign/btn_attack": "Nút Tấn công",
    "campaign/btn_challenge": "Nút Thách đấu", "campaign/btn_done": "Nút Xong (thắng)",
    "campaign/btn_done_lose": "Nút Xong (thua)", "campaign/btn_fight": "Nút Chiến đấu",
    "campaign/btn_idle_claim": "Nút Nhận (treo máy)", "campaign/btn_idle_get": "Nút Lấy thưởng treo máy",
    "campaign/btn_open": "Nút mở Chiến dịch", "campaign/btn_retry": "Nút Thử lại", "campaign/btn_continue": "Nút Tiếp tục Chiến dịch",
    "campaign/btn_back_victory": "Nút Trở lại (màn Thắng lợi)", "campaign/btn_skip_battle": "Nút thoát/bỏ qua trận",
    "campaign/pred_win": "Dự đoán Thắng toàn diện", "campaign/res_lose": "Kết quả Thua",
    "campaign/res_win": "Kết quả Thắng", "campaign/title": "Tiêu đề Chiến dịch",
    # --- Thành phố
    "city/res_food": "Tài nguyên nổi: Lương thực", "city/res_metal": "Tài nguyên nổi: Kim loại",
    # --- Chung
    "common/btn_back": "Nút Quay lại (‹)", "common/btn_back2": "Nút Quay lại (kiểu 2)", "common/btn_calendar": "Nút Lịch",
    "common/btn_cancel_exit": "Nút Hủy (thoát game)", "common/btn_close": "Nút Đóng", "common/btn_confirm": "Nút Xác nhận",
    "common/btn_confirm_hero": "Nút Xác nhận tướng", "common/btn_free": "Nút Miễn phí", "common/btn_free_text": "Chữ Miễn phí",
    "common/btn_net_retry": "Nút Thử lại (lỗi mạng)", "common/btn_rebuild": "Nút Xây dựng lại",
    "common/btn_to_city": "Nút về Thành phố",
    "common/btn_res_use": "Nút Dùng gói tài nguyên", "common/btn_res_use_big": "Nút Dùng (bảng số lượng)",
    "common/btn_use_items": "Nút Dùng đạo cụ (thiếu tài nguyên)", "common/btn_x_res": "Nút X đỏ (thiếu tài nguyên)",
    "common/msg_insufficient": "Thông báo Thiếu tài nguyên", "common/res_gem": "Biểu tượng kim cương trên nút",
    "common/res_plus": "Nút + (bảng số lượng)", "common/res_title": "Tiêu đề Bổ sung tài nguyên",
    "common/res_title2": "Tiêu đề Tài nguyên (màn dùng gói)",
    "map/label_rebel": "Nhãn Phiến quân trên bản đồ", "map/menu_scout": "Menu bản đồ: Trinh sát",
    "map/menu_rally": "Menu bản đồ: Tập kết", "map/menu_news": "Menu bản đồ: Tin tức",
    "map/menu_attack": "Menu bản đồ: Tấn công (cấm bấm)", "map/menu_relocate": "Menu bản đồ: Chuyển thành",
    "map/menu_occupy": "Menu bản đồ: Chiếm lĩnh",
    "intel/pin_icon_guns": "Ghim tình báo: súng chéo", "intel/pin_icon_skull": "Ghim tình báo: đầu lâu",
    "intel/pin_icon_crate": "Ghim tình báo: hòm", "intel/pin_icon_crate@done": "Ghim tình báo: hòm đã xong",
    "intel/pin_icon_badge": "Ghim tình báo: huy hiệu vàng", "common/btn_to_world": "Nút ra Bản đồ thế giới", "common/btn_x": "Nút X đóng",
    "common/btn_confirm_unlock": "Nút Xác nhận (mở khóa binh chủng)",
    "common/unlock_troop_title": "Tiêu đề Mở khóa Binh chủng (mặt nạ chữ)",
    "common/btn_x_offer": "Nút X (ưu đãi)", "common/anr_wait": "Android treo: nút Wait", "common/btn_x_red": "Nút X đỏ", "common/btn_x_small": "Nút X nhỏ",
    "common/msg_reward": "Bảng Nhận được phần thưởng", "common/tap_to_close": "Chữ Chạm để đóng",
    "common/tap_to_continue": "Chữ Chạm để tiếp tục", "common/splash_logo": "Màn nạp game (logo OEG)",
    # --- Nhiệm vụ hằng ngày
    "daily/btn_chest_claim": "Nút Nhận rương", "daily/chest_1": "Rương điểm năng động (đủ điểm)",
    "daily/claim_1": "Nút Nhận nhiệm vụ", "daily/open_1": "Biểu tượng Nhiệm vụ", "daily/tab_2_main": "Thẻ Chính/Chương",
    "daily/tab_3_daily": "Thẻ Hằng ngày",
    # --- Khiên bảo hộ
    "defense/btn_shield_icon": "Biểu tượng Khiên", "defense/btn_use_gems": "Nút dùng Kim cương",
    "defense/row_8h": "Dòng Hiệp ước hòa bình (8 giờ, miễn phí)", "defense/row_12h": "Dòng Khiên 12 giờ", "defense/row_1h": "Dòng Khiên 1 giờ", "defense/row_3d": "Dòng Khiên 3 ngày", "defense/row_24h": "Dòng Khiên 24 giờ",
    "defense/title": "Tiêu đề Khiên bảo hộ",
    "defense/attack_jets_mask": "Icon bị tấn công (radar 3 máy bay đỏ, mặt nạ)",
    # --- Sự kiện
    "event/btn_popup_claim": "Nút Nhận (popup sự kiện)", "event/heal_btn": "Nút Hồi phục", "event/heal_cnt0": "Hồi phục: số lượng 0",
    "event/timed_login": "Quà đăng nhập theo giờ",
    # --- Thu thập
    "gather/btn_gather": "Nút Thu thập (xe tải)", "gather/btn_level_minus": "Nút – cấp mỏ", "gather/btn_level_plus": "Nút + cấp mỏ",
    "gather/btn_march": "Nút Xuất chinh", "gather/btn_recommended": "Nút Đội hình đề xuất",
    "gather/btn_search": "Nút Tìm kiếm (kính lúp)", "gather/btn_search_go": "Nút Tìm kiếm (xác nhận)",
    "gather/msg_not_found": "Thông báo không tìm thấy mỏ", "gather/chk_full_off": "Ô chọn Đầy (tắt)", "gather/msg_type_locked": "Thông báo loại mỏ bị khóa",
    "gather/tab_alloy": "Thẻ Hợp kim", "gather/tab_food": "Thẻ Thực phẩm", "gather/tab_metal": "Thẻ Luyện kim",
    "gather/tab_oil": "Thẻ Lọc dầu", "gather/base_km": "Chữ km (khoảng cách về căn cứ)",
    "gather/march_header": "Khung Hành quân (bản đồ thế giới)",
    "gather/dlg_contested": "Hộp thoại Chỉ huy trưởng khác đang tới mỏ",
    # --- Tướng
    "hero/btn_exchange": "Nút Chiêu mộ tướng (đủ mảnh)", "hero/arrow_up": "Mũi tên Tăng cấp", "hero/btn_book": "Nút Sách kinh nghiệm", "hero/btn_levelup": "Nút Tăng cấp tướng",
    "siphon/chest": "Rương Chọn Tài Nguyên", "siphon/shop_food": "Tiệm VIP - Thực phẩm",
    "siphon/shop_metal": "Tiệm VIP - Kim loại", "siphon/shop_alloy": "Tiệm VIP - Hợp kim",
    "hero/btn_reset": "Nút Đặt lại tướng", "hero/btn_star": "Nút Sao tướng", "hero/btn_star_up": "Nút Tăng sao", "hero/story_chest": "Rương cốt truyện",
    "hero/btn_forge": "Nút Rèn chuyên nghiệp", "hero/title": "Tiêu đề Tướng", "hero/equip_up": "Áo giáp + mũi tên (cường hóa trang bị)",
    # --- Tình báo
    "intel/btn_attack": "Nút Tấn công (tình báo)", "intel/btn_energy_plus": "Nút + Năng lượng", "intel/btn_go": "Nút Đến (tình báo)",
    "intel/btn_pickup": "Nút Nhặt", "intel/btn_use_potion": "Nút Dùng thuốc", "intel/marker_done": "Dấu Hoàn thành",
    "intel/marker_fight": "Dấu Chiến đấu", "intel/pin_base": "Ghim Căn cứ", "intel/potion_title": "Tiêu đề Thuốc năng lượng",
    "intel/title": "Tiêu đề Tình báo", "intel/world_pin": "Ghim tình báo trên bản đồ",
    "intel/crate_pin": "Ghim hộp tiếp tế (màn Tình báo)", "intel/crate_pin_world": "Ghim hộp tiếp tế (bản đồ thế giới)",
    # --- Thông báo
    "notify/btn_claim_card": "Nút Nhận thẻ",
    # --- Lối chơi
    "play/arena_free": "Đấu trường: lượt miễn phí", "play/arena_title": "Tiêu đề Đấu trường",
    "play/btn_arena_fight": "Nút Đánh (đấu trường)", "play/btn_arena_recommend": "Nút Đội hình đề xuất (đấu trường)",
    "play/btn_battle": "Nút Chiến đấu", "play/btn_go_loot": "Nút Đến cướp bóc", "play/btn_loot": "Nút Cướp bóc",
    "play/btn_open": "Nút mở Lối chơi", "play/btn_result_close": "Nút đóng bảng kết quả", "play/card_arena": "Thẻ Đấu trường",
    "play/card_mine": "Thẻ Mỏ khoáng sản", "play/mine_chest": "Rương Mỏ khoáng sản", "play/mine_title": "Tiêu đề Mỏ khoáng sản",
    "play/res_arena_win": "Kết quả Thắng (đấu trường)", "play/res_fail": "Kết quả Thất bại", "play/tab_others": "Thẻ Khác",
    # --- P8 (ảnh ADB #1, 2026-11-24)
    "ally/tab_territory": "Thẻ Lãnh thổ (liên minh)", "ally/btn_contest": "Nút Tranh Đoạt Cứ Điểm",
    "ally/btn_contest_claim": "Nút Nhận lợi nhuận cứ điểm", "ally/tech_vinh_cuu": "Nhãn Liên minh vĩnh cửu",
    "intel/potion_10": "Hàng Thuốc thể lực 10 điểm", "intel/btn_buy_potion": "Nút Mua thuốc (không bấm)",
    "intel/point_hand": "Bàn tay chỉ xuống (hướng dẫn trong thành)",
    "event/ally_contest_title": "Tiêu đề Cuộc thi Liên minh",
    "event/ally_dispatch": "Nút Điều động (Cuộc thi Liên minh)",
    "event/btn_save_formation": "Nút Lưu đội hình",
    "event/btn_signup": "Nút Báo danh",
    "event/lineup_title": "Tiêu đề Thông tin đội hình",
    "event/war_star_plus": "Nút + Ngôi Sao Chiến Tranh",
    "event/war_star_title": "Tiêu đề Ngôi Sao Chiến Tranh",
    "mission/reward_frame": "Khung quà Săn kho báu",
    "mission/snow_attack": "Nút Tấn công người tuyết",
    "mission/snow_icon": "Biểu tượng Trận chiến người tuyết",
    "mission/snow_title": "Tiêu đề Trận chiến người tuyết",
    "mission/icon": "Biểu tượng Sứ mệnh", "mission/title": "Tiêu đề Sứ mệnh", "mission/tab_daily": "Thẻ Nhiệm vụ hằng ngày",
    "beauty/icon": "Hình cô gái sự kiện (góc trái thành phố)", "beauty/btn_towel": "Nút khăn tắm sự kiện",
    "common/novice_join_title": "Bảng Tân binh gia nhập", "common/novice_join_btn": "Nút Xác nhận Tân binh gia nhập",
    "mission/gift_icon": "Biểu tượng Quà kỳ diệu", "mission/free_chest": "Rương miễn phí Quà kỳ diệu",
    "mission/cart": "Biểu tượng xe đẩy (cửa hàng xúc xắc)", "mission/shop_title": "Tiêu đề Cửa hàng xúc xắc",
    "play/btn_refresh": "Nút làm mới xe khai thác", "play/item_crystal": "Vật phẩm Pha lê xanh",
    "play/btn_arena_refresh": "Nút Làm mới (đấu trường)",
    # --- Nhiệm vụ
    "quest/banner_icon": "Biểu tượng nhiệm vụ", "quest/btn_go": "Nút Đến (nhiệm vụ)", "quest/duel_red": "Đối thủ lực chiến màu đỏ",
    # --- Phản quân
    "rebels/btn_join": "Ô + tham gia tập kết", "rebels/btn_march_out": "Nút Xuất chinh (phản quân)", "rebels/btn_rally": "Nút Tập kết",
    "rebels/npc_attack": "Nút Tấn công (phiến quân NPC)",
    "build/road_icon": "Icon xây đường (viên gạch, công trình thiếu đường)",
    "build/road_confirm": "Nút Xác nhận (hộp xây đường, 20 thỏi vàng)",
    "build/road_cancel": "Nút Hủy (hộp xây đường)",
    "rebels/npc_btn_search": "Nút Tìm kiếm (phiến quân vượt cấp tối đa)",
    "rebels/npc_max_text": "Dòng \"Tối đa có thể tấn công phản quân cấp X!\"",
    "rebels/btn_rally_confirm": "Nút Xác nhận tập kết", "rebels/btn_rally_start": "Nút Bắt đầu tập kết",
    "rebels/icon_rally": "Biểu tượng Tập kết", "rebels/label_mech": "Nhãn tên Phản quân Cơ giáp",
    "heroes/apocalypse-tank": "Thẻ tướng Apocalypse Tank",
    "heroes/be-phong-ten-lua-v3": "Thẻ tướng Bệ Phóng Tên Lửa V3",
    "heroes/bo-binh-tu-truong": "Thẻ tướng Bộ Binh Từ Trường",
    "heroes/doi-biet-kich-seal": "Thẻ tướng Đội Biệt Kích SEAL",
    "heroes/gatling-gun": "Thẻ tướng Gatling Gun",
    "heroes/he-thong-phong-khong": "Thẻ tướng Hệ Thống Phòng Không",
    "heroes/linh-aster": "Thẻ tướng Lính Aster",
    "heroes/linh-ban-tia-uu-tu": "Thẻ tướng Lính bắn tỉa ưu tú",
    "heroes/linh-phi-hanh-hoa-tien": "Thẻ tướng Lính phi hành hỏa tiễn",
    "heroes/linh-quan-dich": "Thẻ tướng Lính quân dịch",
    "heroes/master-mind": "Thẻ tướng Master Mind",
    "heroes/phao-athena": "Thẻ tướng Pháo Athena",
    "heroes/robot-khung-bo": "Thẻ tướng Robot khủng bố",
    "heroes/tank-ao-anh": "Thẻ tướng Tank Ảo Ảnh",
    "heroes/tank-ho-ve": "Thẻ tướng Tank Hộ vệ",
    "heroes/tank-te-giac": "Thẻ tướng Tank Tê Giác",
    "heroes/tesla-tank": "Thẻ tướng Tesla Tank",
    "heroes/xe-tang-lua": "Thẻ tướng Xe tăng lửa",
    "heroes/doi-biet-kich-khong-gian": "Thẻ tướng Đội Biệt Kích Không Gian",
    "heroes/sat-thu-tank": "Thẻ tướng Sát thủ Tank",
    "heroes/tank-lang-kinh": "Thẻ tướng Tank Lăng Kính",
    "heroes/tanya": "Thẻ tướng Tanya",
    "heroes/xe-chien-dau-da-nang": "Thẻ tướng Xe Chiến Đấu Đa Năng",
    "heroes/yuri": "Thẻ tướng Yuri",
    **{f"mines/lv{n}": f"Số cấp mỏ {n}" for n in range(3, 9)}, "mines/metal": "Mỏ kim loại", "mines/alloy": "Mỏ hợp kim",
    "mines/food": "Mỏ lương thực", "mines/oil": "Mỏ dầu", "mines/zeros.tpl": "Ba số 0 cuối trữ lượng mỏ",
    "planes/btn_base": "Nút Trụ sở không quân", "planes/building": "Tòa nhà Trụ sở không quân",
    "planes/bubble": "Bong bóng máy bay", "planes/lock": "Nhà chứa máy bay bị khóa",
    "rebels/legion_title": "Tiêu đề Quân đoàn", "rebels/popup_title": "Tiêu đề bảng Phản quân",
    "rebels/rally_time_title": "Tiêu đề Thời gian tập kết", "rebels/tab_mech": "Thẻ Cơ giáp",
    "rebels/tab_odin": "Thẻ quân đoàn Odin", "rebels/title_mech": "Tiêu đề Phản quân Cơ giáp",
    "rebels/war_empty": "Danh sách chiến tranh trống",
    # --- Chiêu mộ
    "recruit/btn_free": "Nút Chiêu mộ miễn phí", "recruit/btn_one": "Nút Chiêu mộ 1 lần", "recruit/btn_ten": "Nút Chiêu mộ 10 lần", "recruit/btn_pick_hero": "Nút Chọn Tướng (chiêu mộ tùy chọn)",
    "recruit/free_wait": "Chiêu mộ: chờ miễn phí", "recruit/tab_normal": "Thẻ Thường", "recruit/tab_premium": "Thẻ Cao cấp",
    "recruit/title": "Tiêu đề Chiêu mộ",
    # --- Nghiên cứu / Huấn luyện
    "research/btn_research": "Nút Nghiên cứu (bảng node)", "research/node_panel": "Khung bảng chi tiết node",
    "research/btn_detail": "Nút Chi tiết", "research/icon_queue": "Biểu tượng Hàng chờ nghiên cứu",
    "research/title": "Tiêu đề Nghiên cứu",
    "train/btn_goto": "Nút Đến (nhà lính)", "train/btn_train": "Nút Huấn luyện", "train/queue_icon": "Biểu tượng Đội ngũ huấn luyện",
    # --- Tân thủ
    "tutorial/battle_flag": "Cờ trận chạy đường", "tutorial/battle_top": "Trận chạy đường: thanh trên",
    "tutorial/battle_top2": "Trận chạy đường: thanh trên (kiểu 2)", "tutorial/btn_attack_red": "Nút Tấn công đỏ",
    "tutorial/btn_auto_formation": "Nút Đội hình tự động",
    "tutorial/btn_suggest_formation": "Nút Đội hình đề xuất (xuất quân)", "tutorial/btn_build": "Nút Xây dựng (tân thủ)",
    "tutorial/btn_build_ok": "Nút Xây dựng ✓ (tân thủ)", "tutorial/btn_claim": "Nút Nhận (tân thủ)",
    "tutorial/btn_claim_all": "Nút Nhận tất cả (tân thủ)", "tutorial/btn_medkit": "Nút Hộp cứu thương",
    "tutorial/btn_start_game": "Nút Bắt đầu game", "tutorial/dialog_next": "Nút Tiếp (hội thoại)",
    "tutorial/hand_green": "Bàn tay chỉ dẫn xanh", "tutorial/hand_green2": "Bàn tay chỉ dẫn xanh (kiểu 2)",
    "tutorial/icon_explore": "Biểu tượng Thám hiểm", "tutorial/icon_repair": "Biểu tượng Sửa chữa",
    "tutorial/icon_unlock": "Biểu tượng Mở khóa", "tutorial/label_free": "Nhãn Miễn phí",
    "tutorial/marker_v": "Mũi tên V vàng", "tutorial/marker_v_small": "Mũi tên vàng nhỏ",
    "tutorial/btn_pick_round": "Nút Nhặt (bàn tay)",
    "tutorial/marker_v_left": "Mũi tên V vàng (trái)",
    "tutorial/marker_v_right": "Mũi tên V vàng (phải)", "tutorial/msg_reward_left": "Thông báo nhận thưởng (trái)",
    "tutorial/supply_box": "Hộp tiếp tế",
    # --- Phúc lợi
    "welfare/btn_basic_reward": "Nút Phần thưởng cơ bản", "welfare/title": "Tiêu đề Phúc lợi",
    # --- Vật thể chưa có ảnh mẫu (thấy trong các chạm tay; id ổn định, tên theo hình ảnh trong game)
    "map/rebel_mech": "Phản quân Cơ giáp (thân)", "map/rebel_elite_leader": "Thủ lĩnh Phiến quân Cấp cao",
    "map/pin_skull": "Ghim bản đồ: đầu lâu", "map/pin_badge_gold": "Ghim bản đồ: huy hiệu vàng",
    "map/pin_swords_purple": "Ghim bản đồ: kiếm chéo tím", "map/resource_node": "Mỏ tài nguyên",
    "map/building": "Công trình trên bản đồ", "map/enemy_hp_bar": "Thanh máu đỏ của mục tiêu",
    "menu/mail": "Biểu tượng Thư", "menu/strategy": "Biểu tượng Chiến lược", "menu/resources": "Biểu tượng Tài nguyên",
    "menu/system": "Thẻ Hệ thống", "ui/hero_card": "Thẻ tướng", "ui/btn_goto": "Nút Đến",
})

EXTRA_IDS: tuple[str, ...] = tuple(k for k in NAMES if k.split("/", 1)[0] in {"map", "menu", "ui"})


def display(cid: str) -> str:
    """'intel/btn_attack' -> 'Tình báo › Nút Tấn công (tình báo)'. Lop la (nguoi dung tu go) -> chinh no."""
    group, _, _ = cid.partition("/")
    if cid in NAMES:
        return f"{GROUPS.get(group, group)}{SEP}{NAMES[cid]}"
    return cid


def display_map(ids: list[str]) -> dict[str, str]:
    """id -> ten hien thi cho moi id da biet (gom lop vat the bo sung)."""
    seen = dict.fromkeys([*ids, *EXTRA_IDS])
    return {c: display(c) for c in seen}


def resolve(text: str, shown: Mapping[str, str]) -> str:
    """Ten hien thi (hoac id) nguoi dung chon/go -> id lop. Khong khop ten nao -> giu nguyen van ban (lop moi)."""
    t = text.strip()
    if t in shown:
        return t
    by_name = {v.casefold(): k for k, v in shown.items()}
    return by_name.get(t.casefold(), t)
