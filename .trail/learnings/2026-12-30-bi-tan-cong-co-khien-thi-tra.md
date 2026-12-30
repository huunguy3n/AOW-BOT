---
title: "Bi tan cong: co khien thi giu quan o nha, chi so tan khi khong bat duoc khien"
author: Trần
date: 2026-12-30
branch: web-link-chong-do-mat-khau
cost: { minutes: 23, tokens: 53962 }
id: l-c520cb04
scope: repo
status: active
replaces: l-10ed9ec5
src: agent
---

## Decided
Chu du an (30/12/2026): so tan chi khi khong co khien; con khien roi thi phai giu quan o nha. Da lam: giu toi het khien (khong biet han thi 1 gio), chan moi duong gui quan.
In the code: fact `troops_home_until` (scheduler.home_until), dat o defense._defend; chan qua Ctx.march_full/march_free, gather.run, rebels.attack, scheduler.plan_step.

## Tried and ruled out
Tat han so tan (lan sua dau): sai, chu du an van muon so tan khi khong co khien.
So tan bat ke co khien: chu du an bac vi khong con ai phong thu.
Hiep uoc dang chuan bi 1 gio chua phai la co khien -> van so tan.

## Watch out
`defense.evacuate_troops` dang TAT: chi bat lai sau khi khoi dong lai bot, ma cu se so tan ca khi co khien. Chua chay that. Quan dang di ngoai khong bi goi ve.
