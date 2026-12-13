---
title: "Bot bam du thua do cach xep viec, khong do cham lech: quet cham do moi luot va lap lai ghim tinh bao du doan thua"
author: Trần
date: 2026-12-13
branch: main
cost: { minutes: 37, tokens: 341960 }
id: l-e0b6e103
scope: repo
status: active
src: agent
touches:
  - bot/modules/alliance.py
  - bot/modules/rewards.py
  - bot/deadspots.py
  - bot/modules/notify.py
  - tests/legacy/test_r1_r2_less_taps.py
  - bot/modules/reddots.py
  - config.yaml
  - bot/ctx.py
  - tests/legacy/test_r3_r4_less_runs.py
  - src/aowbot/domain/stepvalue.py
---

## Decided
Chủ dự án (13/12/2026) hỏi cách làm bot bớt lặp, bớt bấm dư và duyệt R1 + R2. Số đo bảng exp/runs 11–13/12: 95.245 cú chạm, chỉ 10 % không đổi màn, 23 % là đi lại (Back/Đóng/về thành phố). Trung vị ~2 s mỗi cú chạm; thời gian chờ đã tự học (H1) nên muốn nhanh phải bớt cú chạm. reddots chiếm 27 % thời gian máy (22 giờ / 3 ngày). Tình báo chiếm 17 %, chủ yếu do lặp Tấn công → Đội hình đề xuất → dự đoán thua → quay ra.
R1: nhớ lớp ghim Tình báo dự đoán không thắng; nhớ ô sự kiện chạm vô ích xuyên lượt ghé (bot/deadspots.py); thư chỉ bấm "Đọc & nhận nhanh" khi còn dòng chấm đỏ (trước đây vẫn cộng n += 1 dù không có thư, làm bước báo "có nhận"); trang Liên minh đã mở thì không bấm tab.
R2: reddots chỉ quét khi có chấm đỏ mới so với các chấm đỏ đã mở lần trước, hoặc sau 180 phút.
Chủ dự án (13/12/2026) duyệt R3 + R4 sau R1 + R2.
- Phần lớn thời gian 86 s của "observe" (387/607 phút) thật ra là lượt quét chấm đỏ cuối lượt chạy ngay trước nó. Lượt quét cuối giờ chỉ coi là "mới" những chấm đỏ chưa có lúc lượt quét chính kết thúc trong cùng lượt ghé. Khi lượt quét chính bị bỏ thì vẫn ghi lại các chấm đỏ đang có.
- upgrade thất bại 270 lần × 60 s vì kế hoạch nhà chính ghi wait_resources nhưng không chặn gì. Giờ nó chặn tới giờ thức dậy, trừ khi tài nguyên tăng 20 %.
- quests được đưa vào stepgate.
- R4 giãn bước theo lịch sử từng tài khoản, ngoài ra bỏ một lần căn giữa nhà chính bị làm hai lần.

## Tried and ruled out
- Giới hạn min_interval_min 30 phút: không bao giờ chặn được, vì có 11 tài khoản trên 2 máy nên mỗi tài khoản ~60+ phút mới được ghé (410/411 lần quét lý do "tới hạn").
- Bật defer_to_steps để reddots nhường việc cho bước riêng: không làm, chủ dự án đã tắt có chủ ý ở P13-3.
- Bỏ cú chạm tab 1 trong pick_legion (417 lần không đổi màn): không làm, chủ dự án quy định 12/12 phải luôn bấm chọn tab.
- Vòng "làm mới 50 lần" khi cướp xe: là luật của chủ dự án (27/11), giữ nguyên.
- R4 đổi thứ tự bước (ORDER): không làm, vì thứ tự là luật chủ dự án chốt (21/11, P7-1). stepvalue.suggest_order vẫn chỉ ở chế độ bóng.
- R4 áp cho upgrade/construct: mô phỏng 3 ngày cho thấy sẽ bỏ 12 lần nâng cấp thành công trong khi thợ rảnh. Hai bước này có trigger riêng (thợ rảnh) nên được miễn.

## Watch out
Chưa chạy thật. Sau khi chạy, đo lại bằng cùng truy vấn (phút reddots mỗi lượt, cú chạm mỗi lượt ghé, outcome none). Chấm đỏ của icon do notify.run xử lý nằm trong handled/dead của vòng lặp. Nếu một chấm đỏ chưa từng được mở, lần ghé sau nó vẫn tính là "mới" và reddots vẫn chạy.
In the code: bot/modules/reddots.py due(max_interval_min) + seen_keys; bot/modules/notify.py note_pred/pred_blocked (fact intel_pred_classes), event_tiles dùng deadspots.Spots("event_tiles"); bot/modules/rewards.py claim_tab; bot/modules/alliance.py main_tab; config.yaml notify.intel_pred_*, reddots.max_interval_min.
- Với dữ liệu 11–13/12 và danh sách miễn hiện tại, R4 gần như không bỏ bước nào; nó là lưới an toàn.
- Khi giảm sẽ đến từ R1–R3. Đo lại bằng runs/exp sau khi chạy thật.
- Runner đang chạy code cũ cho tới khi khởi động lại.
In the code: src/aowbot/domain/stepvalue.py learned_gap, bot/learngap.py, runner gọi sau stepgate.check; src/aowbot/domain/hqplan.py should_attempt(res, gain_pct) + res_mark; bot/stepgate.py *_by_step + hq_changed; bot/modules/reddots.py reddots_left_all/_visit; bot/modules/upgrade.py recenter_hq _recenter_seq; config learned_gap, build.nores_wait*, stepgate.steps += quests.
