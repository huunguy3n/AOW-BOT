---
title: Ren chuyen nghiep trang bi tuong chi lam vao thu Nam cua tuan SVS
author: Trần
date: 2026-12-31
branch: main
cost: { minutes: 1, tokens: 2389 }
id: l-f1e7ed10
scope: repo
status: active
replaces: l-90b3fc22
src: agent
touches:
  - config.yaml
---

## Decided
Chu du an (31/12/2026) muon bot ren trang bi tuong de lay diem SVS va chot ngay la thu Nam (khong phai ngay thu nam tinh tu thu Hai). Da ren ton roi khong lay lai duoc nen ngay khac khong ren.
In the code: `notify._hero_forge`, `notify.forge`, `notify.forge_weekday: 3` trong config.yaml.
## Tried and ruled out
Doc chu tren nut: OCR ra rong, nen nhan bang anh mau va cham do. Chi dua vao cham do tren o trang bi: khong duoc, o co mui ten xanh che mat cham do, nen mo tung o mau vang.
## Watch out
Chua chay that. Tai khoan chinh tat notify.hero_upgrade nen khong ren.
