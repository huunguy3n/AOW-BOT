# ML để thao tác chính xác — không phải để chặn

Chủ dự án 2026-11-29: *"ML là để thao tác chính xác và đúng hơn, chứ không phải chặn. Cần nghiên cứu tư duy logic các bước."*

Tài liệu này ghi lại hiện trạng, lý do cách cũ sai, và kế hoạch theo giai đoạn. Mỗi giai đoạn cần chủ dự án duyệt (ADR-0012). Giai đoạn C0 đã làm ngay vì đây là yêu cầu trực tiếp.

## 1. Hiện trạng (số đo 26–29/11, `data/memory.db` bảng `exp`)

| Chỉ số | Giá trị |
|---|---|
| Số lần chạm có ghi kết quả | 68.817 |
| "Ăn" (màn hình đổi sau chạm) | 93 % |
| ML **chặn** chạm (J1 chỗ chết + M1 đoán vô ích) | 432 lần / 3 ngày |
| Lần chạm không gắn nhãn màn hình (`scr` trống) | ~90 % |

Các lần ML chặn nhiều nhất, phần lớn là chặn sai:

| Thao tác bị chặn | Số lần | Hậu quả |
|---|---|---|
| `ally/tab_main` (tab Liên minh) | 220 | không vào được Liên minh |
| `gather/btn_recommended`, `tutorial/btn_auto_formation`, `play/btn_arena_recommend` (nút xếp đội hình) | ~130 | xuất chinh đội hình yếu / trống |
| `notify.heroes`, `notify.hero_story` | ~50 | bỏ việc nâng tướng |
| `reddots._shop_gift` (tab bảng Quà $) | 6 | không bao giờ nhận rương "Miễn phí" |

## 2. Vì sao cách cũ sai

1. **Đo "ăn" bằng "màn hình có đổi không".** Đây không phải là thành công.
   - Nút "Đội hình đề xuất" đổi đội hình nhưng màn gần như giữ nguyên → bị coi là vô ích rồi bị chặn.
   - Chạm tab tướng làm màn đổi → được coi là "ăn", dù cả bước không làm được gì ("Tướng: 0 lần bấm").
   - Chạm tab bảng Quà ($) là điều hướng; kết quả nằm ở thao tác sau (bấm rương). OCR đọc sai "Miễn phí" → không bấm rương → tab bị chấm vô ích.
2. **Chặn thì không bao giờ học được.** Một chỗ bị chặn sai thì không còn dữ liệu để biết là sai (chỉ 5 % lần thử lại).
3. **Không có logic từng bước.** ML chỉ thấy từng cú chạm rời rạc. Nó không biết chạm A lẽ ra phải dẫn tới màn B, rồi tới kết quả C.

## 3. Giai đoạn

### C0 — Bỏ chặn (đã làm 2026-11-29)
- `learn.block_taps: false`: J1 / M1 **không bao giờ bỏ cú chạm**, chỉ ghi debug "lẽ ra đã chặn" để đo.
- Vẫn giữ: ghi kinh nghiệm, biến thể ảnh mẫu tự học, thời gian chờ tự thích nghi (H1), `goto` dùng phím Back thay nút đóng popup khi nút đó không đóng được (sửa thao tác, không bỏ việc).

### C1 — Đo đúng: thành công của BƯỚC, không phải của cú chạm (chủ dự án duyệt 2026-11-29, đã làm)
Đã làm:
- [src/aowbot/domain/stepgoal.py](../../src/aowbot/domain/stepgoal.py) (hàm thuần): mỗi lần chạy bước được chấm **ok** (giá trị trả về > 0 hoặc có sự kiện mục tiêu), **idle** (không chạm gì ngoài điều hướng / đóng popup, hoặc bước chỉ kiểm tra: observe, shield, teams, warday), **fail** (đã chạm thử làm nhưng không đạt mục tiêu nào), **err** (lỗi / kẹt). Tỉ lệ thành công = ok ÷ (ok + fail).
- Sự kiện mục tiêu (`ctx.goal`): quà nhận được và chấm đỏ mất sau cú chạm (tự lấy từ kết quả chạm), công trình bắt đầu (`builds_started`), khiên kiểm lại được (`defense.shield`). Bảng `runs` có thêm cột `verdict`, `taps`, `goal`.
- Nhãn màn cho mọi cú chạm: `screens.identify` trên ảnh trước cú chạm, chạy ở **luồng nền** (`learn.label_screens`, tối đa `label_per_min` 30 lần/phút, nhường CPU khi đang lái quân), phím Back giữ nhãn của `goto` (H2).
- Lần chạy cũ chưa có cột `verdict` được chấm lại từ giá trị trả về + cú chạm trong bảng `exp` → có số liệu ngay.
- Web "Học & Agent" → bảng "Thành công theo bước (24 giờ)", kèm cú chạm nhiều nhất trong các lần thất bại; `python tools/report_ro.py --ml 1` mục C1.

Số đo đầu tiên (24 h tới 29/11, chấm lại từ dữ liệu cũ): Nhiệm vụ (`quests`) 48 %, Phản quân 53 %, Lối chơi 55 %, Daily 67 %, Nâng cấp 68 %, Nghiên cứu 83 %; cú chạm có nhãn màn mới 8,7 %.

Kế hoạch ban đầu:
- Mỗi bước khai báo **mục tiêu** đo được: quà nhận được (`reward`), nghiên cứu bắt đầu, quân đoàn xuất chinh ("Hành quân x/y" tăng), công trình bắt đầu nâng, chấm đỏ mất, khiên có thời gian hiệu lực…
- Mỗi chuỗi chạm trong một lần chạy bước (`visit` + `step`) được gắn nhãn **thành công / thất bại** theo mục tiêu đó.
- Gắn nhãn màn hình (`screens.classify`) cho **mọi** lần chạm (hiện ~90 % trống).
- Đầu ra: web "Học & Agent" hiện tỉ lệ thành công theo bước; `report_ro --ml` thêm cột này.

### C2 — Bản đồ logic từng bước (nghiên cứu "tư duy logic") — duyệt 02/12, đã làm cho 4 bước
Kết quả và 6 luật R1–R6 (duyệt + đã làm 02/12, R3 phương án a): [c2-ban-do-logic.md](c2-ban-do-logic.md). Công cụ `python tools/step_paths.py`; hàm thuần `aowbot.domain.steppath`; cú chạm mở / xem không còn tính là "thử làm việc" (`stepgoal.is_probe`).

Kế hoạch ban đầu:
- Từ dữ liệu C1, dựng đồ thị **màn → thao tác → màn** cho từng bước. Ví dụ Nghiên cứu: cây công nghệ → node → bảng chi tiết → ("Nghiên cứu" | "Nháy" | "Đến") → kết quả.
- Tìm **đường thành công phổ biến** và **chỗ rẽ thất bại** (thao tác nào hay dẫn tới thất bại cả bước).
- Ra báo cáo cho chủ dự án duyệt luật: mỗi chỗ rẽ thất bại là một luật cần sửa trong module. Ví dụ tìm được hôm nay:
  - Nghiên cứu: node chạm mốc Sở Công Nghệ bị coi là thiếu tài nguyên.
  - Quà ($): đọc sai "Miễn phí".
  - Tình báo: thua 1 lần là bỏ cả lớp ghim.
  - Phản quân: chờ chữ dự đoán không bao giờ có.
- Không tự đổi hành vi; luật mới do chủ dự án duyệt.

### C3 — Chạm chính xác hơn (chủ dự án "Làm C3" 03/12; đã làm ở chế độ bóng)
**Khảo sát trước khi làm (7 ngày, 97 nghìn cú chạm có ảnh vùng chạm):** không tìm thấy nút nào bị chạm **lệch vị trí**. Với mỗi nút có ≥ 30 lần chạm ăn và ≥ 10 lần hỏng, mình dựng hình dạng mục tiêu từ các lần ăn rồi dò trong ảnh các lần hỏng:
- Lần hỏng mà mục tiêu nằm đúng điểm chạm: chạm đúng chỗ nhưng nút không có tác dụng, ví dụ tab Liên minh đã chọn sẵn (2.005 lần), "Nhận" đã nhận, chữ "Đội hình đề xuất" không đổi màn. Đây là chuyện có nên chạm hay không, không phải chạm lệch.
- Lần hỏng mà điểm chạm không có mục tiêu: nhận diện sai, ví dụ ô sáng của `notify.claim_glow_tiles` rơi vào dòng tài nguyên, thẻ tướng `notify.heroes`, bậc lính `train.pick_tier`. Phải sửa luật nhận diện trong module (giống C2), dời điểm chạm vài px không cứu được.
- Thao tác tay của chủ dự án (1.531 cú chạm có ảnh) khớp với nút của bot quá ít (≤ 11 lần / nút) và lệch ngẫu nhiên trong lòng nút, không đủ làm căn cứ.
- **Kho ảnh vùng chạm đã đầy 20.000 ảnh nên ngừng lưu** (dữ liệu học ngừng tăng), và mỗi cú chạm đều liệt kê 20.000 file. Đã sửa: đếm trong bộ nhớ, đầy thì xóa 10 % ảnh cũ nhất ở luồng nền.

**Đã làm (chế độ bóng, không đổi cú chạm nào):**
- `learn.build_target` / `match_shift` / `target_stable` (hàm thuần): hình dạng mục tiêu 48×48 của từng nút = trung vị ảnh vùng chạm các lần ăn. Tự kiểm trên nửa số ảnh không dùng để dựng: mục tiêu phải nằm đúng điểm chạm (lệch ≤ 6 px) ở ≥ 95 % lần ăn.
- Mỗi cú chạm: tìm hình dạng mục tiêu quanh điểm chạm (± `learn.snap_radius` 40 px) trên khung trước khi chạm, ghi điểm gợi ý vào `exp.sx / sy / sconf`. Bot vẫn chạm điểm cũ.
- Báo cáo: web "Bám đúng mục tiêu" và `report_ro --ml` mục C3 — mỗi nút: số lần gợi ý, số lần gợi ý dời điểm, tỉ lệ hỏng khi gợi ý dời so với khi giữ. Nếu "hỏng khi dời" cao hơn hẳn "hỏng khi giữ" ở một nút đạt tự kiểm, đó là bằng chứng dời điểm có ích.
- Số đo đầu (dữ liệu tới 03/12): 26 nút có hình dạng mục tiêu, 7 nút đạt tự kiểm ≥ 95 % (đều là nút ảnh mẫu tĩnh: đóng, Hành quân, Thu thập, tab Hằng ngày, khiên, nhận treo máy, tăng cấp tướng). Nút có vị trí tính toán (thẻ tướng, ô sáng, bậc lính) không đạt vì hình dạng mỗi lần mỗi khác.

**Chưa làm (cần chủ dự án duyệt sau khi có số đo bóng):** bật dời điểm chạm thật (`learn.snap_live`) cho nút đạt tự kiểm và có bằng chứng "hỏng khi dời" cao. Cách dùng hợp lý hơn: đưa vào C4 — chạm hỏng thì thử lại ở điểm gợi ý.

Kế hoạch ban đầu:
- Học **độ lệch vị trí** cho từng nút / vùng: từ các lần chạm làm bước thành công và từ thao tác tay của chủ dự án (`logs/human`).
- Tọa độ đang ước lượng (Tạo đội, hộp "Chú ý" xe khai thác, tab bảng Quà…) tự dịch về vị trí đã chứng minh đúng.
- Chạy chế độ bóng trước: ghi "vị trí ML đề xuất" cạnh vị trí thật. Chỉ dùng khi tự kiểm đúng ≥ 95 %.

### C4 — Tự sửa sai trong bước (chủ dự án "Làm tiếp C4" 03/12; đã làm)
- Sau mỗi cú chạm qua `Ctx` (tap / tap_tpl / tap_first): nếu nút có hình dạng mục tiêu C3 **đạt tự kiểm ≥ 95 %** và điểm gợi ý lệch thật (> 6 px, ≤ `learn.snap_radius`, điểm khớp ≥ `learn.correct_min_conf` 0,8), bot chụp lại màn. Màn **không đổi** (cú chạm không ăn) thì thử lần lượt:
  1. chờ thêm `learn.correct_wait_s` (1 s) rồi kiểm lại (game chậm);
  2. chạm **điểm gợi ý** (qua mọi chốt an toàn `blocked_tap`; không bao giờ với nút nguy hiểm / kim cương `buttons.is_danger`).
- Tối đa `learn.correct_max` (3) lần sửa mỗi lần chạy bước. **Không bao giờ chạm lại y hệt điểm cũ** (tránh bấm 2 lần nút bật/tắt như ô tick). Tắt: `learn.self_correct: false`.
- Ghi `exp` kind `c4` (chạm điểm gợi ý, kèm kết quả) và `c4wait` (chờ thêm thì màn đổi) → web "Tự sửa sai", `report_ro --ml` mục C4. Hàm thuần `learn.correct_plan`, test `tests/legacy/test_c4_correct.py`.
- **Phạm vi thật sẽ nhỏ:** theo khảo sát C3, nút đạt tự kiểm (7 nút ảnh mẫu tĩnh) gần như luôn được chạm đúng chỗ, nên C4 hiếm khi chạy. Phần lớn cú chạm hỏng là do chạm nút không có tác dụng hoặc nhận diện sai; cách sửa đúng cho chúng là luật trong module (C2), không phải dời điểm chạm. "Nút thay thế" (thử nút khác) chưa làm vì chưa có dữ liệu cho thấy nút nào thay được nút nào.

Kế hoạch ban đầu:
- Cú chạm không đưa tới màn kỳ vọng (theo đồ thị C2): thử **phương án kế tiếp đã học** (vị trí lệch, nút thay thế, chờ lâu hơn), tối đa 3 lần, rồi mới bỏ bước. Vẫn giữ mọi luật an toàn: không kim cương, không "… ngay", không mua.
- Giống tinh thần "chỉ chấp nhận thua khi thua liên tiếp 3 lần" (chiến dịch, Tình báo).

## 4. Không làm
- Không có cơ chế nào **bỏ** thao tác của module chỉ vì "đoán là vô ích". Muốn bỏ một thao tác → sửa luật trong module, có chủ dự án duyệt.
- Không học trên khung debug đã vẽ chú thích (xem ghi chú lộ trình ML trận chạy đường).
