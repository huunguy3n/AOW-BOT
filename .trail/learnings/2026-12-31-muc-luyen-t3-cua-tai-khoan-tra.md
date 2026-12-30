---
title: Muc luyen T3 cua tai khoan chinh dat rieng 1 trieu moi loai; so So huu da gom linh trong doi hinh
author: Trần
date: 2026-12-31
branch: main
cost: { minutes: 1, tokens: 3621 }
id: l-4f8d1080
scope: repo
status: active
src: agent
touches:
  - config.yaml
---

## Decided
Chu du an (31/12/2026): tai khoan Maxxx can 1 trieu linh T3 moi loai. Muc dat rieng theo tai khoan, thay muc so quan doan x suc chua (~557k). Lich ghe dung luc me T3 xong.
In the code: train.t3_goal_by_account in config.yaml, target_for, scheduler.plan_train.

## Tried and ruled out
Tuong nha linh Tank bi bot bo quen: khong, tren anh cua chu du an Tank bac 9 dang thang chuc nen tab khong co cham do.

## Watch out
So "So huu" tren man huan luyen = linh trong doi hinh + ngoai doi hinh (khop man Chi tiet quan doi). Chua chay that.
