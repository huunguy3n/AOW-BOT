# Bộ hội thoại nhiều nhân vật cho kênh Liên minh — phân tích và kế hoạch

Ngày 30/12/2026. Yêu cầu gốc: "AOWBot Multi-character Conversation Engine".

**Trạng thái (30/12, đã duyệt Q1–Q4 theo đề xuất):** M0–M4 đã làm; M5 xong: 101 chủ đề, 5.000+ câu trong `hoi_dap` (viết trong ngày, chưa ai đối chiếu từng câu với game). **Chưa chạy thật.**

Khác với bản đề xuất bên dưới:
- Kiểu của câu đáp ghi trong `kieu_dap` {câu: kiểu} thay vì đổi câu thành đối tượng, để mã cũ vẫn đọc được.
- Không thêm `tinh_chat` riêng: mức hài / cà khịa / thân thiện / cạnh tranh chính là trọng số trong `phong_cach`.
- Ngôn ngữ giữ `tieng` một giá trị (bạn chốt), không có tỷ lệ theo tài khoản.
- Không có câu dự phòng theo chủ đề: tin không khớp thì mở chuyện khác hoặc im.
- Chuyện ngoài game nằm ở `chat/tam_tat/` (bản trước khi đổi: `chat/tam_tat/truoc-30-12/`).

## 1. Hiện trạng

| Phần | Nơi | Đang làm gì |
|---|---|---|
| Kho câu | `chat/` + [bot/chat_lines.py](../../bot/chat_lines.py) | 52 chủ đề dạng `hoi_dap` (mỗi câu hỏi có câu đáp riêng), `meo.json`, `noi_tiep.json` (nối tiếp theo từ khóa), tự nạp lại, hộp thư nhập `chat_lines.json` |
| Tính cách | `chat/tinh_cach.json` | 19 tài khoản (#0–#17 và #1): quê, một ngôn ngữ, mô tả 1 dòng, 8–12 câu riêng (Maxxx 98), chủ đề hay hỏi, câu người khác đáp lại (`dap`) |
| Chọn câu | [bot/modules/chat.py](../../bot/modules/chat.py) | Được tag thì trả lời → nối tiếp tin gần nhất (`follow_up`) → tự mở chuyện (`opener`) |
| Đọc / gửi | cùng file | OCR bong bóng tin → `(người gửi, nội dung, giờ)`; gõ chữ, đọc lại ô nhập đúng mới bấm "Gửi" |
| Kích hoạt | [bot/modules/reddots.py](../../bot/modules/reddots.py) | Khi bước chấm đỏ quét thật, tối đa 1 tin / lượt ghé |
| Lịch sử | `memory.db` (facts) | `chat_used` 110 câu, `chat_answered` 40 tin, theo từng tài khoản |
| Kiểm thử | `tests/legacy/test_chat*.py` | 74 test, chạy 30/12: đạt cả 74 |

Số đo dữ liệu: 531 câu hỏi (không trùng), 962 câu đáp, 1.436 câu khác nhau (57 lần trùng), khoảng 68 % tiếng Việt, không câu nào quá 60 ký tự hay có `@`.

Số đo chạy thật (log): 29/12 gửi 191 tin (61 trả lời, 15 lần hỏng); 30/12 gửi 255 tin (131 trả lời, 246 câu khác nhau, 0 lần hỏng, 118 lần không tìm được câu hợp).

### Ràng buộc tích hợp (quyết định kiến trúc)

- **Không chọn được người đáp.** Mỗi lúc chỉ 2 máy chạy, 18 tài khoản chia nhau; "B đáp A" xảy ra khi B tới lượt ghé, có thể sau A nhiều giờ. Vì vậy mọi quyết định đặt ở phía **người đang đọc**: ai vừa nói → mình đáp thế nào. Không lập kịch bản A → B trước.
- **Chỉ thấy các tin đang hiện trên màn**, qua OCR (có lỗi dấu, lỗi chữ).
- **Kênh có người chơi thật.** Câu bot nói là câu người thật đọc.
- **Liên minh khác nhau:** LSS (S32) 10 tài khoản MF001–MF010; Wee (S48) 7; New 1 (#17); LSB 1 (Maxxx). Quan hệ chỉ có nghĩa trong cùng liên minh.

## 2. Phân tích khoảng cách

| Yêu cầu | Hiện có | Thiếu |
|---|---|---|
| Tính cách bền | Có (mô tả + câu riêng) | Mức độ hài / cà khịa / nói nhiều; chủ đề cấm |
| Phong cách theo ngữ cảnh | Không | Toàn bộ |
| Quan hệ | Chỉ "cùng liên minh" và `dap` | Loại quan hệ, ảnh hưởng tới cách đáp |
| Đáp đúng chủ đề | Khớp câu hỏi (`answers`) hoặc từ khóa (`related`) | 118 lần/ngày không khớp; đáp chéo tiếng thiếu câu |
| Song ngữ | Mỗi tài khoản 1 tiếng | Tỷ lệ cấu hình được |
| Chống lặp | Theo từng tài khoản | Lịch sử chung liên minh, giãn chủ đề, giãn cặp, câu gần giống |
| Chống vòng lặp | 1 tin / lượt, `recent_min`, 40 % nối tiếp bạn | Trần số lượt một chuỗi, trần tin / ngày |
| Kiểm dữ liệu | Bỏ câu dài / `@` / link | Trùng toàn cục, câu ngoài game, cặp thiếu câu đáp |
| 100 chủ đề × 50 câu | 52 chủ đề, ~1.436 câu | Phần lớn nội dung game còn phải viết |

### Lỗi đang chạy thật (tìm thấy khi khảo sát)

So tên bằng `SequenceMatcher ≥ 0,8` coi `MF006` và `MF001` là một người (đúng 0,8). Bot gọi nhầm "MF001 ơi" / "MF001, …" khi đang đáp MF004–MF007 (nhiều dòng trong log 30/12). Quan hệ giữa nhân vật không làm được nếu chưa sửa. Sửa: chọn tên **giống nhất**, và tên chỉ khác chữ số thì phải trùng đủ chữ số.

## 3. Chỗ yêu cầu mới ngược với quyết định cũ — cần bạn chốt

| # | Yêu cầu mới | Đang chạy | Đề xuất |
|---|---|---|---|
| Q1 | Chỉ nói chuyện Age of Warpath | 23/52 chủ đề đời thường (cà phê, phim, du lịch…), khoảng 59 % số câu; câu riêng nhiều nhân vật cũng vậy (30/12 bạn vừa cho thêm) | Theo yêu cầu mới: chuyển sang thư mục bot không đọc (không xóa), viết lại câu riêng bằng chuyện game. Hệ quả: kho tạm còn khoảng 600 câu, **lặp nhiều hơn** cho tới khi viết đủ (M5). Vì vậy chỉ cất khi M5 đã bù |
| Q2 | B được "tag" bằng cơ chế chat | 29/12 bạn bỏ tag "@tên" | Giữ không tag; chỉ gọi tên khi đáp tin không phải mới nhất |
| Q3 | Việt 50 / Anh 50, được đáp chéo tiếng | Mỗi tài khoản 1 tiếng; 13 Việt, 5 Anh (cộng Maxxx Việt) | Giữ mỗi tài khoản 1 tiếng (đáp chéo tự xảy ra). 50 % là tỷ lệ **kho câu**; muốn 50 % tin gửi thì đổi thêm vài tài khoản sang `en` |
| Q4 | Cà khịa, khoe sức mạnh, rủ phối hợp | Đã gỡ câu kêu cứu / rủ đánh / hứa đem quân vì người thật tưởng thật | Cà khịa chỉ nhắm tài khoản bot; người thật chỉ nhận câu trung tính; không có câu hứa hành động |

Không đổi: không bịa cơ chế game, giá, lịch; bot không nói mình là người khi được hỏi.

## 4. Kiến trúc đề xuất

Không dựng 13 lớp. Thêm một module luật thuần, giữ nguyên phần đọc / gửi.

```
chat/ (dữ liệu)  ──> bot/chat_lines.py (nạp, kiểm, tìm câu)          = Topic/Dialogue/Character/Relationship repository + Validation
                          │
màn hình ──> modules/chat.py (OCR, gửi, memory.db)                    = ConversationHistory + adapter
                          │  (tin đang thấy, hồ sơ, quan hệ, lịch sử, cấu hình, rng)
                          v
             src/aowbot/domain/chat_pick.py (hàm thuần)               = Engine, ResponseMatcher, LanguageSelector,
                          │                                             RepetitionGuard, CooldownManager, Fallback
                          v
             Decision(câu | None, loại, phong cách, đáp ai, lý do)    -> log lý do, rồi gửi
```

Luồng chọn: (1) lọc tin còn mới, chưa ai đáp → (2) xếp ưu tiên: tag mình > người thật > bot → (3) kiểm trần và cooldown → (4) xác định chủ đề của tin → (5) chọn phong cách → (6) lấy ứng viên **cùng cặp hỏi–đáp / cùng chủ đề** → (7) lọc tiếng, câu đã dùng, câu gần giống → (8) bốc theo trọng số → (9) không còn ứng viên: câu dự phòng đúng chủ đề, không có thì **im**.

Quan hệ và phong cách chỉ đổi **trọng số** trong tập đã đúng chủ đề, không bao giờ mở rộng tập đó.

## 5. Mô hình dữ liệu (đều tùy chọn, thiếu thì như hiện nay)

Nhân vật — thêm vào `chat/tinh_cach.json`:

```json
{"so": 3, "ten": "MF003", "tieng": "vi",
 "tinh_chat": {"hai": 0.8, "ca_khia": 0.5, "noi_nhieu": 0.6, "than_thien": 0.7, "hieu_thang": 0.3},
 "phong_cach": {"hai": 5, "ca_khia": 2, "binh_thuong": 2, "phan_ung": 1},
 "cam_chu_de": [], "emoji": 0.1}
```

Chỉ giữ chỉ số làm đổi được việc chọn câu. "Tự tin", "từ vựng riêng" thể hiện bằng câu riêng, không thêm số. `noi_nhieu` = xác suất nói khi tới lượt.

Quan hệ — file mới `chat/quan_he.json`, một chiều (A nhìn B):

```json
{"loai": {"ban_than": {"ho_tro": 2, "binh_thuong": 2},
          "ky_phung": {"canh_tranh": 3, "ca_khia": 2},
          "thay_tro": {"chien_thuat": 3, "ho_tro": 2}},
 "cap": [{"tu": 3, "toi": 0, "loai": "ca_khia_quen", "do_manh": 0.8}]}
```

Câu — thêm tùy chọn trong `hoi_dap`; câu viết dạng chuỗi như cũ vẫn chạy:

```json
{"hoi": "Lại nâng nhà chính, kho còn gì không?", "kieu": "ca_khia",
 "dap": [{"c": "Còn mỗi niềm tin", "kieu": "hai"},
         {"c": "Kho rỗng là kho đã được dùng đúng", "kieu": "chien_thuat"},
         "Còn chút dầu thôi"]}
```

`import_file` hiện bỏ trường lạ khi gộp, phải giữ `kieu`. Định dạng nhập (`_huong_dan`, `chao_chung`, `tra_loi_chung`, `tra_loi_nguoi_choi`, `chu_de`) không đổi.

Trạng thái — trong `memory.db`, không đổi lược đồ: `chat_log` mỗi tài khoản (giờ, chủ đề, câu hỏi, câu gửi, đáp ai, độ sâu chuỗi). Lịch sử liên minh = gộp của các tài khoản cùng server + liên minh (như `friends()` đang làm). Hai máy gửi cùng lúc dùng khóa trong tiến trình.

## 6. Chọn ngôn ngữ, chống lặp, giới hạn

Ngôn ngữ: `tieng` = `vi` | `en` | `{"vi": 0.7, "en": 0.3}`. Đáp chéo tiếng cần mỗi câu hỏi có câu đáp ở cả hai tiếng — thành luật kiểm dữ liệu.

Cấu hình mới dưới `chat:` trong `config.yaml` (không đưa lên web):

| Khóa | Mặc định đề xuất | Ý nghĩa |
|---|---|---|
| `phrase_window` | 110 | số câu gần nhất không dùng lại (cả liên minh) |
| `topic_gap` | 4 | chủ đề không lặp trong N tin gần nhất của liên minh |
| `pair_gap_h` | 3 | A đáp B xong, nghỉ N giờ |
| `thread_max` | 3 | một chuỗi bot–bot tối đa N tin |
| `daily_max` / `ally_daily_max` | 20 / 150 | trần tin mỗi ngày |
| `near_dup` | 0.9 | độ giống coi là trùng (sau khi bỏ dấu câu, chữ hoa) |

Người chơi thật tag: luôn được đáp, không tính cooldown cặp.

Lỗi: dữ liệu sai → bỏ đúng mục đó và log tên file, lý do; file hỏng → giữ bản đang có; engine lỗi → không chat, không ảnh hưởng bước chấm đỏ.

## 7. Các mốc (mỗi mốc duyệt riêng)

| Mốc | Việc | Xong khi |
|---|---|---|
| M0 | Sửa lỗi gọi nhầm tên; `tools/chat_lines.py check` (trùng, >60, `@`, link, thiếu câu đáp theo tiếng) | test tên MF001–MF010; lệnh check chạy trên kho thật |
| M1 | Chuyển logic chọn sang `chat_pick.py`, **không đổi hành vi** | 74 test cũ đạt, phát lại cùng seed ra cùng câu |
| M2 | Lịch sử liên minh, cooldown, trần chuỗi / ngày | mô phỏng 7 ngày không vi phạm trần |
| M3 | Chỉ số tính cách, phong cách, quan hệ | mô phỏng 1.000 lượt: phân bố khác nhau rõ giữa nhân vật |
| M4 | Đáp chéo tiếng, câu dự phòng theo chủ đề | tỷ lệ "không khớp" giảm so với 118/ngày |
| M5 | Nội dung: 100 chủ đề × 25 mở + 25 đáp, theo đợt 10 chủ đề; cất chủ đề đời thường (Q1) | qua check; bạn đọc duyệt từng đợt |

Chuyển đổi: mọi trường mới tùy chọn; không đổi số tài khoản; tắt `chat.talk` là về gửi câu đơn giản; mỗi mốc một commit để quay lại được.

## 8. Kiểm thử

- **Tính cách:** cùng đầu vào, MF001 và MF003 ra phân bố phong cách khác nhau; nhân vật không nhận câu thuộc chủ đề cấm.
- **Quan hệ:** đổi quan hệ đổi phân bố; mọi câu chọn vẫn thuộc tập đúng chủ đề.
- **Hội thoại:** câu đáp thuộc đúng cặp của câu mở; không có câu hợp thì dự phòng hoặc im.
- **Ngôn ngữ:** vi, en, chéo hai chiều; tỷ lệ cấu hình ra đúng trên mẫu lớn.
- **Lặp:** không gửi lại câu trong cửa sổ; không lặp cặp mở–đáp; tôn trọng cooldown; hai bot đọc nhau dừng ở `thread_max`.
- **Tương thích:** kho hiện tại nạp được; thiếu trường mới chạy như cũ; dữ liệu sai bị từ chối có log.
- **Chạy thật:** một ngày, đếm tin, câu khác nhau, không khớp, gọi nhầm tên.

## 9. Hội thoại mẫu (viết tay để duyệt giọng, chưa phải đầu ra của engine)

Liên minh LSS, chủ đề nâng nhà chính:

> **MF001** (điềm đạm): Nâng nhà chính thì gom đủ rồi hẵng bấm
> **MF003** (cây hài): Đủ rồi đó, giờ thiếu mỗi cái kho
> **MF005** (đi mỏ, en): Send your legions to the mines first
> **MF002** (ham ăn): Kho rỗng nhìn như bát cơm hết
> **MF010** (cú đêm, en): I upgrade at night and regret at dawn

Liên minh Wee, chủ đề đấu trường:

> **kririr9k** (hiếu thắng): Đấu trường hôm nay ai dám hơn mình?
> **nakedevil** (nói ngược, en): Bold words for a three-fight day
> **krir9s** (ít nói): Đánh xong rồi nói
> **Booboo99** (vui vẻ, en): Good luck, you two, make it a fun one
> **Simmer** (thư thái, en): Win or lose, the tea is still warm

Chiến thuật, hai tiếng:

> **MF008**: Đội hình này nhìn hơi căng đấy
> **MF005**: Check the power numbers before you march
> **MF007** (lo xa): Bật khiên trước rồi muốn bàn gì thì bàn

(Câu "tea is still warm" là giọng đời thường; nếu chốt Q1 chặt thì đổi thành câu trong game.)
