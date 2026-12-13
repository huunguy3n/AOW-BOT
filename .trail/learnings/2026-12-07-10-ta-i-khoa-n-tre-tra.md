---
title: "10 tài khoản trên 1 máy: chỉ đổi file định danh là đủ, đã thử thật"
author: Trần
date: 2026-12-07
branch: main
cost: { minutes: 142, tokens: 511214 }
id: l-d8281406
scope: repo
status: active
replaces: l-8b7cb374
src: agent
touches:
  - poc/slot.sh
  - poc/ident.sh
  - docs/account-manager/Phase1-PoC-Results.md
  - bot/accounts.py
  - tools/accounts.py
  - tests/legacy/test_accounts.py
  - config.yaml
  - bot/device.py
  - bot/runner.py
  - bot/build.py
---

## Decided
Chủ dự án (07/12/2026): chỉ cần giữ và đổi thông tin định danh, tiến trình chơi nằm trên máy chủ game; mỗi lượt chơi 5-10 phút, tài khoản ổn định còn ít hơn. Đừng tính năng lực theo độ dài lượt ghé trong log cũ.
Đã thử thật trên máy #0 ngày 07/12: xóa riêng file định danh thì game tạo tài khoản khách mới sau ~13 giây; chép lại riêng file đó thì vào đúng tài khoản cũ (đổi file 3 giây).
Chủ dự án duyệt 07/12/2026. Bộ đổi chỉ thay file định danh, không tự bật/tắt root (phải khởi động lại máy), từ chối ghi đè tài khoản chưa có trong kho. Chạy thật trên #0 với 2 tài khoản đã chơi lâu: 6/6 đúng, 2-4 giây mỗi lần.
Chủ dự án duyệt 07/12/2026 nối bộ đổi vào bot. Giữ số cũ làm mã tài khoản (trí nhớ, tùy chọn, web không phải chuyển dữ liệu); chỉ lệnh bật/tắt máy và địa chỉ ADB dùng số máy. Đổi định danh hỏng thì bỏ lượt, không mở game. Mặc định tắt. Bộ đổi không tự bật/tắt root (phải khởi động lại máy).
Chủ dự án cho phép 07/12/2026: bot tự bật root cho máy dùng chung, chỉ khi máy đã tắt hẳn, không đụng máy khác. Lý do: LDPlayer xóa cấu hình máy #0 (root, độ phân giải, adbDebug) sau 2/6 lượt ghé khi chạy thật; trước đó lượt kế bị bỏ vì không có root.
Số tài khoản giữ nguyên làm khóa trí nhớ và tùy chọn, chỉ lệnh bật/tắt máy và địa chỉ ADB dùng số máy. Chỉ đổi file định danh là đủ; đổi hỏng thì không mở game. Tính năng mặc định tắt.
Chủ dự án cho phép 07/12/2026: nhiều tài khoản trên 1 máy bằng đổi file định danh; bot tự bật lại root khi máy đã tắt hẳn (LDPlayer xóa cấu hình máy #0 sau 2/6 lượt, chưa rõ nguyên nhân). Số tài khoản giữ nguyên làm khóa, chỉ máy chạy là đổi. Mặc định tắt. Phần nhận quà cuối lượt cũng phải tôn trọng giới hạn giờ.
Eleven accounts share two emulators: even account numbers on one, odd (including the owner main) on the other. Shared emulators stay on between visits and visits have no time cap: the owner wants the bot to run as before, just without constant boot and shutdown. The account number stays the key for memory and settings.

In the code: config.yaml accounts.hosts / accounts.members (empty members = off), bot/accounts.py vm_of, bot/runner.py run_account. Only the guest identity file is swapped.
Farm accounts stop the main building at level 19 (enough for three marches); the main account keeps 30. New accounts run the tutorial step first in a visit: before, they waited about eight minutes while the bot tried to reach a city they did not have yet.

In the code: config.yaml build.hq_max_level and hq_max_level_by_account, bot/build.py hq_capped, bot/runner.py newbie / tutorial_first.
Owner answered the open question: during the tutorial step of a new account (main building unknown or below 8), fight the territory rebel even with no clear-win prediction, because skipping it paused the whole tutorial for six hours. Everywhere else the clear-win rule stays.

In the code: bot/modules/tutorial.py _rebel_any_pred, bot/modules/expand.py _gated_fight any_pred.

## Watch out
Mới thử 1 vòng, chưa đổi nhiều lần giữa 2 tài khoản đã chơi lâu. Lấy file qua "adb exec-out su -c cat" bị đổi xuống dòng thành CRLF, sai checksum.
In the code: shared_prefs/<pkg>.v2.playerprefs.xml; poc/slot.sh; poc/ident.sh; docs/account-manager/Phase1-PoC-Results.md mục 9.
Máy bật root hiện thông báo "Superuser granted to Shell" ở phần dưới màn mỗi lần gọi su: khi nối vào bot phải chờ nó tắt hoặc tắt thông báo trước khi nhận diện. Kho giữ file chứa mật khẩu, chưa mã hóa: mã hóa bằng khóa gắn với Windows sẽ làm bản ở ổ D vô dụng nếu cài lại máy, cần chủ dự án chọn.
In the code: bot/accounts.py, tools/accounts.py, config.yaml mục accounts, tests/legacy/test_accounts.py.
Chạy thật: sau 1 lần tắt máy, LDPlayer ghi lại file cấu hình máy #0, mất root + độ phân giải + adbDebug; bot sửa lại 2 cái sau, không sửa root. Chưa biết nguyên nhân. Nếu lặp lại thì phải để bot bật root khi máy đã tắt hẳn (cần chủ dự án đồng ý). Máy bật root hiện thông báo Superuser mỗi lần gọi su; đổi xong trước khi mở game nên không che nút. Kho định danh chứa mật khẩu, chưa mã hóa: khóa gắn với Windows sẽ làm bản ở ổ D vô dụng khi cài lại máy.
In the code: bot/accounts.py (members, vm_of, conflict, switch), bot/runner.py (_vm, _blocked, _take), config.yaml accounts, tests/legacy/test_accounts.py.
Chưa biết vì sao LDPlayer xóa cấu hình. Chưa chạy thật lượt đủ các bước, khung đăng nhập hẹn giờ, ngày chiến tranh với nhiều tài khoản chung máy. Kho định danh chứa mật khẩu, chưa mã hóa.
In the code: bot/device.py LDConsole.ensure_root, bot/accounts.py, bot/runner.py (_vm, _blocked, _take), config.yaml accounts, tests/legacy/test_accounts.py.
Chạy thật đủ các bước: lượt 13-23 phút, tình báo chiếm 2,5-5 phút; mọi bước sau liên minh bị bỏ ở cả hai tài khoản. Cần xoay thứ tự (bước bị bỏ chạy trước ở lượt sau) hoặc tăng giới hạn, chờ chủ dự án chọn. Kho định danh chứa mật khẩu, chưa mã hóa.
In the code: bot/runner.py (cap, DRAIN_AT, final), config.yaml accounts.visit_max_min, bot/accounts.py, bot/device.py ensure_root.
- For a new guest, tap the account button on the very first screen and pick server S32 before capturing it. The new command does not do this by itself.
- Never tap the start-new-game button in the account panel.
- The emulator may wipe root mode on quit; the runner turns it back on only when the machine is fully off.
- The first boot after enabling root can leave adb silent for two minutes; the runner reboots and recovers.
- Two new accounts paused their tutorial for six hours although nothing was lost: the territory rebel fight showed no clear-win prediction, which counts as skip and triggers the pause whose log line says consecutive losses. The owner has not yet decided whether to fight there anyway.
- Pauses already written to state stay until they expire; clear them only while the bot is stopped, since the running process overwrites outside edits.

## Tried and ruled out
- A single shared emulator and a 10 minute visit cap: replaced by two hosts and no cap at the owner request.
- Creating a new guest and letting the game run before choosing a server: the guest auto-progresses on the default server and the account button on the first screen is gone.
- Putting the main account override in data/settings.json while the bot was running: the running web process keeps settings in memory and its next save drops outside edits.
