---
title: "Bot chat: chi chuyen trong game, khong ca khia nguoi choi that, ten khac chu so la nguoi khac"
author: Trần
date: 2026-12-30
branch: web-link-chong-do-mat-khau
cost: { minutes: 45, tokens: 311531 }
id: l-f2cc7217
scope: repo
status: active
replaces: l-fc31dbc9
src: agent
touches:
  - bot/modules/chat.py
---

## Decided
Chu du an (30/12/2026): kenh Lien minh chi noi chuyen Age of Warpath (cat chu de doi thuong va meo kien thuc chung, ghi de viec them cau doi thuong cung ngay); van khong tag, moi tai khoan mot tieng; khong ca khia / thach dau nguoi choi that. Loi goi nham ten (do giong >= 0,8 coi MF006 = MF001) da sua: chu so phai trung, roi lay ten giong nhat.

## Tried and ruled out
Lap kich ban A noi B dap: khong duoc, chi 2 may chay nen ai dap la nguoi ghe sau; moi quyet dinh dat o phia nguoi doc.
Doi cau dap thanh doi tuong co kieu: ma dang chay se bo cau do, nen dung truong phu kieu_dap.

## Watch out
Chua chay that. Them cau thi chay lenh check cua kho cau. Moi 5.000 cau moi co khoang 1.250 nen lap chu de co the thay nhieu hon.
In the code: aowbot.domain.chat_pick, bot/modules/chat.py, bot/chat_lines.py check(), chat/tinh_cach.json, chat/quan_he.json, chat/tam_tat/, docs/strategy/chat-engine-plan.md.
