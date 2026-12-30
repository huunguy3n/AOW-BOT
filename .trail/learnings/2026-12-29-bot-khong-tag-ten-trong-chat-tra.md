---
title: "Bot khong tag @ten trong chat, moi tai khoan mot tinh cach rieng"
author: Trần
date: 2026-12-29
branch: main
cost: { minutes: 4, tokens: 217834 }
id: l-82e6fa6b
scope: repo
status: active
src: agent
---

## Decided
Chu du an (29/12/2026): tag "@ten" lam chat mat tu nhien -> bo han viec bot tag nhau; moi tai khoan co mot tinh cach rieng, Maxxx (#1) me toan, cong thuc, meo. Ban cung lien minh nhan ra cau hoi trong kho bang do giong nen dap duoc ma khong can tag. Nguoi choi that tag thi van tra loi va noi that la may dang tu chay.
In the code: chat/tinh_cach.json, chat.opener, chat.follow_up, chat_lines.question(topics=).
## Tried and ruled out
De tai khoan minh noi tiep moi tin cua nhau: hai bot dap nhau mai cung mot chu de, vi cau dap cung chua tu khoa. Nay tin khong phai cau hoi chi noi tiep 40 % so lan.
## Watch out
Chua chay that. Cau rieng chi viet y kien / so thich, khong viet keu cuu, ru danh, hua dem quan. Meo toan phai tinh lai dung truoc khi them.
