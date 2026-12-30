---
title: "CI chay lint ca thu muc test, nen test cua ma cu duoc mien luat kieu viet thay vi sua tung dong"
author: Trần
date: 2026-12-30
branch: sua-ci
cost: { minutes: 2, tokens: 36903 }
id: l-fecc06e1
scope: repo
status: active
src: agent
touches:
  - pyproject.toml
  - src/aowbot/app/agent.py
  - src/aowbot/domain/battle_model.py
  - src/aowbot/domain/chat_pick.py
  - src/aowbot/domain/damage.py
  - src/aowbot/domain/gathertime.py
  - src/aowbot/domain/hqplan.py
  - src/aowbot/domain/hqstall.py
  - src/aowbot/domain/marches.py
  - src/aowbot/domain/stepgoal.py
---

## Decided
30/12/2026: CI do tu truoc vi gan 300 loi kieu viet, hau het trong test cua ma cu (import trong ham la co y, dong dai). Noi long rieng cho thu muc test cu va file chuan bi chung, con ma moi van giu luat nghiem.

## Tried and ruled out
Chi kiem src roi ket luan lint con 9 loi: sai, CI chay ca thu muc test. Gan chu thich tat luat vao giua dong khai bao ham nhieu tham so: chu thich nuot mat phan sau cua dong.

## Watch out
Truoc khi ket luan ve CI phai chay dung cac lenh trong file CI, gom ca kiem kieu. CI khong co thu muc du lieu cua may nay, nen chay test tren ban sao sach moi giong.

In the code: .github/workflows/ci.yml, pyproject.toml (per-file-ignores).
