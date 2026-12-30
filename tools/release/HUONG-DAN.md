# AOW-BOT — hướng dẫn cài đặt và sử dụng

Bot farm cho **Age of Warpath** chạy trên **LDPlayer 9**, điều khiển qua trang web trên máy bạn. Bản này không cần cài Python hay Tesseract.

## 1. Cần có trước

- Windows 10 hoặc 11, 64 bit.
- **LDPlayer 9** đã cài, đã tạo ít nhất 1 máy ảo.
- Trong máy ảo: game **Age of Warpath bản Việt Nam** (`com.ageofwarpath.globalwarzone.vn`), ngôn ngữ tiếng Việt. Ảnh mẫu của bot cắt từ bản 2.5.16; bản khác hoặc ngôn ngữ khác thì bot nhận màn không đúng.

## 2. Cài đặt

1. Giải nén vào thư mục **không có khoảng trắng và không có chữ tiếng Việt có dấu**, ví dụ `C:\AOW-BOT`. Đừng đặt trong `Program Files` (bot cần ghi file cạnh chương trình).
2. Mở `config.yaml` bằng Notepad, sửa hai dòng đầu cho đúng nơi cài LDPlayer:

   ```yaml
   ldplayer:
     ldconsole: 'D:\LDPlayer\LDPlayer9\ldconsole.exe'
     adb: 'D:\LDPlayer\LDPlayer9\adb.exe'
   ```

3. Cũng trong `config.yaml`, dòng `instances` là số của các máy LDPlayer bot sẽ chạy. Máy đầu tiên là `0`; chạy hai máy thì ghi `instances: [0, 1]`.
4. Cấu hình máy ảo: **540×960, DPI 240, bật gỡ lỗi ADB** (Cài đặt → Khác → "Gỡ lỗi ADB" → "Mở kết nối cục bộ"). Nếu máy ảo đang tắt, bot tự sửa ba mục này trước khi bật.

## 3. Chạy

| Nhấp đúp | Tác dụng |
|---|---|
| `AOW-BOT.exe` | Mở trang quản lý http://localhost:8080. Chưa máy nào chạy cho tới khi bạn bấm **Bắt đầu vòng auto**. |
| `Chay-tu-dong.bat` | Mở trang và chạy auto ngay các máy đang bật auto. |
| `Mo-web-LAN.bat` | Như trên, và cho điện thoại / máy khác cùng mạng mở trang. |

Cửa sổ màu đen phải **để mở** trong lúc bot chạy; đóng nó là tắt bot. Muốn dừng an toàn thì bấm **Dừng** trên web trước (bot dừng sau bước đang làm).

Lần đầu Windows có thể hiện "Windows protected your PC" vì file chưa ký số: bấm **More info → Run anyway**.

## 4. Dùng trang quản lý

- **Tab Máy:** trạng thái, tài nguyên, lực chiến, quân đang đi, lỗi gần nhất. Bấm nút cài đặt trên từng máy để bật/tắt auto, từng bước, và tuỳ chọn tướng / tình báo / phản quân.
- **Tab Tuỳ chọn:** huấn luyện, khiên và kim cương, lịch chạy, số máy chạy cùng lúc.
- **Máy LDPlayer:** chọn máy chạy tài khoản, chỉnh cấu hình máy đang tắt, chép máy mới.
- **Thêm tài khoản:** nạp nhiều tài khoản dùng chung một máy (xem mục 6).

Trước khi chạy auto lâu, đọc mục **Kim cương** ở tab Tuỳ chọn: bot có thể mua khiên bằng kim cương khi bị tấn công và trong ngày chiến tranh.

### Mở từ điện thoại (mạng LAN)

Chạy `Mo-web-LAN.bat`, mở địa chỉ `http://<IP máy chạy bot>:8080` in trong cửa sổ đen. Tên đăng nhập gõ gì cũng được, mật khẩu nằm trong `data\web_password.txt` (tự sinh lần đầu). Khi Windows hỏi tường lửa, chỉ cho phép mạng **Private**. Không mở cổng này thẳng ra Internet.

## 5. Kiểm tra khi có sự cố

Mở PowerShell trong thư mục AOW-BOT:

```powershell
.\AOW-BOT.exe --check
```

```powershell
.\AOW-BOT.exe --once --only 0
```

```powershell
.\AOW-BOT.exe --capture 0
```

Lần lượt: liệt kê ảnh mẫu còn thiếu; chạy 1 lượt máy 0 không mở web; chụp màn hình máy 0 vào `logs\`.

| Hiện tượng | Cách xử lý |
|---|---|
| "khong thay ldplayer.ldconsole" | Sửa đường dẫn trong `config.yaml` (mục 2). |
| "Cong 8080 dang co web khac chay" | Đóng cửa sổ bot cũ, hoặc chạy `.\AOW-BOT.exe --port 8090`. |
| Bot không đọc được số, không bấm được | Kiểm tra máy ảo đúng 540×960 / DPI 240, game tiếng Việt, đường dẫn cài không có dấu. |
| Game không mở | Mở LDPlayer, xem máy ảo có game bản Việt Nam chưa. |

Nhật ký: `logs\bot-YYYYMMDD.log`. Ảnh lúc lỗi: `logs\shots\`.

## 6. Nhiều tài khoản trên một máy ảo

**Tài khoản khách của game nằm ngay trong dữ liệu ứng dụng. Gỡ game, xoá dữ liệu ứng dụng hoặc xoá máy ảo khi chưa lưu tài khoản là mất tài khoản vĩnh viễn.**

- Cần bật **root** cho máy ảo (Cài đặt → Khác → Root).
- Bot lưu bản sao định danh ở **hai thư mục trên hai ổ đĩa**, khai trong `config.yaml` → `accounts.dirs`. Máy không có ổ `D:` thì đổi thư mục thứ hai. Kho này **không mã hoá**: ai lấy được là vào được tài khoản.
- Cách làm: bấm **Thêm tài khoản** trên web, làm theo hướng dẫn trên màn hình.
- Công cụ dòng lệnh: `.\AOW-BOT.exe tool accounts list`.

## Phần bot đã học sẵn

Thư mục `kien-thuc\` chứa những gì bot học được về **game**: lịch sử chạm và ảnh nút, mẫu nhận màn hình, loại màn đã dạy, hình tướng, kết quả các trận lái quân. Không có gì gắn với tài khoản.

Lần chạy đầu, nếu chưa có `data\memory.db`, bot nạp thư mục này vào. Đã có bộ nhớ riêng thì bot giữ của bạn. Lịch sử chạm chỉ được dùng trong 14 ngày; sau đó bot dùng những gì tự học trên máy này.

Phần bot nhớ riêng từng tài khoản (cấp nhà chính, giờ khiên, node nghiên cứu, tướng đã thua phản quân, giờ thu mỏ) không kèm theo; bot tự đọc lại sau vài lượt ghé.

## 7. Chuyển bot đang dùng sang bản này

Bản release không kèm tài khoản hay cài đặt nào. Để giữ nguyên những gì đang chạy (làm **trước** khi chạy bản release lần đầu):

1. Dừng bot cũ.
2. **Chép** (không di chuyển) thư mục `data\` và `backups\` của bản cũ vào thư mục bản release.
3. Chép `config.yaml` cũ đè lên `config.yaml` mới, rồi đổi dòng `tesseract_cmd` thành `'tesseract\tesseract.exe'`.
4. Chạy bản release. Không chạy bản cũ và bản mới cùng lúc.

Khi lên bản release mới: giữ lại `data\`, `backups\`, `logs\`, `config.yaml` của bản đang dùng.
