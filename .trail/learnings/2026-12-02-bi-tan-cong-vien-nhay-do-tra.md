---
title: "Bi tan cong: vien nhay do kem icon radar may bay moi tin ngay, icon mot minh khong du; da thay bi danh thi khong kiem lai"
author: Trần
date: 2026-12-02
branch: p7-live-fixes
cost: { minutes: 107, tokens: 1187018 }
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
Chu du an 05/12/2026: thu 7 05/12 khong phai ngay chien tranh (game hien bang "Dang phoi hop Chien Khu manh nhat" kem dong ho dem nguoc), thu 7 tuan sau 12/12 moi la. 28/11 da la ngay chien tranh that (mua khien ghi gem_ev) -> SVS cach 2 tuan. Lich giu thu 7 nhung chi tuan cach mot ngay moc boi so 2.
Chu du an 05/12/2026: bo tuy chon "Farm" theo may va nut hut rieng tung may. Mot nut tong o dau trang web -> hop chon may (moi may tru tai khoan chinh) -> cac may lan luot dang nhap, dung goi tai nguyen, gui het quan ra. Xong thi bam lai chinh nut do (doi chu thanh "Thu quan ve (n may)") -> cac may thu quan ve va chay tiep vong lap.
Trang thai theo may luu state.json siphon_phase: go -> out -> back -> het. May "out" ra khoi vong tu dong va khong bat khien; thay cho cua so 30 phut cu (de chu du an tu quyet luc nao xong).
Chu du an hoi 05/12/2026 vi sao #4 bam tang giam lien tuc o o "Cap" Co giap. O nay chi nhan 1, 5, 10, 15... (go 1 an, go 2 doc lai 1, bam + tu 1 ra 5). Thang cap 1 xong bot tim cap 2 -> bam + ra 5, bam - ve 1, dao toi 40 lan (~75 s moi lan, 13:27 va 16:23).
Sua: mot lan bam nhay qua muc tieu -> hoc buoc tu cap 1 -> 5, ha ve cap hop le 1 lan, nhay qua lan nua thi dung. Cap thu thach moi (best + 1) lam tron LEN cap hop le ke tiep (2 -> 5); cap nho hon buoc lam tron ve 1 (truoc day len 5 = danh cap kho hon cap muon).
Chu du an 05/12 ("Chiem linh bam roi tro choi lien tuc"): khi hut tai nguyen dong menu o dat, chi bam phim Back neu con thay menu vong tron (Chuyen thanh / Chiem linh...) hoac co bang khac che ban do. Ban do tran khong menu thi khong bam gi.

## Tried and ruled out
Icon mot minh = bi danh: sai. logs/shots #1 21/11 14:02-19:22 icon dung yen tren cung cong trinh, mep do 1-3 %, khong co tran nao. Anh mau mau thuong cho icon: icon ban trong suot tren nen thay doi -> dung mat na diem do thuan.
Giu P13-4 (ngay thuong chi Hiep uoc): 02/12 #1 20:12 phat hien bi danh nhung Hiep uoc dang hoi chieu -> 'cooldown', khong khien, nha bi dot. Dung Hiep uoc truoc: no can 1h chuan bi, khong bao ho ngay luc dang bi danh nen de cuoi.
Thang chung 35..1 (28/11) + legion_levels: chi chan cap CAO hon quan doan manh nhat, nen khi 30/25 bi bo (quan doan dang di / luc chien khong du) thang ha xuong 20 -> #1 tap ket Lv.20 4 lan ngay 02/12.
Tinh co cho trong theo khung o dang keo: khung phinh khi o do dinh 4 mui ten (#2 01/12: 259 x 126) hoac bi cat mep -> doi cho qua lon. O do chi la vien mong (#5 02/12: 406 diem) nen nguong cu 1800 diem / rong 120 khong thay -> 'nofp' -> bo cuoc thay vi keo sang cho khac.
Chi kiem truoc moi buoc (runner): mot buoc co the chay vai phut. Live #3 20:34: tu luc thay den luc bam "Dung" mat 10 s, chua tinh thoi gian bi danh truoc do trong buoc truoc.
Chup them o luong rieng de canh: bo, vi bot da chup lien tuc, chi can kiem khung co san (~1 ms khung thuong, ~25 ms khi mep do).
Lich moi thu 7 (P7, 23/11): 05/12 bot giu khien ca ngay, dung vat pham khien 24h tren #1 / #4, cam thu thap, #2 #5 #6 thu MUA khien 12h/1h (khong thanh cong, kim cuong khong giam).
Cua so 30 phut theo gio (H1 03/12): chu du an muon tu bam xong; het gio bot tu bat khien / thu quan giua luc dang danh.
Hoc buoc chi khi new chia het cho (new - cur) (P12-4): 1 -> 5 chenh 4, 5 % 4 != 0 nen khong bao gio hoc duoc buoc tu cap 1.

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
Chu ky 2 tuan la suy ra tu 3 moc (28/11 co, 05/12 khong, 12/12 co), chua chac game giu mai; sai thi doi anchor / every_weeks hoac cong tac mode tren web. Thieu anchor -> quay ve moi thu 7 (khong chac thi giu khien). Bang "Dang phoi hop Chien Khu manh nhat" chua duoc doc thanh dau hieu.
Test nao goi defense.run that ma khong ep warday.window se hong vao ngay thu 7 that.

In the code: src/aowbot/domain/warday.py schedule_days(every_weeks, anchor), _weeks_between; config warday.every_weeks / anchor; tests/legacy/test_warday_biweekly.py.
May "out" khong duoc ghe nen khong ai bat khien: chi an toan nho ngay chien tranh tu dua may vao lai vong (thu quan + giu khien). Quen bam "Thu quan ve" thi farm de tran vo han.
Can cu dang co khien (Hiep uoc som) thi khong hut duoc - bot khong go khien.
Chua chay that luong nut tong.

In the code: bot/modules/siphon.py start / stop / paused / phase / maybe_recall; bot/runner.py _auto_ids, siphon_start, siphon_stop, run_many; web/server.py POST /api/siphon; web/index.html #btnSiphon.
Cap 5 chi danh khi qua kiem luc chien hien co (R3 farm: luc chien doi >= de xuat x 1,1). Chua chay that.

In the code: bot/modules/gather.py snap_level, snap_up, overshoot, learn_step, set_level; bot/modules/rebels.py first_valid; tests/legacy/test_p12_rebels_search.py.
Tren ban do tran, phim Back mo hop thoai "Roi tro choi?". Cham o tren song co the van mo menu, nhung "Chiem linh" khong ra man quan doan. Menu co the da tu dong, hoac cham khong trung gi. Bam Back mu sau moi lan cham thu se lam hop thoai thoat hien lien tuc.
is_home() van tra True khi menu vong tron dang mo (nut Thanh pho van hien), nen khong dung no mot minh de biet menu da dong chua.

In the code: bot/modules/siphon.py _close(ctx, img) + need_back(menu_open, at_home); occupy() bao loi thi goi _close thay vi ctx.back_out().
