---
title: "Bi tan cong thi bat khien va giu linh o nha, khong so tan quan di thu thap"
author: Trần
date: 2026-12-30
branch: web-link-chong-do-mat-khau
cost: { minutes: 3, tokens: 163786 }
id: l-10ed9ec5
scope: repo
status: active
src: agent
touches:
  - CLAUDE.md
  - tests/legacy/test_web_lan.py
  - web/auth.py
  - bot/badges.py
  - bot/ctx.py
  - bot/deadspots.py
  - bot/device.py
  - bot/gather_dur.py
  - bot/heroes.py
  - bot/iconbook.py
---

## Decided
Chu du an (30/12/2026): bi tan cong thi phai bat khien va giu linh o nha de phong thu, khong gui quan di thu thap. Ghi de y tuong so tan quan truoc day.
In the code: tuy chon web `defense.evacuate_troops` (data/settings.json) da tat qua POST /api/option; ma `defense.evacuate` van con.

## Tried and ruled out
So tan moi doi ranh ra mo khi bi danh (bot/modules/defense.py, `_defend` -> `evacuate`): chu du an bac vi khong con ai phong thu.

## Watch out
Buoc gather thuong o cuoi luot khong biet may vua bi tan cong nen van co the gui quan; chua sua, dang cho chu du an chon giu quan o nha bao lau.
data/settings.json duoc web doc mot lan luc khoi dong: sua qua /api/option, sua tay file se bi ghi de.
