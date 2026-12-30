---
title: Bot chat goi nham ten vi MF001 den MF010 qua giong nhau
author: Trần
date: 2026-12-30
branch: web-link-chong-do-mat-khau
cost: { minutes: 4, tokens: 179936 }
id: l-fc31dbc9
scope: repo
status: active
src: agent
touches:
  - docs/strategy/chat-engine-plan.md
  - bot/modules/chat.py
---

## Decided
Chua sua (30/12/2026, cho chu du an duyet ke hoach chat). So ten bang do giong >= 0,8 coi MF006 va MF001 la mot nguoi, nen bot goi nham "MF001 oi" khi dang dap tai khoan khac. Moi tinh nang dua tren ai noi (quan he, giu nhip theo cap) phai sua cho nay truoc.

## Watch out
Khi sua: chon ten giong nhat, va ten chi khac chu so thi phai trung du chu so. OCR con doc "MF" thanh "MEF".
In the code: bot/modules/chat.py follow_up (mate) va hello (name = next(...)); bot/chat_heard.py is_bot cung nguong 0,8. Ke hoach: docs/strategy/chat-engine-plan.md.
