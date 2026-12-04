---
title: "Hut tai nguyen farm: #1 danh can cu farm trong quan, farm mo goi rss, khong bat khien trong cua so, chay bang nut web"
author: Trần
date: 2026-12-03
branch: p7-live-fixes
cost: { minutes: 59, tokens: 728307 }
id: l-e53cd295
scope: repo
status: active
src: agent
touches:
  - CLAUDE.md
  - bot/modules/daily.py
  - bot/modules/mission.py
  - bot/modules/play.py
  - bot/modules/quests.py
  - bot/modules/rebels.py
  - config.yaml
  - docs/strategy/c2-ban-do-logic.md
  - docs/strategy/ml-chinh-xac.md
  - src/aowbot/domain/blockers.py
---

## Decided
Chu du an 03/12/2026: farm (co role farm theo may) mo het goi tai nguyen trong tui vao kho, gui moi quan doan "Chiem linh" o dat cach can cu 10 o len tren; #1 tan cong CAN CU farm (trong quan) de cuop. Trong cua so hut farm khong bat khien / khong mua khien. Chay 1 lan bang nut bam tay tren web. Lam theo phase H0-H3, cho duyet.
- 03/12/2026: game doi tieu de man dung goi tai nguyen tu "Bo sung tai nguyen" thanh "Tai nguyen". Anh mau tieu de cu khong khop -> hang tram anh refill_no_list (moi may). Them anh mau tieu de thu 2; o "Kho ... N" tinh tu tieu de moi bang offset rieng.
- Hut tai nguyen (H1): toi o trai khong dung hop nhap toa do ma keo ban do vong kin: 2 lan keo thu (ngang, doc) -> ma tran px -> o, roi keo + cham giua man doc nhan "X:.. Y:.." toi khi dung o. Chiu duoc ban do luoi cheo, khong can biet truc "len 10 o" (offset cau hinh).
- Live #2 03/12/2026: ban do the gioi la luoi thang, keo 1 px ~ 0,01875 o (~53 px/o); "len 10 o" = Y-10.
- Cham thanh tai nguyen tren cung mo bang "Thuc pham" 4-5 dong (co luc them "Cho Den") -> do nut "Den" xanh theo mau trong cot x 404-490, OCR chu dong, chi bam dong "Dung dao cu (Ton kho)"; dong co chu mua/tiem khong bao gio bam.
- Mot so goi dung ngay khong hien bang so luong -> tinh la da dung neu so kho tang.

## Tried and ruled out
- #1 danh trai farm: bo, chu du an chon danh can cu.
- Khong mo goi rss: bo, phai mo het goi trong tui de bi cuop duoc.
- Chi hut khi farm khong khien (khong dung phong thu): bo, chon tat phong thu trong cua so hut.
- Tu dong moi luot ghe / theo gio: bo, chon nut web.
- Luu ma tran keo ban do giua cac lan: bo, zoom ban do co the khac -> do lai moi lan.
- Toa do dong co dinh (453/527/600/673): sai khi bang co 5 dong.

## Watch out
- map_menu P13l chan "Chiem linh" va "Tan cong" can cu nguoi choi: chi mo ngoai le trong module hut (o trai da tinh, toa do farm da luu).
- Thu 7 (ngay chien tranh) khoa hut; khien ngay chien tranh van uu tien so 1.
- Chua biet "len 10 o" la truc nao, 1 o chua may quan doan (H0).

In the code: ke hoach docs/strategy/hut-tai-nguyen-plan.md; bot/map_menu.py LAND_BUTTONS menu_occupy; bot/modules/defense.py; du kien bot/modules/drain.py, fact drain_until, drain.window_min 30.
- Anh mau "Tai nguyen" khop ca BEN TRONG "Bo sung tai nguyen" (0,90) -> thu tieu de cu truoc.
- Them anh mau moi phai them ten tieng Viet trong bang ten anh mau, khong thi test ten anh mau hong.
- Chua chay that: chua co anh nhan toa do khi cham giua ban do, man quan doan sau "Chiem linh", va cham thanh tai nguyen tren cung co mo dung man khong.

In the code: bot/resources.py find_title, TITLE2 common/res_title2, STORAGE_ROI2 (-30,90,300,44); bot/modules/siphon.py _jacobian, goto_tile, solve_pan; src/aowbot/perception/eval/names.py; tests/legacy/test_siphon.py.
- Lan do keo ban do thu 2 doc nham nhan trai vua cam -> ma tran vo ly; kiem plausible_jac, sai thi dung jac_default.
- Khien 8h xuat hien tren #2 khoang 23:03 khong do bot bat (khong co log Hiep uoc) - nguyen nhan chua ro.
- Test that bang pytest hong o lan dau chi vi anh mau moi thieu ten tieng Viet.

In the code: bot/modules/siphon.py go_buttons, items_row, _use_row, plausible_jac, siphon.jac_default; fixtures tests/fixtures/siphon/food_panel*.png (local).
