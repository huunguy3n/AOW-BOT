---
title: "Tai khoan chinh chi gui xe SR SSR khi thue duoc nguoi ho tro, giu mot luot va hen quay lai"
author: Trần
date: 2027-01-01
branch: main
cost: { minutes: 3, tokens: 41472 }
id: l-5c02234b
scope: repo
status: active
replaces: l-4529b758
src: agent
touches:
  - bot/modules/mine_trucks.py
  - config.yaml
  - bot/scheduler.py
---

## Decided
Chu du an 01/01/2027: lien minh co nhieu nguoi 500M nhung hay dang duoc nguoi khac thue, nen phai nho thoi gian con lai roi vao thue; chi gui xe khi thue duoc, giu luot cho den luc do. Ap cho tai khoan chinh; farm giu luat cu (lien minh yeu, cho se mat luot) - day la lua chon cua phien lam, chu du an chua noi.
Van chi thue 1 lan mot ngay.

## Tried and ruled out
- Tu di sau vai lan cho (luat 24/12): bo cho tai khoan chinh.
- Nghi OCR doc sai luc chien: loai, doc dung tren anh that.

## Watch out
Chua chay that. Chua co anh dong nguoi dang ban nen cho doc thoi gian con lai la doan; khong doc duoc thi thu lai 30 phut. Khong thue duoc toi gio reset thi mat luot.

In the code:
- bot/modules/mine_trucks.py: depart_high, busy_left, pending_hire, next_retry
- config.yaml: mine_trucks.wait_for_hire_main
- bot/scheduler.py: decide_one (hire_at)
- Anh kiem: logs/shots/*-i1-support_list*.png
