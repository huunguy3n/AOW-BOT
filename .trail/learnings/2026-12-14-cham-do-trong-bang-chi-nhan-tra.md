---
title: "Cham do trong bang chi nhan khoi tu 12 px: vat do nho trong man su kien bi nham la cham do"
author: Trần
date: 2026-12-14
branch: bot-bam-it-hon-r1-r4
cost: { minutes: 66, tokens: 982451 }
id: l-2260dee9
scope: repo
status: active
src: agent
touches:
  - CLAUDE.md
  - bot/accounts.py
  - bot/badges.py
  - bot/battles.py
  - bot/build.py
  - bot/ctx.py
  - bot/deadspots.py
  - bot/device.py
  - bot/game_msg.py
  - bot/gather_dur.py
---

## Decided
14/12/2026, #0 lap ~3 phut trong man "Le hoi Giang sinh" (Qua ky dieu): nap thung dau do "20K dau mo" (8-9 px, V ~195) va hop qua do tren ruong bi nhan nham la cham do. Cham vao hien tooltip -> man doi -> tinh la "lam duoc" -> hub vao lai tab 8 vong, 27 lan cham vo ich. Cham do that 16x15 px, V ~250. Sua: trong bang (tap_red_dots, event_tiles) chi nhan khoi co canh >= 12 px.
Chu du an 14/12/2026: cham bong bong chua tri tren benh vien co khi chi hien NUT "Hoi phuc", bam tiep moi ra bang chua tri. Truoc day bot doc duoc chu "Hoi phuc" tren nut trung gian, tuong la nut chua -> bam (man doi = bao "chua thuong binh") -> Back -> khong chua gi; log bao chua 8 lan/3 gio ma bong bong van quay lai. Nay: chi coi la bang chua khi doc duoc dong "Quan bi thuong:N/M" hoac thay nut giua "Hoi phuc ngay" (khong bam nut nay); bam "Hoi phuc" chi tinh da chua khi so quan bi thuong giam.
Cung ngay, cham do trong bang: cham chi tinh co ich khi cham do bien mat / nhan duoc thuong, khong theo "man doi".
Chu du an 14/12/2026: "Tinh bao van con ui vao chuong ngai vat". Tran thua #1 (logs/steer_rec/1797253077_i1): rao gai nhan ra o xa (khung 44-48, y 185-246) roi mat dau tu khung 49 khi toi gan - linh dich, so sat thuong do, khoi, may bay che lam _barricade loai khoi (lan mau do) hoac khoi cao > 100 px. choose() quen rao, dich chuyen sang x=340 dung lan rao (x~338). Sua: BlockTrack nho rao da thay >= 2 khung, du doan troi xuong (toc do do duoc 43-60 px/s, nhan 1,4 phoi canh) toi khi qua doi quan / 8 s. Phat lai: du doan y 418 vs that ~437, lan chon 90-150 thay vi 340.
Chu du an 14/12/2026: khi hut tai nguyen, chu du an TU dang nhap tai khoan chinh (#1) bang dien thoai de danh cac farm. Hai noi cung dang nhap 1 tai khoan se da nhau, nen trong luc con may o trang thai go/out/back bot bo moi luot ghe #1 va tat game #1 tren may chung neu dang mo. Hut xong (bam Thu quan ve, het back) #1 chay lai.
Chu du an 14/12/2026: ruong "Mien phi" goc tren-trai man Le hoi Giang sinh (kieu Qua ky dieu) chua bao gio duoc bam; khong can cuon danh sach. Nguyen nhan: ham nhan ruong mission.free_chest chi chay khi vao qua icon Su menh; icon le hoi (cot phai, @527,298) di duong cham do chung _open_dot -> notify.hub quet tab + cuon goi tra phi. Nay _open_dot nhan ra man nay (mission.gift_screen) va chi goi free_chest.
Chu du an 14/12/2026: #6 bi danh luc 22:23, bot so tan bang gather.run voi load_ge_mine=False -> doi tai trong 327.687 di 24 phut toi mo kim loai cap 8 con 1.320.000, roi do tiep cap 7 -> 2 mat 7 phut. Chu du an: so tan van phai dam bao thu mo dung tai trong, chi can mo cap 1, 2. Nay evacuate giu load_ge_mine=True, max_level = defense.evacuate_max_level (2), min_level 1.
Chu du an 15/12/2026: "Gather hien tai van dang sai". Thu tu dung: Tim mo -> Thu thap -> bam tab quan doan 1..5 -> chon tab dau tien CO TUONG va tai trong >= tru luong mo -> Xuat chinh. Khong tab nao du -> bam "Doi hinh de xuat". De xuat van khong du -> tim mo khac, cap thap dan.
Truoc do (08-12/12) pick_legion chon tab dau tien co tuong bat ke tai trong, roi boost_if_short bam de xuat tren tab do; tab 1 co tuong nhung yeu lam bo qua tab 3 du tai.
Chu du an 15/12/2026: "#1 da tat xay dung vi sao van con xay". #1 tat modules.upgrade/construct nhung bang exp cho thay build.upgrade_here chay tren #1 (05/12 alliance, 08/12 intel, 10/12, 13/12 reddots): sau buoc, "Huong dan cua game dang hien (o do duoi chan muc tieu) -> lam theo" (tutorial.follow_everywhere) cham cong trinh -> menu cong trinh -> tutorial goi build.upgrade_here. mainquest (bat tren #1) va research cung goi ham nay. Nay chan ngay trong upgrade_here: modules.upgrade tat -> khong bam Tang cap / Nhay, back_out, tra "blocked".
Chu du an 16/12/2026: (1) "Giu dung 1 duong": tho ranh, nha chinh (hoac cong trinh dieu kien qua Nhay) thieu tai nguyen -> cho toi khi du roi moi nang lai, ghi nho tai nguyen can. Truoc do R3 mo lai moi 1 gio (hoac tong tai nguyen +20 %) -> hom 16/12 hang chuc anh build_blocked. Nay doc dong do muc "Yeu cau" (dau X do o x 325-365, bieu tuong x 24-56, so x 58-208) -> need {loai: so}, luu trong hq_plan; should_attempt chi cho khi fact resources >= need moi loai. Trong luc cho, build.upgrade_here tu moi duong khac (bong bong co le, nhiem vu, follow, nghien cuu) dong man khong bam Tang cap.
(2) Tinh bao: bang luon hien "Lam moi lan sau: hh:mm:ss" -> khong can du doan moc bang so anh ghim (intel_watch 10/12 tat). Lam het ghim -> khong mo lai toi gio do.
Chu du an 16/12/2026: "Khi tan cong phan quan, khong can chon tab, khong can bam de xuat. Neu du luc chien thi tan cong, khong du thi giam cap do phan quan." Ghi de 08/12 (luon bam Doi hinh de xuat) va 29/11 (chon tab theo legion_levels). Man quan doan tap ket -> bam Xuat chinh ngay; hop thoai "luc chien khong du ... mien cuong" -> Huy, ghi fail cap do, tra -1 -> thang cap thu cap thap hon. ladder_levels gio loc cap vua fail ca khi co legion_levels (truoc day tri nho legion_levels bo qua fail -> se thu lai cap cao moi lan).
Cung ngay: bang "Nhiem vu lien minh-Thanh vien" chi 6 nhiem vu -> khong cuon.
16/12/2026 (#6, chu du an: "co chieu mo tuy chon nhung chua thuc hien duoc"): tab "Chieu mo tuy chon" mo dung, nut teal "Chon Tuong" (dong duoi: icon phieu + "X1") duoc tim thay theo mau, nhung OCR ca nut (psm 7) ra "ch vat" -> regex "chon tuong" truot -> bo, 4 lan lien. Doc rieng nua tren nut ra "Chon Tuong" chinh xac. Nut cao tu 44 px: doc them dong tren va GHEP vao chu ca nut (khong thay the), de kiem tra tra phi (DANGER) van thay ca chu dong duoi.
Chu du an 16/12/2026: "Nghien cuu cung thuc hien luu lai tai nguyen req". Bang node nghien cuu: doc dong do muc Yeu cau TRUOC khi bam "Nghien cuu" (sau khi bam, hop thoai thieu tai nguyen / goi trong tui che bang). Ghi kem vao fact research_nores (need, at). Lich va buoc research: tai nguyen quan sat du moi loai -> mo lai ngay, chua du -> cho toi da 12 gio, khong co so quan sat -> gian chu ky cu.

## Tried and ruled out
Them nguong do day 0,65 (nhu ban sua 11/12 cho mang do tren hinh xe): bo, vi tren anh da luu co huy hieu so do 22x20 do day 0,6 van la that. Khong siet nguong mau chung: cham do ruong Qua ky dieu toi hon cham thuong (learning 24/11).
Noi loi _barricade (cho lan mau do / khoi cao hon): khong lam - dung luat do de loai mech dich va dam linh, noi ra se them vat can gia.
Bot tu dang nhap #1 tren gia lap roi nhuong may cho chu du an: chu du an bac ("Khong dang nhap #1", "Toi tu login bang dien thoai").
Chi doc dong tren khi chu ca nut rong: khong chay vi ket qua la rac chu khong rong.

## Watch out
"Man doi sau khi cham" khong chung minh da nhan qua: tooltip vat pham cung lam man doi. Chua chay that.

In the code: bot/modules/notify.py BODY_DOT = {"min_side": 12}, dung o tap_red_dots va event_tiles; test tests/legacy/test_body_dot_size.py.
Chua co anh that man nut trung gian; chua chay that. OCR can ocr.init truoc (goi thu ngoai bot tra chuoi rong).

In the code: bot/modules/heal.py open_panel, is_panel_text, WOUNDED_ROI (125,76,260,38), NOW_ROI (195,884,150,22), press_heal/heal_verdict; anh logs/inv/heal_after. bot/modules/notify.py dot_gone, tap_red_dots + event_tiles hoc qua deadspots "panel_dots"/"event_tiles".
Chua chay that. 60 tran gan nhat: 404 khung co rao that, tracker them rao du doan o 573 khung (moi rao keo dai toi luc qua doi quan) - neu thay bot ne vo co thi xem BLOCK_SEEN_MIN / BLOCK_TTL_S.

In the code: bot/steer.py BlockTrack, hang BLOCK_*; goi sau merge_blocks trong vong lai. Test tests/legacy/test_steer_block_track.py.
Chua chay that. Bo luot dung nhanh Stop (vres 'stopped') de may chung khong bi tat va web khong bao loi. Farm so le van doi dinh danh tren may #1 khi gui / gui lai quan - khong anh huong phien dien thoai vi khong phai tai khoan chinh.

In the code: bot/modules/siphon.py main_off, any_active, DEFAULTS main_hands_off; bot/runner.py _main_off, _release_main, chan o _auto_ids, dau run_account, truoc moi buoc. config.yaml siphon.main_hands_off. Test tests/legacy/test_siphon_main_hands_off.py.
Duong do chu cam "Mien phi" (free_chest_by_text) khop nham man thanh pho #2 11/12 -> chi dung khi khong o thanh pho; anh mau mission/free_chest khop 0,86 tren anh chu du an. Chua chay that.

In the code: bot/modules/reddots.py _open_dot; bot/modules/mission.py gift_screen. Test tests/legacy/test_xmas_free_chest.py.
Chua chay that. Doi qua yeu cho ca mo cap 1 thi so tan khong gui duoc doi do (quan o lai trong thanh). Hiep uoc dang chuan bi van bi tinh la "active" (co khien) khi bi danh - chua sua, chu du an chua quyet.

In the code: bot/modules/defense.py evacuate; config.yaml defense.evacuate_max_level. Test tests/legacy/test_evacuate_low_mines.py.
Moi tab them 1 lan OCR tai trong (~5 lan / mo). De xuat bam tren tab co tuong tai lon nhat de game dung quan doan ranh; khong tab nao co tuong thi bam tren tab dang mo (tab 5) nhu cu. #1 (keep_formation_accounts) khong bao gio bam de xuat. Chua chay that.

In the code: bot/modules/gather.py pick_legion(ctx, g, amount), try_dispatch; bo boost_if_short va gather.recommend_when_short. Test tests/legacy/test_gather_reserve.py.
Nghien cuu can nang Vien nghien cuu se bao lab_blocked va cho LAB_WAIT_S tren tai khoan tat xay. Chua chay that.

In the code: bot/build.py build_allowed + upgrade_here. Test tests/legacy/test_build_off_no_upgrade.py. Cung sua runner._main_off khi cfg khong co "instances" (test runner hong KeyError).
Mau bieu tuong do tren ~500 dong that: kim loai H~108 S~20, luong thuc H~16 S~120, dau H~4 S~140; thanh tren cung mau theo thu tu metal/food/oil. Chua co mau dong vang / hop kim -> bo dong do. So quan sat (observe) sai (vd #6 food 539) co the lam cho lau: tran NEED_MAX_S 12 gio. Chua chay that; runner dang chay code cu.

In the code: bot/needres.py, aowbot.domain.hqplan need_met/should_attempt/NEED_MAX_S, bot/hqplan.py holding, bot/build.py upgrade_here; bot/intel_watch.py note_next/mark_empty/empty_until, bot/modules/notify.py intel. Tests test_needres.py, test_intel_refresh_gate.py.
Quan doan mac dinh khi mo man tap ket dang di (thu thap) -> Xuat chinh khong roi man ('busy') -> bo luot, khong thu tab khac. Chua chay that. rebels.pick_tab true tra lai luat cu.

In the code: bot/modules/rebels.py plain_march, launch_rally, ladder_levels; config rebels.pick_tab; bot/modules/alliance.py quests_tile. Tests test_rebels_memory_mode.py, test_p9_rally.py (OLD/I1 pick_tab True), test_ally_quests_no_scroll.py.
Man danh sach chon the (the thu 4, ten Apocalypse) chua tung chay toi, chua co anh that; co the con loi o buoc do (find_hero_cards, OCR ten). Nut "Tang cap"/"Kich hoat" 2 dong o notify dung ham rieng theo vi tri, khong qua read_text.

In the code: bot/buttons.py read_text, TWO_LINE_H; bot/modules/notify.py custom_recruit, _pick_custom_hero, CUSTOM_BTN_ROI; anh logs/shots/*i6-recruit_custom_tab.png; tests/legacy/test_recruit_custom.py.
needres do vi tri dong (cot dau X x 325-365, y 420-900) tren man nang cap cong trinh; bang node nghien cuu chua co anh that, co the lech -> doc ra rong -> luat cu. Khi doc rong bot luu anh bang node logs/inv/research_nores/ (1 anh/may/ngay) de can chinh. Khong giu tai nguyen cho nghien cuu (khac nha chinh: hqplan.holding).

In the code: bot/modules/research.py nores_until, note_nores, set_nores, _keep_panel, node; bot/scheduler.py; tests/legacy/test_research_need.py.
