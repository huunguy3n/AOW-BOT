# Hút tài nguyên farm → tài khoản chính #1 — kế hoạch

Yêu cầu chủ dự án 03/12/2026: các máy đánh dấu **farm** gửi **tất cả quân đoàn** đi cắm trại ("Chiếm lĩnh" ô đất trống, **từ căn cứ nhích lên 10 ô**), **mở hết vật phẩm tài nguyên trong túi** vào kho, để người chơi điều khiển #1 đánh căn cứ farm và cướp tài nguyên. **Bot chỉ làm phần farm** (chủ dự án 03/12: #1 do người chơi tự điều khiển).

Chủ dự án đã chốt (03/12):

| Câu hỏi | Quyết định |
|---|---|
| #1 lấy tài nguyên bằng cách nào | Người chơi điều khiển #1 **tấn công căn cứ farm** bằng tay (căn cứ trống quân vì quân đã đi cắm trại); bot không tự động #1 |
| "Dùng toàn bộ kho rss" | Vào túi đồ, bấm "Dùng" hết các gói tài nguyên |
| Khiên farm | Trong cửa sổ hút, farm **không bật khiên** (tắt phòng thủ tự động); ngoài cửa sổ như cũ |
| Lúc nào chạy | **Nút trên web, bấm tay**: chọn farm, bot làm 1 lần |

## Va chạm với luật hiện có

- **P13l `bot/map_menu.py`**: menu ô đất trống ("Chuyển thành / Chiếm lĩnh") và menu căn cứ người chơi ("Tấn công") bị Ctx đóng, không bấm. → Mở ngoại lệ **chỉ** trong module hút: "Chiếm lĩnh" ở đúng ô đã tính. "Tấn công" căn cứ người chơi vẫn chặn (bot không đánh ai). Mọi đường khác vẫn chặn như cũ.
- **`defense` / `shield` / `warday`**: farm đang trong cửa sổ hút (fact `drain_until`) → không bật khiên, không mua kim cương. **Ngày chiến tranh (thứ 7) nút hút bị khóa** — khiên ngày chiến tranh vẫn ưu tiên số 1.
- **Khiên đang có trên farm**: không gỡ khiên (gỡ khiên không phải việc bot làm). Farm còn khiên → web báo, không chạy.
- **Tối đa 2 máy**: lần hút chạy 1 farm; nếu người chơi đang mở #1 thì đó là máy thứ 2 → runner không bật thêm máy nào khác trong lúc hút.
- **Kim cương**: không. Không mua gói tài nguyên, chỉ "Dùng" món đã có.

## Rủi ro chủ dự án cần biết

- Quân farm cắm trại ngoài bản đồ và căn cứ farm trống quân → **người chơi khác** cũng có thể đánh trại / cướp căn cứ trong lúc đó. Cửa sổ hút nên ngắn (mặc định 30 phút, sau đó thu quân về + phòng thủ bật lại).
- Kho có phần **được bảo vệ** (không bị cướp); chỉ phần vượt mức bảo vệ mới sang #1 → nhiều lần đánh mới hút hết.

## Các phase (duyệt từng phase, ADR-0012)

### H0 — Thu ảnh + đo (không ghi gì vào game)
Cần ảnh 540×960 trên 1 farm, chụp bằng `python main.py --capture <idx>`:
1. Màn thế giới quanh căn cứ farm + dòng tọa độ "#K X:… Y:…" → xác định **"lên 10 ô" là Y−10, X−10 hay cả hai** (bản đồ có thể là lưới chéo).
2. Ô đất trống sau khi chạm (menu "Chuyển thành / Chiếm lĩnh") — đã có ảnh `menu_occupy`, cần thêm màn **chọn quân đoàn / Xuất chinh** sau "Chiếm lĩnh".
3. Hỏi: **nhiều quân đoàn cắm cùng 1 ô được không?** Nếu không → quân đoàn 2..N lấy ô kề (lên 10, rồi lệch ±1).
4. Túi đồ → tab tài nguyên → nút "Dùng" / "Dùng hết" từng gói.

### H1 — Phía farm (chủ dự án duyệt H0 + H1 ngày 03/12, đã làm — chưa chạy thật)

**Đã làm:** `bot/modules/siphon.py` (không nằm trong ORDER), nút web "Hút tài nguyên" (`/api/instance/<idx>/siphon`, `Runner.siphon_now`), tùy chọn máy `siphon.farm`, khối `siphon` trong `config.yaml`, `defense.run` / `shield.run` bỏ khiên khi `siphon_until` còn hạn (trừ ngày chiến tranh; nút "Bật khiên" bấm tay vẫn bật). Màn "Tài nguyên" kiểu mới: thêm ảnh mẫu `common/res_title2` — cũng sửa lỗi `refill_no_list` (hàng trăm ảnh: game đổi tiêu đề "Bổ sung tài nguyên" → "Tài nguyên"). Test: `tests/legacy/test_siphon.py`.

**H0 làm bằng ảnh có sẵn** (03/12 cả 2 chỗ chạy đều bận #1 + #2 nên không bật máy thứ 3): đã có màn "Tài nguyên" (5 tab, nút "Dùng" / nút teal kim cương), bảng số lượng có thanh trượt "3 /445". **Chưa có ảnh**: thanh tài nguyên trên cùng thành phố có mở đúng màn "Tài nguyên" không; nhãn tọa độ khi chạm giữa bản đồ; màn quân đoàn sau "Chiếm lĩnh". Bot tự lưu ảnh `logs/shots/*siphon_*` khi hỏng ở các bước này.

**Cách đến ô trại không dùng hộp nhập tọa độ:** kéo bản đồ 2 lần thử (ngang, dọc) → đo ma trận pixel → ô, rồi kéo tới khi chạm giữa màn đọc ra đúng tọa độ ô trại (vòng kín, chịu được bản đồ lưới chéo).

**Chạy thử #2 (03/12 22:47–23:05, 4 lần):**
- ~~"Lên 10 ô" = Y−10~~ **sai**: ảnh thu quân 23:15 cho thấy trại Y−10 nằm **dưới** căn cứ trên màn → mặc định đổi thành **Y+10** (bản đồ lưới thẳng, kéo 1 px ≈ 0,01875 ô ≈ 53 px/ô). Căn cứ X:218 Y:336 → trại X:218 Y:326, 1 quân đoàn (quân đoàn kia đang thu thập, Hành quân 2/2).
- Thanh tài nguyên mở bảng "Thực phẩm" 4–5 dòng (số dòng thay đổi, có lúc thêm "Chợ Đen") → bot dò nút "Đến" theo màu, OCR chữ dòng, chỉ bấm dòng "Dùng đạo cụ (Tồn kho)"; dòng có chữ mua (Chợ Đen, Mua ở Tiệm) không bao giờ bấm.
- Dùng gói: 14 lần, thanh trượt kéo tới tối đa (vd 44/44), kim loại 307K → 1,5M, thực phẩm 333K → 1,4M, vàng 55K → 210K; kim cương 16451 trước = sau. Một số gói (dòng y≈520) dùng ngay không có bảng số lượng → đã xử lý.
- Lần đo kéo bản đồ thứ 2 ra ma trận vô lý (đọc nhầm nhãn trại) → thêm `plausible_jac`, sai thì dùng `siphon.jac_default`.
- Lần 4: căn cứ #2 có khiên 8h bật khoảng 23:03 **không phải do bot** (không có log Hiệp ước; quan sát 23:02:29 vẫn "chưa bảo hộ") → bot dừng đúng luật.

- 23:15 chủ dự án báo "#2 đã bật khiên, chưa thu quân về" → thu quân tay trên #2 (khung "Hành quân" dòng "Đang đồn trú" → nút quay về → "Xác nhận"), thêm `siphon.maybe_recall`: đầu mỗi lượt ghé, còn quân bot đã cắm mà hết cửa sổ hoặc căn cứ có khiên → thu về (phần đầu H2).

Thiết kế ban đầu:
- Cờ máy **`role: farm`** theo máy (panel máy trên web, `INSTANCE_OPTIONS`); #1 cố định `main`, không bao giờ là farm.
- Module mới `bot/modules/drain.py` (không vào `ORDER`, chỉ chạy qua nút web):
  1. Đọc + lưu tọa độ căn cứ farm (fact `base_xy`), cần 2 lần đọc khớp nhau.
  2. Mở túi → "Dùng" hết gói tài nguyên (lọc chữ: không "Mua", không kim cương).
  3. Tính ô trại = căn cứ + 10 ô lên; đi tới tọa độ; ô không trống → thử ô kề (tối đa 5).
  4. "Chiếm lĩnh" → gửi lần lượt **mọi quân đoàn rảnh** tới khi "Hành quân x/y" đầy.
  5. Ghi `drain_until` = bây giờ + `drain.window_min` (30) → phòng thủ farm bỏ khiên trong khoảng này.
- Web: nút "Hút tài nguyên" trên từng máy farm; khóa khi máy có khiên, thứ 7, hoặc đã có 2 máy chạy.
- Web hiện tọa độ căn cứ farm (`base_xy`) và giờ hết cửa sổ để người chơi nhập vào #1 và đánh tay.
- Test offline trên ảnh H0 + chạy thật 1 lần trên 1 farm, người chơi đánh tay từ #1 để kiểm.

### H1b — Nút tổng (chủ dự án 05/12, đã làm — chưa chạy thật)

Chủ dự án: *"Sẽ có 1 nút tổng trên web, khi bấm vào thì show dialog chọn các instance sẽ phải đăng nhập gửi hết lính ra ngoài. Sau khi làm xong thì cũng bấm nút đó để các instance thu lính vào và làm tiếp vòng lặp."*

- Bỏ tùy chọn máy `siphon.farm` và nút "Hút tài nguyên" trên từng máy; mọi máy trừ tài khoản chính (`siphon.main_idx`) đều chọn được.
- Nút ở đầu trang → hộp chọn máy → `POST /api/siphon {action: start, insts}` → mỗi máy `siphon_phase = go` (state.json), xếp ghé lần lượt (`Runner.run_many`: vòng auto đang chạy → hàng đợi "Chạy ngay"; vòng tắt → một luồng chạy tuần tự, không vượt 2 máy).
- Lần ghé `go`: dùng gói + gửi quân như H1 → `out` (gửi được ít nhất 1 quân đoàn) hoặc hết trạng thái (căn cứ có khiên / ngày chiến tranh / không đọc được tọa độ / không cắm được ô nào).
- `out`: máy **ra khỏi vòng lặp** (`siphon.paused` trong `Runner._auto_ids`), không bật khiên — thay cửa sổ 30 phút. Nút đổi thành "Thu quân về (n máy)".
- Bấm lại → `{action: stop}` → máy `out` thành `back`, máy `go` chưa kịp gửi thì bỏ; lần ghé `back`: thu mọi dòng "Đang đồn trú" về rồi chạy đủ vòng.
- An toàn: ngày chiến tranh mở khi máy đang `out` → máy vào lại vòng, lần ghé thu quân và giữ khiên.

### H2 — Kết thúc cửa sổ
- Farm: gọi quân về (hoặc để hết hạn trại), xóa `drain_until`, phòng thủ bình thường lại.
- Web: lịch sử hút (thời gian, farm, tài nguyên farm trước/sau theo `observe`).

## Câu hỏi còn mở
- "Lên 10 ô" theo trục nào (H0-1)?
- Một ô trại chứa được mấy quân đoàn (H0-3)?
- Cửa sổ 30 phút có đủ không, hay có nút "Xong" trên web để người chơi đóng sớm?
