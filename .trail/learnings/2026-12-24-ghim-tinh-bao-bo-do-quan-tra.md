---
title: "Ghim Tinh bao bo do, quan doan giu vo ich va Phuc loi nhan 1 dong: loi luat, khong phai ML"
author: Trần
date: 2026-12-24
branch: main
cost: { minutes: 255, tokens: 2346171 }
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
