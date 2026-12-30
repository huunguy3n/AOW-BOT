---
title: "Cap tuong trong Tao doi lech nhau phan lon la do cac luat cu, khong phai bot tang sai thu tu"
author: Trần
date: 2026-12-31
branch: main
cost: { minutes: 2, tokens: 185775 }
id: l-e6c4212f
scope: repo
status: active
src: agent
touches:
  - bot/modules/legions.py
---

## Decided
31/12/2026: chu du an thay cap tuong cua #12 la lam. Kiem lai: tu khi co luat "quan doan tren -> duoi, trai -> phai" bot chi tang dung 1 tuong dau tien chua cham moc (moi EXP don vao do). Cap cua cac tuong sau la phan con lai tu cac luat cu (theo o danh sach Tuong).

## Tried and ruled out
Nghi bot nhay coc sang tuong / quan doan sau: khong phai. Anh danh sach doi 27/12 va 31/12 chi co tuong 1 doi cap.

## Watch out
Muon dung so sanh cap truoc / sau bang anh danh sach doi luu moi ngay, khong doan tu cap hien tai.

In the code: anh logs/inv/teams_list/<ngay>-i<tk>.png; log "Tuong Tao doi: quan doan 1 o 1 chua cham moc (het EXP)"; bot/modules/legions.py level_pass.
