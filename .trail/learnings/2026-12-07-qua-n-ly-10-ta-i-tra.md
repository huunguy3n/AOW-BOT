---
title: "Quản lý 10 tài khoản trên 1 máy: chỉ cần đổi thông tin định danh, tiến trình chơi nằm trên máy chủ game"
author: Trần
date: 2026-12-07
branch: main
cost: { minutes: 8, tokens: 99682 }
id: l-8b7cb374
scope: repo
status: active
src: agent
touches:
  - poc/slot.sh
  - docs/account-manager/Phase1-PoC-Results.md
  - docs/adr/0009-da-tai-khoan-snapshot-du-lieu-app.md
  - docs/account-manager/Account-Inventory.md
---

## Decided
Chủ dự án (07/12/2026): thứ phải giữ và đổi giữa các tài khoản chủ yếu là thông tin định danh, vì phần còn lại máy chủ game đã lưu. Mỗi lần chơi một tài khoản chỉ cần 5-10 phút, khi tài khoản đạt cấp ổn định thì còn ít hơn. Vì vậy 10 tài khoản trên 1 máy đủ thời gian; đừng tính năng lực theo độ dài lượt ghé trong log hiện tại (khoảng 14 phút).
## Watch out
Chưa kiểm chứng việc chỉ đổi riêng file định danh: PoC 11/2026 mới thử đổi toàn bộ dữ liệu app. Phải thử trên máy thử trước. Đổi nguyên file, không sửa nội dung bên trong.
In the code: file định danh là shared_prefs/<pkg>.v2.playerprefs.xml; script PoC poc/slot.sh; docs/account-manager/Phase1-PoC-Results.md.
