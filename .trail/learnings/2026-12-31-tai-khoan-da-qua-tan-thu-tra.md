---
title: "Tai khoan da qua tan thu khong duoc tang cap tuong theo huong dan cua game, chi tang tuong trong Tao doi"
author: Trần
date: 2026-12-31
branch: main
cost: { minutes: 20, tokens: 37002 }
id: l-2b85d37a
scope: repo
status: active
replaces: l-e6c4212f
src: agent
touches:
  - bot/modules/tutorial.py
---

## Decided
31/12/2026: chu du an thay #3 co tuong ngoai doi len Lv.26 va Lv.6. Nguyen nhan: phan "lam theo huong dan tan thu" (bat cho moi tai khoan tu 10/12) thay mui ten xanh / nut Tang cap o man Tuong la bam, toi 3 tuong moi lan. Nay tai khoan da qua tan thu gap man Tuong thi quay ra; tang cap chi theo luat quan doan.

## Tried and ruled out
Lan dau ket luan "bot chi tang tuong 1 quan doan 1, lech la do luat cu": sai, vi chi loc log cua luat Tao doi (#12) va bo qua dong "tan thu ... tuong -> tang cap".

## Watch out
Kiem viec gi "ai da bam" phai xem ca log cua phan lam theo huong dan, khong chi log cua buoc phu trach. Chua chay that; bot phai khoi dong lai.

In the code: bot/modules/tutorial.py decide() buoc 0a2 (HERO_SKIP_WHY), state["heroes"] = unfinished(ctx); test tests/legacy/test_tutorial_heroes.py.
