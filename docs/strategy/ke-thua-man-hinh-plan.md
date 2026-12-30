# Kế hoạch: màn hình, nhiệm vụ, bước kế thừa từ khung chung

> Trạng thái: chủ dự án giao toàn quyền làm theo hướng này 26/12/2026. **Đã làm:** phần đầu cấp 1 (cửa thép, chờ màn yên, kho màn
> lạ xoay vòng, so số trên chấm bằng hình) và cấp 2 (sổ biểu tượng). **Chưa làm:** bộ nhận diện nút / tab chung, cấp 3–5.
> Định hướng của chủ dự án (26/12/2026): game thiết kế hướng đối tượng, nên màn, nhiệm vụ, bước đều kế thừa được.
> Bot phải nhìn tốt hơn, có trí nhớ, biết suy luận, đi từ việc đơn giản tới việc phức tạp dần.

## 1. Số đo làm căn cứ

| Đo | Kết quả |
|---|---|
| Chấm đỏ, 3 ngày 23–25/12 | 45,4 giờ máy, 40 % tổng thời gian các bước |
| Chấm đỏ loại `generic` | 3.597 dòng log, 2.821 (78 %) "không làm được gì" — gồm cả lần bỏ qua ngay dưới 1 giây, nên không dùng để đo giờ |
| Icon cây thông (đo bằng cú chạm thật, bảng `exp`) | 24/12: mở 631 lần, 454 phút, 47 lần có thưởng; 25/12 sau luật nghỉ 60 phút: 191 lần, 109 phút |
| Số trên chấm so với lần thấy trước, 417 cặp ảnh 24–25/12 | nhận lại đúng biểu tượng 415 (99,5 %); số y nguyên 380 (91 %) |
| Chấm đỏ giả trên thành phố (mái bệnh viện, thùng hàng, quả dưa), 4.337 chấm trên 330 ảnh | 348 chấm giả; luật đĩa tròn `badges.is_badge` loại đúng cả 348, giữ cả 3.989 chấm thật |
| Kho màn lạ `logs/unknown` | đầy 300 ảnh từ 28/11, từ đó không lưu thêm |
| Nhận diện lại 300 ảnh đó bằng code hiện tại | 218 ảnh là màn đã biết; 82 ảnh còn lạ |
| 82 ảnh còn lạ | khoảng một nửa là cửa thép đang đóng / mở; còn lại nhiều khung mờ, màn hình LDPlayer, màn chuyển chương |
| Nút màu tìm được trên 80 ảnh bảng / popup | 22 ảnh có, chữ đọc hay sai ("tang cap ane", "din gethy") |

Kết luận: kho màn lạ phần lớn không phải màn mới mà là **khung chụp giữa lúc chuyển cảnh**. Học từ kho này là học sai.
Mắt nhìn thành phần chung còn yếu, nên phải sửa mắt trước khi cho bot suy luận.

## 2. Khung kế thừa

**Màn hình.** Mỗi loại cha biết sẵn cách nhận ra, đọc, đóng và biết khi nào màn đã yên. Loại con chỉ khai phần khác.

| Loại cha | Có sẵn | Loại con |
|---|---|---|
| Chuyển cảnh | chỉ chờ, không chạm, không lưu | cửa thép, chuyển chương, đang tải, khung mờ |
| Popup | nút đóng, nút xác nhận, chạm ra ngoài | nhận thưởng, mở khóa, thiếu tài nguyên, gói trả phí |
| Bảng có tab | hàng tab, chấm đỏ trên tab, nút lùi | Phúc lợi, Hoạt động, Liên minh, sự kiện mùa |
| Danh sách có nút | dòng, nút của từng dòng, tiến độ x/y | nhiệm vụ ngày, Chương, thư |
| Màn quân đoàn | tab đội, tướng, lực chiến, Xuất chinh | thu thập, phản quân, Tình báo, Chiến dịch |
| Bản đồ | tọa độ, mũi tên mục tiêu, hành quân x/y | thế giới, thành phố |

**Nhiệm vụ.** Mỗi loại cha có điều kiện trước, thao tác và **bằng chứng đã xong**.

| Loại cha | Bằng chứng đã xong |
|---|---|
| Nhận quà | bảng thưởng hiện, hoặc số trên chấm giảm |
| Gửi quân | "Hành quân x/y" tăng |
| Chạy hàng chờ | hàng chờ x/y tăng hoặc có đồng hồ mới |
| Đánh | màn thắng / thua |

Ghép từ thành phần nhỏ, không viết lại các bước đang chạy tốt. Bước cũ chỉ chuyển sang khung mới khi khung mới cho kết quả
bằng hoặc hơn trên cùng ảnh đã lưu.

## 3. Các cấp độ

Chỉ lên cấp khi cấp dưới đạt mốc.

| Cấp | Bot làm được | Mốc để lên cấp |
|---|---|---|
| 1. Nhìn đúng | Phân biệt màn yên với chuyển cảnh; tìm nút, tab, chấm đỏ, số trên chấm; kho màn lạ xoay vòng, bỏ trùng | ≥ 95 % thành phần đúng trên bộ ảnh có nhãn; < 5 % ảnh trong kho là chuyển cảnh |
| 2. Nhớ | Sổ theo hình biểu tượng: số trên chấm, nhận được gì, tốn bao lâu, khi nào đáng mở lại | mở vô ích loại `generic` từ 78 % xuống dưới 30 %, số quà nhận không giảm |
| 3. Việc một thao tác | Gặp màn mới: xếp vào loại cha, chỉ nhận quà miễn phí rồi đóng | 0 lần chạm nút trả phí; ≥ 80 % màn mới thoát ra được |
| 4. Việc nhiều thao tác | Ghép chuỗi: mở tab → nhận → đóng, hoặc chọn đội → kiểm tra → gửi | ≥ 90 % chuỗi có bằng chứng đã xong |
| 5. Suy luận mục tiêu | Thiếu điều kiện thì tự đặt việc con: nhà chính thiếu dầu → tìm mỏ dầu → hẹn giờ về → nâng | đo khi tới cấp này |

Cấp 5 đã có mầm ở kế hoạch nhà chính (nhớ số tài nguyên cần) và thu thập (`gather.need_first`): gom lại thành một cơ chế chung.

## 4. Máy học dùng ở đâu

- **Mắt (cấp 1):** nếu màu + ảnh mẫu không đạt mốc, huấn luyện bộ nhận diện nhỏ cho nút / tab / chấm đỏ / nút đóng từ ảnh của
  chính bot. Nhãn ban đầu lấy từ ảnh mẫu đã khớp, phải xem lại một phần bằng mắt.
- **Trí nhớ (cấp 2):** thống kê theo biểu tượng, chưa cần mô hình.
- **Chọn việc (cấp 4–5):** điểm = giá trị / thời gian, học từ kết quả từng tài khoản.

## 5. Giới hạn giữ nguyên

- Không nút kim cương, mua, nạp, nút không đọc được chữ ở màn mới. Ngoại lệ khiên theo ADR-0008.
- Máy học không chặn từng cú chạm trong một bước (chủ dự án 29/11). Trí nhớ cấp 2 chỉ quyết định **có mở lại biểu tượng không**.
- Khiên, thứ tự bước và tài khoản không đổi.

## 6. Làm trước

Cấp 1 và cấp 2. Riêng trong cấp 2, icon sự kiện không tắt chấm (cây thông) làm đầu tiên vì tốn giờ máy nhiều nhất.

## 7. Đo ngày 29/12/2026

- **Số quà** (lần nhận làm màn hình đổi, mỗi tài khoản cũ mỗi ngày): 23/12 54,8 · 24/12 50,4 · 25/12 66,4 · 26/12 41,2 (ngày
  chiến tranh, 5 tài khoản) · 27/12 47,7 · 28/12 64,4. Quà không giảm.
- **Mở chấm đỏ `generic` vô ích:** 25/12 84 % · 27/12 35 % · 28/12 65 % (số lần: 1.113 → 75 → 109). Chưa đạt mốc 30 %; hơn nửa
  số lần vô ích của 28/12 là "Quà đăng nhập" bị nhận nhầm, đã sửa cùng ngày.
- **Nút và tab chung** ([bot/widgets.py](../../bot/widgets.py)), 101 ảnh không dùng khi chỉnh: 25 hàng tab tìm ra đều đúng; nút
  khoảng 95 % đúng (xem bằng mắt). Còn thiếu: hàng tab chữ mờ ở màn đội hình chiến dịch, tab nhỏ (loại lính, quân đoàn), nút
  "Hủy" đỏ trên bản đồ, nút giá kim cương. Còn nhầm: khung vàng trong báo cáo chiến đấu.
- **Đã gắn:** quét tab Phúc lợi / Hoạt động / Lễ hội theo tên ([bot/tabbook.py](../../bot/tabbook.py)); màn lạ mở từ chấm đỏ thì
  vào từng tab có chấm đỏ, chỉ nhận nút "Nhận". Các bước khác giữ cách nhận nút cũ.

## 8. Cấp 5 bắt đầu (31/12/2026)

Đo trên 7 ngày dữ liệu thật, phát lại chỉ đọc, **chưa chạy thật**.

| Chỗ suy luận kém | Số đo | Đã làm | Kết quả phát lại |
|---|---|---|---|
| Agent cuối lượt thử lại việc vừa hỏng nhiều lần | ~5,7 giờ máy cho các lần hỏng; sau 12 lần hỏng liền chỉ còn ~2 % làm được | Nhân điểm với khả năng làm được (`experience.py`) | Bỏ 1.571/2.286 lần hỏng (69 %), mất 8/262 lần làm được |
| Tin ngay số tài nguyên đọc sai | 41 lần sai rõ | Đối chiếu số cũ (`belief.py`), nới ô đọc | Kim cương: 32/219 ảnh từ thiếu thành đủ 6 chữ số, còn lại không đổi |
| Đi lấy loại đang thừa khi loại kia gần cạn | 166/1.212 đội (14 %) | Suy ra loại nghẽn (`shortage.py`) | Đổi loại mỏ ở khoảng 137–159/1.209 lần gửi |

- Tham số của phần kinh nghiệm được chọn trên chính dữ liệu phát lại, nên kết quả chạy thật có thể kém hơn.
- Huấn luyện không áp dụng: mỗi lần hỏng chỉ mất ~1 giây mà bỏ đi thì mất khoảng 9 mẻ lính.
- Luật "tụt quá xa so với lần trước thì nghi" đã thử và bỏ: sai 51/67 lần, vì farm tiêu thật vài triệu về gần 0.
- Chưa làm: nhà chính của farm đứng yên 150–190 giờ, phần lớn vì thợ đang bận.
