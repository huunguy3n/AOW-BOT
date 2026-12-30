---
title: "Chat khong ai tag thi noi tiep tin gan nhat theo tu khoa, khong khop thi khong tra loi buong"
author: Trần
date: 2026-12-29
branch: main
cost: { minutes: 29, tokens: 358557 }
id: l-af6e8aeb
scope: repo
status: active
src: agent
---

## Decided
Chu du an (29/12/2026): khi khong ai tag ten, bot dang gui meo / cau chao ngau nhien nen lac de. Nay doc cac tin gan nhat va tra loi cung chu de; tin nguoi choi that truoc, mot tin chi mot tai khoan tra loi. Hoi co phai bot thi noi that; tin cau cuu / xin xo thi im.
In the code: chat.follow_up, chat_lines.related, chat/noi_tiep.json, chat.recent_min.

## Tried and ruled out
So khop tu khoa bo dau hoan toan: "thu may" ra cong thuc thu, "bot noi lai" ra nhom hoi bot. Tu khoa mot chu phai dung dau khi tin co dau.
Dung kho hoi dap san cho nguoi choi that: khong dung, nhieu cau noi nhu nguoi that dang lam viec do.

## Watch out
Chua chay that. Tin khong khop duoc ghi log "chua co cau hop voi" de them tu khoa. Gio tren tin la UTC.
