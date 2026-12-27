---
title: "Ghim Tinh bao bo do, quan doan giu vo ich va Phuc loi nhan 1 dong: loi luat, khong phai ML"
author: Trần
date: 2026-12-24
branch: main
cost: { minutes: 436, tokens: 4426707 }
id: l-06dafa64
scope: repo
status: active
src: agent
touches:
  - bot/modules/rebels.py
  - bot/device.py
  - bot/runner.py
  - bot/hqplan.py
  - bot/modules/research.py
  - bot/modules/autorally.py
  - CLAUDE.md
  - bot/addacc.py
  - bot/build.py
  - bot/claimloop.py
---

## Decided
Chu du an 24/12/2026 (#1): ghim Tinh bao vang/tim con sot thi khong khoa bang toi gio lam moi, thu lai co gioi han; khong de danh quan doan khi moi cap phan quan dang bi khoa; nhan bang "Chuc mung nhan duoc" theo vi tri co dinh.

Doi thu thap T3 va doi danh phan quan T9/T10 KHONG xung dot: nut "Doi hinh de xuat" luc tap ket xep lai doi manh nhat tu cung mot tab (17,3 trieu -> 242,6 trieu) ma khong ghi de doi da luu.
Chu du an 25/12/2026: to hop 3 tuong da thua Phan quan Co giap thi lan sau gap dung 3 tuong do khong danh. Ly do: "Doi hinh de xuat" chi lay tuong luc chien cao nhat, nhung tuong cap A manh hon van thua tuong cap S yeu hon khi S di du bo ("Dong hanh Tuong"). Co 6 bo S, chu du an da gui anh 5.

Bot tu them (chu du an chua noi): thua cap N chi chan cap >= N; doi manh them 20 % thi duoc thu lai.
Chu du an (25/12/2026): tai khoan chinh phai co 4 quan doan danh duoc phan quan cap 25 va 1 quan doan danh duoc cap 30. Bot giu bo tuong S da luu cua tung tab, chon may bay, bo quan T3 thu thap va don quan bac cao nhat, ngay truoc khi xuat chinh. Khong can tang cap tuong.
Vi: nut de xuat don 3 tuong va may bay manh nhat vao tab bam truoc, doi thu ba chi con 65-68 trieu trong khi cap 25 can 73 trieu, cap 30 can 200 trieu.
Chu du an (25/12/2026) giao tu toi uu cho bot nhanh va thong minh hon. Do log 24 gio roi sua theo cho ton nhat:
- Doc chu bang thu vien trong bo nho thay vi mo mot tien trinh moi lan: 13 ms thay 244 ms, 1.024/1.024 doan chu that giong het.
- Agent cuoi luot khong lam lai buoc vua chay va khong quan sat lai khi viec khong lam duoc gi (truoc do chiem 41 % thoi gian may).
- Khi moi nhanh nghien cuu cham moc, nang So Cong Nghe truoc nha chinh mot lan. Moi farm ket cap 11 tu 16-20/12 vi bot chi bo qua node cham moc.
- Thu thap tim loai nha chinh dang thieu truoc, ke ca dau; dang cho tai nguyen thi khong luyen linh bac 4 tro len, bac 3 van luyen.
In the code: bot/tessapi.py, research.lab_first, gather.need_first, train.hold_for_hq, execute.run_session, deadspots half/off.
Sau khi bam "Nhay" o bang nghien cuu, game chi dua camera ve thanh pho va dat mui ten xanh tren noc So Cong Nghe: phai cham toa nha roi moi co menu Tang cap. Sau khi cham "Tang cap" thi cho toi khi THAY nut cua man nang cap (toi da ~5 giay, menu con thi cham lai 1 lan).
Doi phan quan bi game che yeu thi luu anh doi hinh ngay truoc luc Xuat chinh de tim dieu kien that.

In the code: research.go_lab / jump_building, build.wait_screen, rebels.keep_weak (logs/inv/rebels_weak), anh logs/inv/lab_jump*, upgrade_no_screen.
25/12/2026: a shared machine hung, restarted itself, and LDPlayer rewrote its config with only the identity keys: resolution, ADB and root were gone. The game still ran, but the fast screenshot fell back to slow ADB for good, because config is only repaired while a machine is off and shared machines are never turned off. At the start of a visit, if all of our keys are missing, the bot now quits the machine, repairs it and starts it again, at most once every 2 hours. Proven live: 42 seconds.
In the code: LDConsole.config_lost / heal_config in bot/device.py, called from bot/runner.py before ensure_root.
25/12/2026, the owner approved: once every research branch waits on the Research Lab, the lab is upgraded before the main building, even while the main building is saving resources. It costs about 5 times less (1.1M vs 5.7M food) and unlocks research. If resources are short, the bot remembers the amount, gathers that type first and stops the main building from spending it, for at most 24 hours. This overrides the 16/12 rule only for the lab.
In the code: lab_state / lab_need / holding in bot/hqplan.py, lab_first in bot/modules/research.py.
25/12/2026, the owner: joining alliance rallies and the game's own auto-join switch are the same thing, since both attack mech rebels. One web option now controls it. When it is off, the bot turns off the in-game switch it had turned on and spends no stamina potions on it.
In the code: rebels.join_mech_rally, bot/modules/autorally.py (turn_off, due). alliance.auto_rally no longer exists.
25/12/2026: the main account sat idle for hours because after drinking 2-3 stamina bottles the bot could not read the new number, fell back to the old one (6 or 7), logged "no bottles left" and waited 2 hours. Three times that day. It now taps a legion tab to make the number appear, and if it is still unreadable adds 10 per bottle used.
In the code: stamina_ok / read_stamina in bot/modules/rebels.py.
25/12/2026. If the map has not moved after a mech rebel search, there is no target of that level nearby: go to the next lower level at once. The game does say so in a short message ("no qualifying rebels in this area"), confirmed live on the main account at 19:23.
A sent legion used to be remembered as busy for 60 minutes although it is home in about 6. If the bot remembers more busy legions than the map shows marching, it now forgets them and looks again.
In the code: mapwait.camera_stayed, rebels.search_target, rebels.drop_stale_busy.
25/12/2026. When arranging troops, scroll the list back up until it stops moving, dragging at the left edge (owner's advice), before filling. Three fixed swipes left the tier 10 tank row hidden, so tier 9 went out while 271,805 tier 10 were idle. After the fix: all tier 10, 242.6M power instead of 226.6M, seen live on the main account.
The stamina number on the legion screen does not refresh after drinking potions (showed 12 while the real value was 42). Use the larger of the number read and the old number plus the potions used.
Owner: test troop arranging on the team setup screen without pressing Save; no need to wait for a legion to come home.
In the code: squad.to_top, squad.SCROLL_X, rebels.stamina_ok, rebels.stamina_refill.
25/12/2026, owner: do not arrange planes, only troops. The bot keeps each legion's saved heroes and plane and only fills the best troops.
It no longer presses the game's recommend button when a legion is weak, because that button swaps heroes and planes. A weak legion is skipped and remembered for 3 hours. One visit now sends every able legion, within the daily target of 5.
In the code: rebels.prepare, rebels.rallies_left, rebels.weak_ttl, config rebels.squad_planes and squad_weak_min.
Chu du an (26/12/2026) giao toan quyen lam bot nhin tot hon va co tri nho. Cham do chiem 40 % gio may. Bieu tuong chua co buoc rieng chi mo lai khi so tren cham doi, cham da tung tat, het gio cho, hoac sang ngay game moi. Ly do: tren anh 24-25/12, 91 % lan thay lai thi so y nguyen, nghia la phan con lai bot khong nhan duoc. So sanh so bang hinh chu, khong OCR.
Cham do tren thanh pho phai la dia tron do. Chu thap do mai benh vien va thung hang tung bi mo nhu cham do.
In the code: bot/iconbook.py, bot/badges.py is_badge, bot/screens.py is_gate va save_unknown.
Chu du an 26/12/2026: tai khoan khong co viec thi khong ghe, tat game cho toi luot ke; mo lien minh duoc di trong ngay chien tranh.
Do 36 gio: 272 luot ghe do su kien observe_due cua agent, 109 luot chi de doc gio thu mo. Agent nay chi chay cuoi luot ghe theo lich.
In the code: bot/scheduler.py (visit_gap_s, plan_intel, plan_gather), bot/runner.py (_close_idle_games), bot/war_recall.py (ally_rows).
26/12: chu xanh ngoc cua dong ho khien nam tren nen trong suot nen anh xam doc rong 18/25 lan; tach theo mau (min(lam, luc) - do), 2 lan doc trung moi nhan. Nut "Dung" khien 12h khop nut "Dong" man ket qua tran 0,87 (nut that 1,0) nen rieng mau nay can 0,93.
In the code: bot/modules/observe.py read_shield_left, bot/vision.py STRICT_TH.
Chu du an 26/12/2026: khong dang nhap chi de xem gio. Do 707 lan gui: thoi gian thu thap = tru luong / (toc do goc x he so); he so co dinh theo doi tuong, chi nhay bac. Gio ve = gui + 2 x di + thoi gian do. Doi nao o mo nao cung nhan bang chinh toc do nay khi nhieu doi cung o ngoai.
In the code: src/aowbot/domain/gathertime.py, bot/gather_dur.py, marches.link_dispatches(fit=...).
Chu du an (26/12/2026):
- Bang quan doan -> cap da bi chu du an XOA co y tren web: tuy chon cap 30, 25 la du. Bot tu suy ra: quan doan 1 = cap cao nhat, 2-5 = cap thap nhat.
- Game canh bao luc chien khong du: tai khoan chinh van dong y (nut "Buoc deu"), thang / thua xem trong Thu -> Bao cao. Chu du an da thu tay: ca 5 quan doan #1 thang Lv.25.
- O Tim kiem cua game luon tinh tu can cu; cap tang dan ve trung tam (280,280). Bot nhay bang "Nhap toa do", keo ban do quet theo o vuong 8x8, nho toa do con da thay / da danh.
- Chi danh "Phan quan Co giap", khong danh "Phien quan".
Chu du an (27/12/2026) hoi vi sao bot de khien 1h len khien 3 ngay tu bat tay (#12, mat 47 gio). Game khong cong don khien: khien moi thay khien cu, Hiep uoc chuan bi xong cung tu ghi de. Nen truoc khi bam Dung phai so voi khien dang co, va khien nguoi choi tu bat phai duoc tinh nhu khien bot bat.
In the code: `warday.recorded_until` (dung chung `scheduler.shield_until`), `defense.recheck_left` truoc khi hanh dong, chot chan cuoi `defense.keeps_longer`.
27/12/2026, chu du an bao #1 "con ca dong dang cho" du bot ghi "het ghim, cho 23:00". Dong ho "Lam moi lan sau" chi bao 07/15/23h VN, nhung game con sinh them ghim vang / tim luc 19h va 03h VN. Bot khoa Tinh bao toi gio tren dong ho nen moi tai khoan bo tron 2 dot moi ngay. Nay cho moc nao toi truoc, va luot ghe vi viec khac thi nhin lai bang neu da 60 phut chua nhin.
In the code: intel_watch.next_spawn / mark_empty / recheck_due, scheduler.plan_intel, notify.intel_spawn_utc [12, 20], notify.intel_recheck_min 60.
Chu du an 27/12/2026: hoan thanh 1 tinh bao va nhan qua co xac suat moc them tinh bao moi. Con ghim mo (quan dang toi, chua nhan qua) hay viec dang do -> khong khoa, moi luot ghe deu mo bang nhan qua va quet lai.
In the code: intel_watch.mark_empty(pending=True), notify.intel bien moving.

## Tried and ruled out
Nghi Phuc loi chi nhan 1 dong vi o qua khong duoc nhan dien: sai. Bang qua van dang che (nut quay lai bi mo, diem 0,899 thay vi 1,0), vi diem khop dong chu chi 0,49-0,66 duoi nguong 0,75 do nen thay doi.
Doc ten tuong bang OCR: luc duoc luc hong (chu trang tren nen vang). So hinh the tuong thi chac: cung tuong >= 0,93, khac tuong < 0,5.

Coi "Xuat chinh thanh cong" la thang: sai, bot truoc nay chua he biet ket qua tran tap ket. Nguon that la thu, tab Bao cao; gio trong thu la UTC, den khoang 3 phut 10 giay sau Xuat chinh.
- Thay 1 tuong cap cao vao bo S cap 1: Robot cap 70 chi them 2,4 trieu vi mat hieu ung bo; doi may bay 4 sang may bay 1 them hon 30 trieu.
- Tang cap tuong bang EXP: khong lam, chu du an da tat cho tai khoan nay va khong can.
- Bam de xuat roi chia lai: 3 tab ra cung mot doi 94,5 trieu.
- "Tho xay ranh 91,6 %" la so sai: bao cao dem ca o tho thu hai chua mo khoa. That la khoang 21 %.
- Nho cham do vo ich bang vung 96 px quanh cham: chi khop lai 37 % vi nen thanh pho troi phia sau; cat dung bieu tuong 32 px khop 95-100 %.
- Lam thuc an "259" tuong la OCR mat chu K: khong phai, chuoi so khop voi viec tieu that.
- Cho "2 khung hinh giong nhau" roi ket luan: sai, thanh pho dung yen ngay ca khi man nang cap con dang tai (nghi la nguyen nhan #0 25/12 06:06, menu da mo dung ma van tra ve "none").
- Coi luc chien >= de xuat la du de danh phan quan: sai. #1 Lv.25 de xuat 73 trieu, doi 90 va 99 trieu bi tu choi, doi 84 trieu cua quan doan 2 lai di duoc.
- Doan theo mau thanh luc chien: khong duoc, vai anh da luu deu mau cam.
Restarting whenever a value is merely wrong: not done, a person may have changed it on purpose. Writing the config while the machine runs: never, LDPlayer overwrites it.
Longer waits for the upgrade screen: two attempts still failed because the screen was open but the Android toast "Superuser granted to Shell", queued after an account switch, covered the button. The bot now waits for the toast to go (build.toast_over).
Two separate options: the web one was off while the hidden config one stayed on, so the main account seemed to lose about 170 stamina to other players' rallies (by subtraction) and could not open its own. The old manual join, tapping each rally row, was removed.
"The account had run out of bottles": wrong. The stored tap records and button crops show every tap hit the Use button, and bottles were still used later the same day.
Better aiming or longer waits for "missed taps": 14 of the 15 recent saved frames show the camera still at home, so there was nothing to hit.
Matching the game's message with the existing picture: it never matched, so the check uses the camera, not the text.
First guess was that the drag on the tank row had not registered. Wrong: the row was not on screen at all; the stock number in the log (155,172 = tier 9) showed it.
Four legions at level 25 with troops alone: measured with all tier 10 troops, legions 3, 4 and 5 reach 50M, 66M and 52M against the 73M needed. Troops are already the best available, so only heroes or planes can close the gap.
Do gio lang phi bang dong log "mo ra khong lam duoc gi": sai, dong do gom ca lan bo qua ngay duoi 1 giay. Phai do bang cu cham that trong bang exp.
Hoc tu kho man la cu: 218/300 anh la man da biet, khoang nua so con lai la cua thep dang dong mo.
Loc su kien agent theo tung loai: bo, vi scheduler da hen cung cac moc do; hai bo lich song song moi la nguyen nhan ghe trung.
Dung so cham do lam thuoc do "co viec": bo, reddots tra > 0 gan nhu moi luot du khong nhan duoc gi.
white_clock / vote_clock cua dong hanh quan va nguong sang co dinh: khong doc duoc dong ho khien.
Trung vi 14 ngay theo tung (loai, cap, tab): it mau, cham theo khi toc do doi (lech <= 1 phut 57 % so voi 81 %). Lay mau moi nhat K=1: sai theo mau gan nham, nen can lap lai 2 lan.
- Dung camera o trung tam roi bam Tim kiem: game van tra con gan can cu nhat (do that 26/12).
- Nhan bang Nhap toa do bang nut "ve thanh pho" bien mat: sai, nut mo phia sau van khop anh mau.
- OCR so cap canh nhan: rong tren nen lanh tho xanh / do -> khop anh so.
Chi thu lai khien 1h khi bao hong (sua 26/12): lam mat them mot khien, vi lan dau that ra da thanh cong; loi nam o cho doc "1d:23:17:01" thanh 14 gio.
Nhan sai mau / bo sot ghim: sai. Go khoa (fact intel_empty_until) luc 22:29 la bot thay ngay va lam duoc cac ghim do.
Bang intel_change 10-16/12: khoang chua 19h co ghim moi 28/30, 03h 23/24, 11h chi 2/29.

## Watch out
Mat bang suc manh quan doan (rebels.legion_levels) cua #1 trong settings.json thi bot thoi bam "Doi hinh de xuat" -> dem doi T3 di danh -> thieu luc chien -> khoa 12 gio. Chua chay that.

In the code: Ctx.reward_msg, intel_watch.mark_left, notify.pins_left, rebels.can_attack_soon.
Chua co anh bao cao THUA that; dong khong ro thi khong ghi nho va luu anh vao logs/inv/rebels_report. Tap ket tu dong gia nhap cung sinh bao cao giong the. Chua chay that.

In the code: bot/rally_memory.py, bot/heroes.py (S_SETS).
- So do la tung doi mot. May bay 1 va quan bac 10 (xe chi 111.691) khong du cho 5 doi cung ra ngoai.
- The luc la gioi han that: 30 diem / tap ket, hoi 1 diem / 5 phut; Tinh bao va tu dong gia nhap tap ket dung chung.
- "Tieu hao the luc:0" nghia la muc tieu da chet: bam Xuat chinh ve ban do nhung khong doi nao di, truoc day bi ghi la da xuat chinh.
- So the luc chi hien sau khi cham mot tab.
- Chua co tran nao xac nhan thang bang cach nay luc ghi.
In the code: bot/squad.py, bot/modules/rebels.py (prepare, stamina_ok, stamina_wait), rebels.squad, rebels.squad_planes, instances.1.rebels.legion_levels, tests/legacy/test_squad.py
Bam nut "Nhay" sang So Cong Nghe va thu thap dau CHUA chay that; anh hai lan bam luu o logs/inv/lab_jump*. Khi nha chinh dang giu tai nguyen thi So Cong Nghe van bi chan (luat 16/12).
- Ban sua cho nut that CHUA thay chay that luc ghi (25/12 06:15).
- Dieu kien that cua canh bao luc chien chua biet; cap tuong / suc chua (52.225 so voi 111.398 moi loai) chi la phong doan.
`wm size` still said 540x960 while ldconsole list2 said 1280x720, so check list2 or the config file. Why LDPlayer wiped the file is not known.
The toast can stay for tens of seconds after a switch, so any template match on the bottom row early in a visit can miss.
The in-game switch stays on for 8 hours by itself, so only stopping the renewal is not enough. The bot turns off only switches it remembers turning on, not one the owner turned on by hand.
Not yet seen live: at 18:58 the account already had enough stamina. Separately, the Lv.30 search at 18:58-19:00 left the camera at home (3 saved frames all show the home coordinates), so the "missed taps" there were not aiming errors.
The two faults worked together: gathering kept the strongest legion home for rebels while the rebel step refused to use it.
The team setup screen has its troop counters at other coordinates than the rally screen.
Legion 2 reaches 94M alone and 86M after legion 1 has taken the tier 10 vehicles and infantry; it still won level 25.
The pencil on the team list renames the team; tap a hero picture to open the troop screen.
Kho man la tung day 300 anh roi ngung luu gan mot thang ma khong ai biet. Lan bo qua ngay (0 giay) khong duoc ghi vao so la mo rong.
Lenh ldconsole runapp hong ~80 lan / ngay, co luc ca hai lan lien tiep; mo bang ADB monkey thi an. Test chay dung ngay chien tranh se hong vi doc gio that.
back_out bam "Dong" truoc "<" nen bat ky nut xanh nao khop gan giong deu nguy hiem trong bang vat pham.
So lieu phat lai cua #1 (26 -> 67 %) co phan lac quan vi nhan doi bang chinh toc do da hoc. Chua chay that: 26/12 la ngay chien tranh nen khong gui thu thap.
- Mot con chi nhan 1 quan doan ("Cung mot ke dich, chi co the tao mot don vi quan doi"): game ve ban do nhu da di, bot tung ghi nham la da xuat chinh.
- Khi thieu bang quan doan, code cu coi #1 nhu farm: di doi mac dinh, Huy, khoa ca 2 cap 12 gio -> ca ngay khong danh.
- Chua co anh bao cao THUA that.

In the code: bot/rebelmap.py, bot/modules/rebels.py, bot/state.py (legion_table), config.yaml rebels.force_weak / map_sweep / map_jumps / sweep_s.
Dong ho khien tren thanh pho hay khong doc duoc; "co khien ma khong biet gio" khong duoc hieu la het khien. Khong thu dong khien dai hon khi mot dong bao "active". Chua chay that (ngay chien tranh ke 09/01/2027).
Doi khi ghim hien tre toi gan 1 gio sau moc, nen can ca luat nhin lai moi 60 phut. "het ghim lam duoc" chi dung tai luc nhin, dung suy ra ca dot 8 gio. Ban sua chua chay that.
Log "bo 1 ghim mo" roi "het ghim lam duoc" lien nhau (vd #1 27/12 08:15) la dau hieu cua loi cu.
