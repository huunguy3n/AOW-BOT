---
title: "Cham do trong bang chi nhan khoi tu 12 px: vat do nho trong man su kien bi nham la cham do"
author: Trần
date: 2026-12-14
branch: bot-bam-it-hon-r1-r4
cost: { minutes: 283, tokens: 3512436 }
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

Chu du an 18/12/2026 hoi vi sao #1 khong co khien va khong danh phan quan, roi duyet sua ca hai.

Decided: Hiep uoc hoa binh dung lai duoc sau 23 gio ke tu luc bam (1 chuan bi + 8 bao ho + 14 hoi, hoi chieu tinh tu luc HET bao ho; do that: het 15/12 17:28, 16/12 07:26 con hoi, 07:34 dung duoc). Buoc shield truoc day chi chay kem va bi gian toi 12 gio vi tra 0 -> nay co moc rieng. May co legion_levels (#1) chon lai tab quan doan + Doi hinh de xuat; farm giu luat 16/12 Xuat chinh ngay.

Ruled out: chi bam "Doi hinh de xuat" tren tab mac dinh (ban sua dem 17-18/12): nut khong doi gi, game van bao khong du luc chien o Lv.25 va Lv.30. Khoa cap 12 gio sau 1 lan yeu: #1 chi co 2 cap nen het cap ca ngay.

Watch out: sau Tim kiem, diem cham co dinh (270,452) co khi trung o dat trong; dong menu xong bot co the roi ve THANH PHO ma van cham tiep -> phai kiem con o ban do va tim lai. Chua biet vi sao Co giap khong nam o giua man: xem logs/inv/rebels_miss. Chua chay that. warday.peace_available van tinh 14 gio tu luc bam (sai, nhung ngay chien tranh hong Hiep uoc thi tu chuyen khien tuc thi).

In the code: aowbot.domain.warday peace_next_at, bot/scheduler.py plan_shield, plan_rebels; bot/modules/rebels.py pick_tab, busy_ttl, hunt_level, label_tap, launch_rally.
Chu du an 18/12/2026: da khoi dong lai ma #1 van bo phan quan; thu quan ve cho chay that.

Decided: bo buoc phan quan chi khi doc lai TREN BAN DO van day quan doan (o thanh pho khong co khung Hanh quan nen march_full tin so cu 5/5, that ra 4/5), va phai ghi rebels_starved thi thu thap moi de danh doi; #1 de danh quan doan manh nhat. Sau Tim kiem phai cho nhan Co giap hien gan giua man roi moi cham.

Ruled out: cho co dinh sau Tim kiem (wait=3.0 tu ket thuc som khi man dung yen ~1 s, camera con o can cu minh, xem logs/inv/rebels_miss) va tim lai mot cach mu.

Watch out: chay that 21:44 mo duoc tap ket Lv.30 o lan tim thu hai (nhan o 315,493); ban cho nhan (wait_target) chua chay that. Thu thap (gather.try_dispatch) cung cham diem co dinh sau Tim kiem, chua sua. Kim cuong #1 giam 50 la truoc khi bot cham, luc chu du an thu quan.

In the code: bot/modules/rebels.py no_idle, top_legion, wait_target, hunt_level; bot/runner.py; bot/modules/gather.py pick_legion reserved_legion.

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
Chu du an 16/12/2026 hoi vi sao bot ghe lien tuc khi khong co viec (285 luot ghe/ngay). Dem ly do trong dong "Lich: ghe may": nghien cuu xong 193, tho xay ranh 170, phan quan N/10 140, doi ranh 136. Sua ca 3 (chu du an chon):
1. Moc timer 'research' chi duoc thay khi bat dau nghien cuu moi; khong bat dau duoc (het node, cham moc So Cong Nghe, thieu tai nguyen) thi moc cu qua han nam mai -> plan luon ready. #1 moc 04/12: 327 lan chay research sau moc, 0 viec. Gio: moc da qua ma research da chay sau moc -> bo qua moc.
2. Phan quan chua du daily_target -> moi every_min (60) phut ghe lai du lan truoc khong mo duoc tap ket -> gian x2 moi lan ghe tra 0 trong ngay, tran idle_cap_min 240.
3. Tho ranh: gian x2 moi 2 lan -> sau 3 lan van 20 phut; nay x2 moi lan. Va ke hoach nha chinh WAIT_RESOURCES co need chua du -> khong keo may len vi tho ranh.
Chu du an 17/12/2026: cuop xe (Mo khoang san -> Cuop boc) va quan doan khong anh huong toi nhau - tran cuop dung doi hinh rieng, khong hanh quan ra the gioi. Vi vay buoc cuop xe khong kiem "Hanh quan x/y".
Chu du an 18/12/2026: gather, tinh bao, rebels hay tim kiem bat cu gi cung phai cho load. Dung mot ham cho chung: co dau hieu da toi (mui ten xanh / ghim giua man) VA co vat trong +-45 px quanh tam, 2 khung lien tiep, toi da 6 s.
Chu du an 18/12/2026: o man huan luyen bam tab co cham do (Tank / Xe tang / Quan linh) de doi loai, khong thoat ra bam icon. Cham do = nha linh ranh (anh cu #0: Tank dang luyen thi mat cham).
19/12/2026. The owner said mine-gathering times were still wrong. The clock reading was mostly right; the pairing was wrong. A gathering legion was paired with the oldest dispatch of the last 24 hours, so departure time, mine and return time were false and learned durations grew to 6-7 hours. Pair by arrival time, then by the link kept from the previous observation, then the newest dispatch (one per legion tab). Learn durations only from certain links. Replaying 5 days gave steady values: level 2 = 30 min, level 3 = 59 min, level 4 = about 118 min.
A leading zero in the hours can be read as 2 or 3 by both reading areas, so agreement between them proves nothing: drop the tens of hours.
The main account keeps its strongest legion home until the daily rebel target is met, instead of waiting until rebels first lacks a legion.
In the code: link_dispatches in src/aowbot/domain/marches.py, fix_tens_hour in bot/ocr.py, table gather_secs, rebels_reserve in bot/modules/gather.py.
Chu du an (19/12/2026): nha chinh farm da toi gioi han 19 thi dung xay han, cong trinh phu chua dat cung khong xay. Ghi de luat cu "cong trinh khac van nang". Tai khoan chinh (gioi han 30 = toi da cua game) khong ap dung.
Cap nha chinh sai lam gioi han vo nghia: #11 cap 25 bi luu thanh 2. OCR hay roi chu so ("10" luon ra "1"), nen dem so chu so bang hinh, cat sat phan so roi moi OCR; thieu chu so thi bo lan doc.
In the code: build.cap_done / build.finished, chan cuoi o build.upgrade_here; build.level_glyphs + screen_level; hqlevel.check_hq_once (fact hq_checked).
Chu du an (19/12/2026): tran kieu Chien dich trong Tinh bao chi dung khi dong chu du doan mau do; vang ("The luc can bang") va xanh deu danh. Luat thua lien tiep 3 lan van giu.
In the code: campaign.battle_unless_red / pred_color, notify.note_pred (co "red").
Chu du an (19/12/2026): "Chien dich chua bao gio biet ne chuong ngai vat". Nguyen nhan goc khong phai thieu nhan dien ma la sai he toa do: duong co phoi canh (diem tu 270,-300) va camera chay theo doi quan, nen doi quan luon o x ~250 tren man. Quy moi vat ve lan that tai hang doi quan roi moi chon lan.
In the code: bot/steerview.py, battle.world_view (false = cach cu), tools ghi khung logs/steer_rec.
Chu du an (20/12/2026): tiep te toi da 2/2, KHONG cong vao so quan doan; phan quan bi gioi han boi so quan doan (farm 2, nha chinh > 19 thi 3, tai khoan chinh 5). Gui tiep te truoc, roi phan quan, tran chien dich sau cung. Cung mau ghim = cung cap do: tran chien dich thua hoac du doan chu do 1 lan thi bo mau do toi khi luc chien tang; mau tiep te bi khoa thi nho, khong bam xem lai. Lam tiep ghim moi toi khi het.
Nguyen nhan farm chi gui 1 doi: so quan doan doc sau khi gui da gom doi vua gui, nhung bot van cong them 1, nen 1/2 thanh 2/2.
Tri nho "du doan thua" khong co tac dung khi tai khoan chua co tran thua nao duoc ghi (ham thoat som), nen mot mau bi bam lai hon 200 lan.
Chu du an (20/12/2026) thay #0 lap lai nhieu. Do: 43 % luot ghe la chup qua ADB; cham do mo lai dung viec buoc rieng vua lam (nghien cuu 116 phut/ngay vo ich, lien minh 62, huan luyen 32), va buoc rieng lam lai viec cham do vua lam (thua chien dich 2 tran / luot). Nen: chup bang ham co san cua LDPlayer (4 ms, anh giong het ADB), va lien minh / chien dich / nghien cuu / huan luyen / loi choi chi lam 1 lan moi luot ghe.
Chu du an (20/12/2026): hut tai nguyen khi chi gui thu thap thi khong doc toa do can cu nua. Cu cham doc toa do mo menu "Chiem linh", chi cam trai moi can; doc hong con lam bo ca viec gui quan (#5). Man quan doan ghi khong con binh linh thi dung ngay, khong thu mo khac.
The activity hub tab "Ngoi Sao Chien Tranh" keeps a red dot while its claim button is grey: the reward needs a hero at 2 stars. The bot now presses the green "+" beside the condition, raises the star only when the star button itself has a red dot, and comes back to claim, once per 12 hours. A tab opened twice for nothing rests 3 hours. Resource-drain visits also claim the timed login chest, after troops are sent.
In the code: bot/modules/notify.py war_star, hub (deadspots "hub_tabs"); bot/runner.py hut_ok.

## Tried and ruled out
Them nguong do day 0,65 (nhu ban sua 11/12 cho mang do tren hinh xe): bo, vi tren anh da luu co huy hieu so do 22x20 do day 0,6 van la that. Khong siet nguong mau chung: cham do ruong Qua ky dieu toi hon cham thuong (learning 24/11).
Noi loi _barricade (cho lan mau do / khoi cao hon): khong lam - dung luat do de loai mech dich va dam linh, noi ra se them vat can gia.
Bot tu dang nhap #1 tren gia lap roi nhuong may cho chu du an: chu du an bac ("Khong dang nhap #1", "Toi tu login bang dien thoai").
Chi doc dong tren khi chu ca nut rong: khong chay vi ket qua la rac chu khong rong.
Chan cuop xe khi ctx.march_full(): 17/12 #1 bo 11/15 lan vao cuop xe vi "het quan doan ranh", vi gather cuoi luot truoc da gui het quan doan. Sai, vi cuop xe khong can quan doan ranh.
Chi cho mui ten xanh hoac cho man dung yen: khong du, anh that #9 va #3 cho thay mui ten da hien, ban do dung yen nhung Co giap chua ve ra. Tang wait co dinh: khong an, cho sau cham tra ve ngay khi man vua doi.
Dung lai khi loai dang mo da du quan: sai, log 18/12 #3 67 lan, #6 54 lan thoat ngay ma khong xem hai loai kia. red_dots mac dinh khong thay cham tren tab (mau do toi, V ~195, H 8) -> dem diem do theo o co dinh.
Cleaning the old learned-duration table: dropped, nearly every sample was polluted, so a new table starts empty.
Reserving a legion only after rebels had starved that day: gathering sent legion 1 while 2 of 10 rallies were done, and it was away for about two hours.
Doi scale / them vien trang cho OCR ca dong "Cap hien tai N": "10" van ra "1". Chi cat sat phan so moi dung (6/6 anh).
Nhan bang anh mau chu: bo, kho anh khong co man nao chu do; dung mau chu.
- Tin vi tri doi quan do bang dong phuc xanh tren man: dung yen ~250 du da sat le duong, bot keo mai va nhac tay dat lai (moi lan 1,2-1,8 s).
- Do diem tu bang sai khac mau nen: khong du nhay. Do bang quy dao con lan / cong luc tay khong keo thi ra ngay (382 cap).
- Nhan con lan bang khoi xam, loai khi dinh mau do: mat con lan co linh dung truoc (12/13 khung tran #4).
Ngoi cho hop dang nhat xong khi van con ghim khac: bo, lam ghim khac truoc.
Cho quan doan ve: van khong cho (11/12), chi nhin lai so that mot lan.
Bo han tran chien dich khi da thua du 3 lan: sai, luat cu van cho danh khi game ghi Thang toan dien. Dua Tinh bao vao danh sach 1 lan: khong, ghim moi sinh lien tuc.
Chi tat cam trai du phong (11/12) la chua du: buoc doc toa do van chay truoc do.
The list was not scrolling: wrong, there is one card that advances step by step and the small arrow is decoration. The hub icon's red dot being missed: wrong, it was detected on every real frame checked.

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
Mode dang chay la 'smart' (scheduler), agent tat - nguoi dung goi la "mode agent". Do tren ban sao memory.db: khong con tai khoan nao ready vi moc nghien cuu cu. Chua chay that. "doi ranh" (gather_retry_min 60) chua dong vao.

In the code: bot/scheduler.py plan_research, plan_rebels, zero_streak, build_gap_s, hq_waiting, plan_build; config rebels.idle_cap_min; tests/legacy/test_sched_idle_visits.py, test_scheduler_fixes.py.
Bot thua thi van doc "4/4 luot" nen tran thua co ve khong mat luot cuop. Luat luc chien hien tai (danh khi ho ve < ta x 1,10, power_margin 0,10, chu du an 11/12) cho thua: tu 10/12 moi tran co ho ve >= 83 % luc chien ta (#1 ~227-229 tr) deu thua (19/19), moi tran thang deu <= 83 % (30/30). De xuat nguong 80 % chua duoc chu du an duyet.
Lan pytest fail truoc do trong phien la test scheduler cu, khong lien quan sua nay.

In the code: bot/modules/play.py loot() (bo kiem march_full sau "het luot hom nay"); tests/legacy/test_p7_plunder.py test_loot_ignores_march_full; config loot.power_margin.
Chua chay that. Bui cay gan tam co the bi coi la vat (anh #9 co bui lech 43,62 px, nam ngoai nguong 45). Het 6 s van cham nhu cu. Bot dang chay phai khoi dong lai moi nap.
In the code: bot/mapwait.py wait, wait_popup; gather.wait_search; tests/legacy/test_mapwait.py (anh fixture chi co local).
Chua chay that; chua co anh man ngay sau khi bam Huan luyen, neu khong thay hang tab thi ve cach cu (mo lai bang). Truoc day cap linh doc rong vi tieu de 2 dong, log ghi nham T4 thanh T3.
In the code: bot/modules/train.py tabs, wait_tab, train_tabs, train_here, parse_tier.
Not run live yet. When the legion screen opens no tab is selected, so legion 1 must be tapped too. On Mondays (gather day) nothing is reserved.
Chua chay that. Lan doc dau cua tai khoan moi duoc tin ngay, nen mot so doc sai o lan dau se bam lai lau.
Chua co anh that chu do; lan dau gap se luu logs/shots/*intel_pred_red*.
Con lan chi nam o 3 lan -225 / 0 / +225, nua doi hinh + nua con lan ~217 -> phai sang han lan ben. 38 -> 2 / 113 con lan quet trung la MO PHONG phat lai, chua chay that. Thanh mau trum va dan khop anh mau con lan o muc 0,6 -> can them diem "rang" doc.
Chua chay that. Nut xam khi dang co hop nhat do co the la do het luot 2/2, nen khong nho la mau bi khoa.

In the code: bot/modules/notify.py intel, confirm_departure, blocked_classes, locked_classes, legion_back; bot/intel_rules.py plan_pins; config intel_guns_lose_streak, intel_locked_h, intel_max, intel_rescans; tests/legacy/test_intel_separate_limits.py.
Luat "co cham do la phai mo" van dung, nhung nghia la it nhat 1 lan moi luot. Khong bo lan doi chieu ADB dinh ky: do la cho duy nhat phat hien may treo. Khoang cach toi thieu giua 2 khung giu cho cac vong dem theo so khung. Bo lai tran van gioi han 3 khung/giay vi da chinh o toc do do.
In the code: bot/ldshot.py, bot/device.py _shot_any, bot/visit.py ONCE, bot/modules/reddots.py, bot/runner.py, bot/modules/research.py fresh_skips; config ldplayer.screencap.fast*, battle.stream_fps.
Toa do tren web la so da luu; can cu doi cho thi so nay cu.
In the code: bot/modules/siphon.py needs_base, bot/modules/gather.py no_soldiers.
Not run live. No picture exists of the screen behind the "+"; the first press saves logs/shots/*war_star_plus. That the dot means "enough shards" is a guess. If that screen is not the hero detail, the bot only goes back.
