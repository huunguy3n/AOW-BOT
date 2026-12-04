---
title: "Bi tan cong: vien nhay do kem icon radar may bay moi tin ngay, icon mot minh khong du; da thay bi danh thi khong kiem lai"
author: Trần
date: 2026-12-02
branch: p7-live-fixes
cost: { minutes: 73, tokens: 665135 }
id: l-ddf3aadc
scope: repo
status: active
src: agent
touches:
  - tests/legacy/test_defense_attack_icon.py
  - bot/modules/defense.py
  - bot/runner.py
  - src/aowbot/perception/eval/names.py
  - config.yaml
  - tests/legacy/test_warday_shield.py
  - CLAUDE.md
  - bot/modules/daily.py
  - bot/modules/mission.py
  - bot/modules/play.py
---

## Decided
Chu du an 02/12/2026: vien man hinh nhay do + icon radar 3 may bay do = can cu bi tan cong. Mep do + icon -> tin ngay 1 khung. Khong co icon -> van can mep do 2/3 khung (red_flash). Runner da thay bi danh -> defense.run(detected=True), khong kiem lai.
Chu du an 02/12/2026 (sau khi #1 bi dot nha): ghi de luat P13-4 cho truong hop DANG BI TAN CONG, moi may. Thu tu: vat pham khien san co 1h -> 12h -> 24h -> 3d, het thi mua dong khien theo cau hinh bang kim cuong trong tran 2000/ngay (ghi gem_ev), cuoi cung Hiep uoc mien phi. Khien som khi khong bi danh van chi Hiep uoc.
Chu du an 02/12/2026: #1 chi danh Co giap cap 30, 25, cam cap 20 moi duong. rebels.levels dat rieng may = tap cap duoc phep: thang cap chi trong tap do, popup cap khac hoac khong doc duoc cap thi khong danh. May chua dat (farm) leo tu cap 1 theo lich su thang.
Chu du an 02/12/2026: moi cong trinh chiem dung 2x2 o. Do tren anh chu du an dat tay: o xanh 120 x 97 px o zoom mac dinh -> cho trong tinh theo co nay. Quet vien thanh pho 2 vong (vong 2 xa gap doi), keo camera tung nac de diem keo khong ra ngoai man.
Chu du an 04/12/2026 (#3 bi danh, "tan cong chi co 3s de phan ung, he thong phan ung nhu rua"): kiem dau hieu bi tan cong (vien nhay do 2 mep + icon radar 3 may bay do) tren MOI khung bot chup, thay giua buoc thi ngat buoc ngay va bat khien. Dang bi danh thi cho sau cham ngan hon.

## Tried and ruled out
Icon mot minh = bi danh: sai. logs/shots #1 21/11 14:02-19:22 icon dung yen tren cung cong trinh, mep do 1-3 %, khong co tran nao. Anh mau mau thuong cho icon: icon ban trong suot tren nen thay doi -> dung mat na diem do thuan.
Giu P13-4 (ngay thuong chi Hiep uoc): 02/12 #1 20:12 phat hien bi danh nhung Hiep uoc dang hoi chieu -> 'cooldown', khong khien, nha bi dot. Dung Hiep uoc truoc: no can 1h chuan bi, khong bao ho ngay luc dang bi danh nen de cuoi.
Thang chung 35..1 (28/11) + legion_levels: chi chan cap CAO hon quan doan manh nhat, nen khi 30/25 bi bo (quan doan dang di / luc chien khong du) thang ha xuong 20 -> #1 tap ket Lv.20 4 lan ngay 02/12.
Tinh co cho trong theo khung o dang keo: khung phinh khi o do dinh 4 mui ten (#2 01/12: 259 x 126) hoac bi cat mep -> doi cho qua lon. O do chi la vien mong (#5 02/12: 406 diem) nen nguong cu 1800 diem / rong 120 khong thay -> 'nofp' -> bo cuoc thay vi keo sang cho khac.
Chi kiem truoc moi buoc (runner): mot buoc co the chay vai phut. Live #3 20:34: tu luc thay den luc bam "Dung" mat 10 s, chua tinh thoi gian bi danh truoc do trong buoc truoc.
Chup them o luong rieng de canh: bo, vi bot da chup lien tuc, chi can kiem khung co san (~1 ms khung thuong, ~25 ms khi mep do).

## Watch out
Loi that 02/12 #1 20:01: runner bat duoc mep do, run() chup anh moi kiem lai dung luc mep tat nhay -> khong bat khien. Mau nhay nga cam (hue 8-14), nguong cu hue <= 8 chi ra 49 %/25 % tren anh bi danh. Quet 4537 anh logs/shots: nguong moi chi anh bi danh 02/12 vuot. Icon bi mo (nhoe) chi dat 0,62-0,66 -> JETS_TH 0,6 sat nguong.

In the code: bot/modules/defense.py edge_red / edge_hit / attack_icon / under_attack / run(detected); bot/runner.py defense check; templates/defense/attack_jets_mask.png; tests/legacy/test_defense_attack_icon.py; fixture tests/fixtures/attack_city_20261202.png (chi local).
Chua chay that. Mo bang khien toi da 5-6 lan khi het vat pham (moi dong 1 lan) - cham nhung chi khi bi danh. Dong 24h thieu anh mau row_24h -> bo qua. Chua biet dung khien co huy Hiep uoc dang chuan bi khong.

In the code: bot/modules/defense.py attack_shield / ITEM_ROWS / run; config.yaml defense.shield_buy_gems true; tests/legacy/test_warday_shield.py test_attack_outside_war_*.
Chi chan duong popup Co giap (rebels.popup_target). Ghim phan quan cua Tinh bao, phien quan mo rong thanh (expand), nhiem vu "Kich sat phien quan" la duong khac, chua chan theo cap. Web dang chay giu settings trong bo nho: sua data/settings.json bang tay co the bi ghi de neu web luu tuy chon truoc khi khoi dong lai.

In the code: bot/modules/rebels.py allowed_levels / popup_target / ladder_levels; config.yaml rebels.start_level 1, levels bo; web/options.py INSTANCE_OPTIONS rebels.levels; data/settings.json instances.1.rebels.levels ["30","25"]; tests/legacy/test_rebels_allowed_levels.py.
Bang 'Yeu cau' (chu do, vd 5K vang) hien khi the khong keo duoc - van la nofp, dung. Nguong o do moi khop nham ~4 % anh man khac (nut do), chi dung ngay sau khi keo the nen chap nhan. Bo do phien quan dung khi o do co tren man (anh chu du an 22:25 lech 6 px); loi la camera khong toi. Chua chay that.

In the code: bot/modules/construct.py FOOT_W/FOOT_H, footprint, free_spot, spot_candidates; bot/modules/expand.py ring_positions / pan / sweep; config.yaml expand.rings; tests/legacy/test_construct_2x2_expand_rings.py (anh tests/fixtures/construct chi local).
Phan ung sau khi thay van can mo bang khien + Dung + Xac nhan (vai giay); may dang tat (bot chi bat 2/7 may) thi khong thay gi. Bao ve that chi co khien bat TRUOC khi bi danh: can chu du an quyet (chinh sach khien som hien chi Hiep uoc mien phi).
Bang khien cung co mep do nhung khong co icon -> quick_attack tra None, khong tu ngat chinh minh; con co co defending + im 300 s sau phong thu.

In the code: bot/ctx.py UnderAttack / Ctx._check_attack / arm_attack_watch / step_live; bot/modules/defense.py quick_attack, run() -> _defend, QUIET_OK_S, TAP_WAIT_FAST; bot/runner.py except UnderAttack; config defense.watch_every_shot.
