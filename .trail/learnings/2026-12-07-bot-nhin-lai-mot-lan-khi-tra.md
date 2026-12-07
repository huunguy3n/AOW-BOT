---
title: "Bot nhin lai mot lan khi nut dinh bam gan khop, va chi doc thong bao game khi rieng dai giua man thay doi"
author: Trần
date: 2026-12-07
branch: p7-live-fixes
cost: { minutes: 31, tokens: 315609 }
id: l-09b883d0
scope: repo
status: active
src: agent
touches:
  - bot/eyes.py
  - bot/ctx.py
  - bot/game_msg.py
  - bot/vision.py
  - src/aowbot/domain/blockers.py
---

## Decided
Chu du an duyet giai doan A cua nang cap thi giac (07/12/2026). Nhin lai chi o duong "dinh bam" va chi khi diem gan khop, vi so do 07/12 cho gan khop khoang 1,8% so lan tra nen gia re. Thong bao game chi ghi lai, chua chan viec nao: cho gom du chu that roi moi them luat.
## Tried and ruled out
Dung ket qua cham "none" de biet co thong bao: bo, vi thong bao noi co the lam diff toan man vuot nguong "changed". Nhin lai o moi lan find: bo, nhieu cho tra anh mau voi y mong khong thay.
## Watch out
Chua chay that. Xem so "nhin lai / thay them" tren web: neu thay them gan 0 thi tat. Nguong nhan dai thong bao la gia dinh, chua do tren anh that.
In the code: bot/ctx.py (_look_again, _note_game_msg), bot/game_msg.py (appeared), bot/eyes.py, config speed.retry_near; so lieu data/eyes/*.json va messages.jsonl.
