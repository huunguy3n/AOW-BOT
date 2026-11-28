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

### C1 — Đo đúng: thành công của BƯỚC, không phải của cú chạm
- Mỗi bước khai báo **mục tiêu** đo được: quà nhận được (`reward`), nghiên cứu bắt đầu, quân đoàn xuất chinh ("Hành quân x/y" tăng), công trình bắt đầu nâng, chấm đỏ mất, khiên có thời gian hiệu lực…
- Mỗi chuỗi chạm trong một lần chạy bước (`visit` + `step`) được gắn nhãn **thành công / thất bại** theo mục tiêu đó.
- Gắn nhãn màn hình (`screens.classify`) cho **mọi** lần chạm (hiện ~90 % trống).
- Đầu ra: web "Học & Agent" hiện tỉ lệ thành công theo bước; `report_ro --ml` thêm cột này.

### C2 — Bản đồ logic từng bước (nghiên cứu "tư duy logic")
- Từ dữ liệu C1, dựng đồ thị **màn → thao tác → màn** cho từng bước. Ví dụ Nghiên cứu: cây công nghệ → node → bảng chi tiết → ("Nghiên cứu" | "Nháy" | "Đến") → kết quả.
- Tìm **đường thành công phổ biến** và **chỗ rẽ thất bại** (thao tác nào hay dẫn tới thất bại cả bước).
- Ra báo cáo cho chủ dự án duyệt luật: mỗi chỗ rẽ thất bại là một luật cần sửa trong module. Ví dụ tìm được hôm nay:
  - Nghiên cứu: node chạm mốc Sở Công Nghệ bị coi là thiếu tài nguyên.
  - Quà ($): đọc sai "Miễn phí".
  - Tình báo: thua 1 lần là bỏ cả lớp ghim.
  - Phản quân: chờ chữ dự đoán không bao giờ có.
- Không tự đổi hành vi; luật mới do chủ dự án duyệt.

### C3 — Chạm chính xác hơn
- Học **độ lệch vị trí** cho từng nút / vùng: từ các lần chạm làm bước thành công và từ thao tác tay của chủ dự án (`logs/human`).
- Tọa độ đang ước lượng (Tạo đội, hộp "Chú ý" xe khai thác, tab bảng Quà…) tự dịch về vị trí đã chứng minh đúng.
- Chạy chế độ bóng trước: ghi "vị trí ML đề xuất" cạnh vị trí thật. Chỉ dùng khi tự kiểm đúng ≥ 95 %.

### C4 — Tự sửa sai trong bước
- Cú chạm không đưa tới màn kỳ vọng (theo đồ thị C2): thử **phương án kế tiếp đã học** (vị trí lệch, nút thay thế, chờ lâu hơn), tối đa 3 lần, rồi mới bỏ bước. Vẫn giữ mọi luật an toàn: không kim cương, không "… ngay", không mua.
- Giống tinh thần "chỉ chấp nhận thua khi thua liên tiếp 3 lần" (chiến dịch, Tình báo).

## 4. Không làm
- Không có cơ chế nào **bỏ** thao tác của module chỉ vì "đoán là vô ích". Muốn bỏ một thao tác → sửa luật trong module, có chủ dự án duyệt.
- Không học trên khung debug đã vẽ chú thích (xem ghi chú lộ trình ML trận chạy đường).
