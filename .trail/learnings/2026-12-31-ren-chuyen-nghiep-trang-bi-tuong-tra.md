---
title: Ren chuyen nghiep trang bi tuong chi lam vao ngay thu 5 cua tuan SVS
author: Trần
date: 2026-12-31
branch: main
cost: { minutes: 125, tokens: 1081533 }
id: l-90b3fc22
scope: repo
status: active
src: agent
touches:
  - tests/conftest.py
  - src/aowbot/domain/chat_pick.py
  - tests/legacy/test_battle_report.py
  - tests/legacy/test_p13b_cham_do_khong_doi.py
  - pyproject.toml
  - src/aowbot/app/agent.py
  - src/aowbot/domain/battle_model.py
  - src/aowbot/domain/damage.py
  - src/aowbot/domain/gathertime.py
  - src/aowbot/domain/hqplan.py
---

## Decided
Chu du an (31/12/2026) gui anh nut "Ren chuyen nghiep" co cham do ma bot bo qua, muon ren vao ngay thu 5 cua SVS de lay diem. Da ren ton roi khong lay lai duoc nen ngay khac khong ren. Dang hieu "ngay thu 5" la thu 6 (thu 2 la ngay 1), cho chu du an xac nhan.
In the code: `notify._hero_forge`, `notify.forge`, `notify.forge_weekday` trong config.yaml.
## Tried and ruled out
Doc chu tren nut: OCR ra rong, nen nhan bang anh mau va cham do. Chi dua vao cham do tren o trang bi: khong duoc, o co mui ten xanh che mat cham do, nen mo tung o mau vang.
## Watch out
Chua chay that. Tai khoan chinh tat notify.hero_upgrade nen khong ren.
