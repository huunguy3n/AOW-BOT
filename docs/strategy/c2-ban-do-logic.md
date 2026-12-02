# C2 — Bản đồ logic từng bước: chỗ rẽ thất bại (02/12/2026)

Chủ dự án duyệt C2 ngày 02/12/2026 cho 4 bước: Nhiệm vụ (`quests`), Phản quân (`rebels`), Daily, Lối chơi (`play`). Kế hoạch chung: [ml-chinh-xac.md](ml-chinh-xac.md).

**Chủ dự án duyệt cả 6 luật ngày 02/12/2026 (R3 chọn phương án a); đã làm** — xem mục "Đã làm" cuối trang. Test: [test_c2_rules.py](../../tests/legacy/test_c2_rules.py).

## Cách làm

- Dữ liệu: 3 ngày (29/11 22h → 02/12 21h), cả 7 máy. Mỗi lần chạy bước có nhãn C1 (thành công / không có việc / thất bại / lỗi) và chuỗi cú chạm theo thứ tự.
- Bỏ cú chạm điều hướng và đóng popup. Gộp các cú chạm lặp liền nhau.
- So **đường thành công** với **đường thất bại**. **Chỗ rẽ** là cú chạm mà sau đó lần thất bại đi một hướng, lần thành công đi hướng khác.
- Công cụ: `python tools/step_paths.py [--steps …] [--days N]`. Ảnh vùng chạm 96×96 tại mỗi chỗ rẽ được chép vào `logs/c2/<bước>/`. Phần lõi là hàm thuần [steppath.py](../../src/aowbot/domain/steppath.py).

**Sửa cách chấm C1 (đã làm, không đổi hành vi bot).** Cú chạm chỉ để **mở / xem** (mở bảng, chuyển tab, mở thẻ tính năng, tìm kiếm — `stepgoal.is_probe`) không còn tính là "đã thử làm việc". Trước đây 278/472 lần "thất bại" của Nhiệm vụ thực ra chỉ là mở bảng ra, thấy không có gì để nhận. Các lần chạy cũ được chấm lại theo luật mới khi xem báo cáo.

## Kết quả 3 ngày

| Bước | Thành công | Không có việc | Thất bại | Lỗi | Tỉ lệ thành công |
|---|---|---|---|---|---|
| Nhiệm vụ | 197 | 270 | 189 | 3 | 51 % |
| Phản quân | 43 | 2 | 56 | 2 | 43 % |
| Daily | 38 | 1 | 63 | 0 | 38 % |
| Lối chơi | 81 | 22 | 0 | 1 | 100 % |

## Chỗ rẽ và luật đề xuất

### R1 — Nhiệm vụ: dòng 5 tab Chính là nhiệm vụ **tướng**, bấm "Đến" thì ra màn "Tướng"

- **Chỗ rẽ:** sau "Đến", lần thất bại quay về mở lại bảng nhiệm vụ (96 lần). Lần thành công thì đi tiếp vào nút Nâng cấp. Log ghi `Nhiem vu tab_2_main dong 5 -> none` khoảng 41–52 lần/ngày, trên mọi máy.
- **Ảnh:** `logs/inv/quests_tab_2_main_row5/` — "Đến" mở danh sách Tướng. Bot chỉ biết màn nâng cấp công trình, nên trả `none`, chặn dòng 80 phút rồi lại thử.
- **Đề xuất:**
  - "Đến" mở ra màn "Tướng" thì giao cho phần nâng tướng (dùng EXP tướng, như `hero_up`, không kim cương).
  - Không nâng được thì chặn dòng đó **tới khi chữ nhiệm vụ đổi**, thay vì 80 phút.

### R2 — Nhiệm vụ / Nâng cấp: bấm "Tăng cấp" khi bảng đã báo thiếu tài nguyên

- **Chỗ rẽ:** sau "Tăng cấp", 100 % lần thất bại quay lại mở bảng nhiệm vụ. Lần thành công đi tiếp sang dùng vật phẩm hoặc tăng tốc miễn phí. Kết quả `blocked` xảy ra 130 lần trong 3 ngày; riêng #1 có 88/189 lần thất bại của Nhiệm vụ.
- **Ảnh:** `logs/shots/*build_blocked.png`. Ví dụ:
  - #1, Tháp Lăng Kính 25: thiếu Bộ phận Lăng Kính và 180.000 vàng (dòng đỏ, dấu X).
  - #5, Sảnh chiến tranh 9: thiếu 39.400 vàng.
- **Đề xuất:**
  - Đọc dòng điều kiện đỏ (dấu X) **trước khi bấm**.
  - Thiếu tài nguyên mà túi không có gói bù (`resources.retry` không dùng được) → nhớ công trình và tài nguyên thiếu. Không bấm lại cho tới khi `observe` đọc thấy đủ, hoặc tối đa N giờ.
  - Vẫn không bao giờ bấm "Nhận càng nhiều" hay "Tăng cấp ngay".

### R3 — Phản quân: máy farm **không tập kết lần nào trong 3 ngày**

- **Chỗ rẽ:** sau "Đội hình đề xuất", 100 % lần thất bại dừng hẳn. Lần thành công thì bấm "Xuất chinh".
- Các máy #0, #2–#6 đều thử cả thang cấp 30 → 1, cấp nào cũng `KHONG du doan thang`, rồi bỏ cấp đó 12 giờ. Lý do: bot chờ chữ "Thắng toàn diện", nhưng màn tập kết **không có chữ dự đoán** (đúng như chủ dự án nói 29/11). Chỉ #1 có bảng trí nhớ `legion_levels` nên mới tập kết được.
- **Ảnh:** `logs/inv/rebels_pred_lv1_q1/20261201-i0.png` (#0, cấp 1): lực chiến đội 413.421, không có chữ dự đoán.
- **Đề xuất (chọn 1):**
  - (a) So lực chiến đội trên màn tập kết với **lực chiến đề xuất** của Phản quân (bot đã đọc được số này: `Lv.20 (de xuat 22.280.000)`). Xuất chinh khi lực chiến ta ≥ đề xuất × (1 + biên).
  - (b) Chủ dự án cho bảng `legion_levels` cho từng máy farm, giống #1.

### R4 — Phản quân #1: tìm cấp 25 trong khi quân đoàn hợp cấp đang bận

- **Dấu hiệu:** trong 3 ngày, #1 có 89 lần `Lv.25: quan doan N trong / dang di`, 16 lần "lực chiến không đủ (lính đang đi thu thập?)", 15 lần game báo lực chiến không đủ → Hủy. Mỗi lần như vậy tốn một vòng Tìm kiếm → gõ cấp → Tìm → chạm mục tiêu.
- **Đề xuất:**
  - Trước khi tìm cấp N, đọc "Hành quân x/y" và trí nhớ quân đoàn đang đi.
  - Quân đoàn đủ cấp N đều đang đi → không tìm cấp N ở lượt này, xuống thẳng cấp mà quân đoàn rảnh đánh được.

### R5 — Daily: bấm lại rương mốc **đã nhận** mỗi lượt ghé

- **Chỗ rẽ:** sau khi chạm rương, 62/63 lần thất bại dừng hẳn (không có nút Nhận). Ngày 02/12 có 91 lần "Ruong @…: khong co nut nhan", gần hết ở rương mốc 10 / 30 / 50 (@179, @249, @319), trong khi các mốc này đã nhận từ sớm trong ngày.
- **Ảnh:** `logs/c2/daily/` — rương đã nhận vẫn màu tím, nên bộ lọc màu `ready_chests` coi là "đủ điểm".
- **Đề xuất:**
  - Nhớ mốc đã nhận / đã thử không có nút theo máy trong ngày (đặt lại theo giờ reset game), không chạm lại.
  - Thêm nhận chữ "Đã nhận" dưới rương.

### R6 — Lối chơi: máy cấp thấp chưa mở khóa

- **Dấu hiệu:** 22 lần chạy chỉ có một cú chạm mở menu rồi `Khong thay nut/bang Loi choi (chua mo khoa?)`, ở #3, #4, #5 (và 3 lần #1).
- **Đề xuất:** nhớ "chưa mở khóa" theo máy cho tới khi cấp nhà chính đổi. Không thất bại, chỉ bớt lượt vô ích.

## Ước lượng lợi ích nếu duyệt cả 6 luật (theo số đo 3 ngày)

| Luật | Cú chạm / lượt bỏ được | Việc làm thêm được |
|---|---|---|
| R1 | khoảng 140 lần "Đến" vô ích | nhiệm vụ tướng có thể xong |
| R2 | khoảng 130 lần bấm Tăng cấp thiếu tài nguyên | thợ xây chuyển sang công trình khác |
| R3 | khoảng 50 vòng tìm / ngày ở farm | farm bắt đầu tập kết Phản quân (hiện 0) |
| R4 | khoảng 120 vòng tìm ở #1 | — |
| R5 | khoảng 90 cú chạm rương / ngày | — |
| R6 | 22 lượt mở menu | — |

## Đã làm (02/12/2026, chưa chạy thật)

| Luật | Ở đâu | Cách làm |
|---|---|---|
| R1 | `quests.run` | "Đến" mà ra màn "Tướng" (`hero/title`) → `notify.heroes` nâng tướng có chấm đỏ / mũi tên (EXP tướng). Không nâng được → chặn dòng lý do `hero` 12 giờ; khóa chặn là dấu vân tay tiêu đề dòng, nên chữ nhiệm vụ đổi là hết chặn. |
| R2 | `quests.run` | Kết quả `blocked` (thiếu tài nguyên sau khi đã thử gói trong túi) → chặn dòng lý do `no_res` `quests.nores_retry_h` (6) giờ, kèm ảnh chụp tài nguyên lúc chặn. Mở lại sớm khi một loại tài nguyên (`observe`) tăng ≥ `quests.nores_gain_pct` (20) %. Không đọc số tài nguyên cần trên dòng đỏ (OCR số + biểu tượng chưa đủ tin cậy) nên dùng mốc tăng tài nguyên. |
| R3 | `rebels.launch_rally` | Máy không có `legion_levels`: không thấy chữ dự đoán → đọc lực chiến đội trên màn tập kết, so với lực chiến đề xuất của popup Phản quân; ≥ đề xuất × (1 + `rebels.power_margin` 0,1) → Xuất chinh (qua `march_out`: hộp thoại "lực chiến không đủ" → Hủy, tính như thua cấp đó). Không đọc được số nào → không xuất chinh. Nhớ đề xuất từng cấp + lực chiến ta (`rebels_levels.pw` / `ours`) → thang cấp bỏ cấp biết chắc quá sức, không tốn lượt tìm. |
| R4 | `rebels.ladder_levels` | Máy có `legion_levels`: quân đoàn trống / đang đi (`busy`) hoặc lực chiến không đủ cho cấp N (`weak`) được nhớ `rebels.busy_ttl_min` (30) phút; cấp mà **mọi** quân đoàn đủ cấp đều như vậy → bỏ khỏi thang cấp. Quân đoàn vừa xuất chinh cũng ghi là đang đi. |
| R5 | `daily.claim_chests` | Nhớ mốc đã nhận / đã chạm không có nút Nhận trong ngày game (giờ reset `warday.reset_hour_utc`), fact `daily_chests` (Sứ mệnh: `mission_chests`). Mốc không có nút chỉ được nhớ khi đọc được điểm ≥ mốc (chắc là đã nhận, không phải chưa đủ). |
| R6 | `play.run` | Không mở được Lối chơi 2 lần liên tiếp ở cùng cấp nhà chính → bỏ qua tới khi nhà chính đổi cấp; an toàn: vẫn thử lại sau 24 giờ (để #1 cấp 30 không mất cướp xe / đấu trường vì một lần mở hụt). |
