---
title: "Bot nhin lai mot lan khi nut dinh bam gan khop, va chi doc thong bao game khi rieng dai giua man thay doi"
author: Trần
date: 2026-12-07
branch: p7-live-fixes
cost: { minutes: 57, tokens: 401865 }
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
  - CLAUDE.md
  - bot/modules/expand.py
  - bot/modules/gather.py
  - bot/modules/mission.py
  - bot/modules/notify.py
---

## Decided
Chu du an duyet giai doan A cua nang cap thi giac (07/12/2026). Nhin lai chi o duong "dinh bam" va chi khi diem gan khop, vi so do 07/12 cho gan khop khoang 1,8% so lan tra nen gia re. Thong bao game chi ghi lai, chua chan viec nao: cho gom du chu that roi moi them luat.
Giai doan B thi giac (07/12/2026), chu du an cho tai goi tieng Viet. Do tren 34 doan chu that: dung 16 len 30, toc do ngang. Nhung chi bat cho thong bao game va tieu de man Tao doi; mac dinh van 'eng'. Ban nhanh dung thay ban chinh xac vi do dung ngang va nhanh hon.

## Tried and ruled out
Dung ket qua cham "none" de biet co thong bao: bo, vi thong bao noi co the lam diff toan man vuot nguong "changed". Nhin lai o moi lan find: bo, nhieu cho tra anh mau voi y mong khong thay.
Bat goi tieng Viet cho moi lan doc chu: lam hong doc so "Co the nhan" va tieu de Chien Khu (luat cu chinh theo cach doc cua 'eng'). Bat cho thanh nhiem vu: 52 so voi 51 tren 70 anh, kem mot lan xep nham thanh tra phi. Doi ti le / nguong anh de giu dau cham "1.5M": khong an, phai tu tim cham trong anh.

## Watch out
Chua chay that. Xem so "nhin lai / thay them" tren web: neu thay them gan 0 thi tat. Nguong nhan dai thong bao la gia dinh, chua do tren anh that.
In the code: bot/ctx.py (_look_again, _note_game_msg), bot/game_msg.py (appeared), bot/eyes.py, config speed.retry_near; so lieu data/eyes/*.json va messages.jsonl.
Goi nam trong data/ (khong vao git): may khac phai tai lai, thieu thi tu ve 'eng' am tham. Chua chay that.
In the code: bot/ocr.py (text vi/marks, vi_dir, decimal_dot, short_amount), config ocr.vietnamese, data/tessdata/fast/vie.traineddata tu github tesseract-ocr/tessdata_fast.
