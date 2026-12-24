---
title: "Ba cong tac xay gop thanh mot cong tac Xay dung, khi chay van la ba buoc rieng"
author: Trần
date: 2026-12-20
branch: bot-bam-it-hon-r1-r4
cost: { minutes: 198, tokens: 3579191 }
id: l-568c745e
scope: repo
status: active
src: agent
touches:
  - config.yaml
  - web/index.html
  - web/options.py
  - bot/modules/mission.py
  - bot/modules/daily.py
  - bot/modules/autorally.py
  - bot/modules/notify.py
  - bot/modules/hero_up.py
  - bot/state.py
  - bot/modules/siphon.py
---

## Decided
Chu du an (20/12/2026) thay "Xay theo nha chinh", "Xay cong trinh moi", "Xay theo NV" giong nhau, muon gop lam 1. Gop cong tac va dong so lieu tren web; ben trong van la 3 buoc vi lich, xa viec, gian chu ky va tri nho deu theo ten tung buoc, va moi buoc vao mot man khac nhau trong game.
In the code: config.yaml `modules_merged: {upgrade: [construct, quests]}`, ep trong `Store.cfg_for`.
Chu du an 20/12: #1 bo sot ghim Chien dich vang / tim. Bot nhan ghim qua vong tron o chan; ghim khac de len che vong do thi ghim phia sau coi nhu khong co. #1 chi lam vang / tim nen ghim xanh nam de mai, bot ket luan het ghim va cho toi gio lam moi (8 gio). Nay nhan them theo bieu tuong + mau dau ghim, cham lech ve phia khong bi che.
In the code: `intel_pins.covered_pins`, goi trong `notify.intel`; do tren data/intel_snap: 191 ghim vang / tim bi sot -> con 1 (ghim mo).
Chu du an 21/12 gui anh "Le hoi Giang sinh": tab Qua ky dieu chi nhan ruong Mien phi, tab San kho bau chi vao tab con Nhiem vu hang ngay roi bam nut Nhan xanh. Man nay la su kien Su menh cu nhung icon cay thong khac nen buoc mission bao "khong thay icon"; duong vao that la notify.hub qua cham do.
In the code: `mission.festival_tab`, goi trong `notify.hub` truoc champion / claim_content.
21/12 chu du an: Tinh bao #4, #5 con nhieu ghim ma bot lam 0. #5: observe doc luc chien 2.948.195 thanh 27.179.275 (them chu so) dung luc thua ghim guns-gold -> moc thua 27 trieu, luat "chi danh lai khi luc chien tang 5 %" khong bao gio dat. Sua: bo lan doc lech qua 1,5 lan lan truoc (doc lai 2 lan cung so thi nhan), va quen moc thua lon hon 1,5 lan luc chien hien tai.
In the code: `ocr.sane_power`, `ocr.reject_confirmed`, fact `power_reject` trong observe; `intel_rules.BAD_BASE` trong `lost_gate`.
Chu du an 22/12/2026: so quan mot quan doan mang duoc = 250 x cap tuong + phan cong them cua Sanh chien tranh; mac dinh coi Sanh chien tranh = cap nha chinh - 1. T3 tai trong 20 moi linh. Nghien cuu ruong hang cong them tai trong (toi da: I 3% / 6% / II 8% / III 15% theo loi chu du an).
Sanh chien tranh cap 1..20 cong: 200 400 600 800 1000 1200 1400 1600 1800 2000 2200 2400 3000 3600 4200 5400 6600 7800 9800 11800. Gioi han tap ket cap 1..20: 70000 toi 220000 (moi cap +10000, cap 1..16), 239625 285750 343875 402000.
In the code: chua dung o dau; bot van doc tai trong that tren man quan doan (`gather.read_load`, fact `march_load_max:<loai>`).
Chu du an 23/12/2026: khong con gioi han T3 co dinh. T3 = so quan doan x suc chua quan doan chinh (nha chinh < 19 co 2 quan doan, tu 19 co 3); T4..T8 = suc chua 1 quan doan chinh.
In the code: `train.target_for`, `train.corps`, `gather.read_caps` / `note_caps` (fact `legion_cap` = suc chua lon nhat tung loai, giu 3 ngay).
Chu du an 23/12/2026 "tat config gioi han quan doan": bo `train.troops_per_march` (mac dinh 1200, settings.json dang de 6001) va o tren web. Muc luyen chi con theo suc chua quan doan doc trong game; chua doc duoc thi khong gioi han.
In the code: `train.target_for` tra None; khoa cu trong data/settings.json khong con tac dung.
Chu du an 23/12 gui 5 anh: Hoat dong -> tab Cuoc thi Lien minh -> Bao danh -> Dieu dong -> Doi hinh de xuat -> Luu -> dong bang Thong tin doi hinh. Lam thanh may trang thai theo man dang hien vi chua biet chac thu tu man that.
In the code: `bot/modules/allywar.py`, goi trong `notify.hub` truoc champion.
Chu du an 23/12 (3 anh), ghi de luat cu "khong cham San kho bau": tich "Bo qua hoat anh", tung het xuc xac thuong, bang qua cham ngay duoi khung de dong nhanh.
In the code: `mission.treasure` / `roll_dice`, goi sau nhiem vu ngay trong `festival_tab`.
Chu du an 23/12: them su kien tan cong nguoi tuyet. Chi ton bong tuyet dang co; goi tu cac tab khac cua man Le hoi vi icon nguoi tuyet khong co cham do.
In the code: `mission.snowman`, goi trong `festival_tab`.
Chu du an 23/12: lam gon man tuy chon, ho tro dien thoai. Dien thoai mac dinh gap moi nhom; Shift+bam khong co tren dien thoai nen chu giai doi thanh "bat lai = xuong cuoi".
In the code: `web/index.html` (details.ogrp, localStorage `ogOpen`), `hint` trong `web/options.py`.
Chay that 23/12 #6: moi lan vao chi tung 1 lan vi bang "Chuc mung nhan duoc" bi loe sang (anh mau chu chi 0,61), va vi ket o bang nen nguoi tuyet cung khong mo duoc. Nhan them bang vien duoi cua bang.
In the code: `mission.reward_popup`, `templates/mission/reward_frame.png`.
23/12 chay that #1: cham nham o dat trong luc tim phan quan -> cam (270,452) het luot ghe -> Tinh bao bo sot ghim (log "bo diem ... can cu nguoi choi / diem da mo menu"). Xoa lenh cam pham vi "world" moi lan cho ban do tai muc tieu moi.
In the code: `TapGuard.forget`, goi dau `mapwait.wait`.
Chu du an 23/12 "gui not di": chi giu 1 quan doan khi doi manh nhat (legion_levels) con o nha. Kiem bang cach mo man quan doan va xem tab doi do co tuong khong.
In the code: `gather.run` (ctx.reserve_probe) va `pick_legion`.
Chu du an 23/12. Sau moi ruong: dong bang toi khi doc lai duoc tieu de tab roi moi tim cham do tiep.
In the code: `notify.zone_close`, `zone_chests`.
Chu du an 23/12: dot cuoc xong (het cham do "Cuoc cua toi" / het diem) thi nho gio theo dong ho "Se mo tran dau sau", toi do moi vao; luot cuoc reset sau tran.
In the code: `champion.countdown`, fact `champion_until`, `champion.SKIP` (hub va event_tiles).
So xuc xac va so bong tuyet doc bang nguong sang + vien trang, khong dung Otsu mac dinh: tren anh that da luu, kieu mac dinh tra rong voi hau het so hai chu so, va bot coi rong la het nen dung tung / nem. O cat so khong duoc dinh vach mau sang ben duoi.
In the code: bot/modules/mission.py `_count` (dice bright=170, snow bright=150, pad=10); tests/legacy/test_festival_counts.py.
Thay ghi chu truoc ve o bong tuyet: nguong sang cho OCR van tra rong voi so mot chu so, nen bong tuyet doc bang anh mau 10 chu so cat tu anh that. So xuc xac van dung OCR.
In the code: bot/digits.py, templates/digits/counter.png, mission.snow_count.
Man su kien le hoi, tab nhiem vu hang ngay chi bam nut Nhan xanh. Khong goi ham nhan ruong moc diem.
24/12/2026, chu du an: bot bat "Tu dong gia nhap tap ket" trong buoc lien minh, khong lam buoc moi (lich ghe va
thu tu buoc giu nguyen). Trong hop thoai chi tim nut gat OFF/ON theo mau, moi o tick tinh theo do lech co dinh.
Thuoc the luc dung nut bong "X<n>". Tang cap tuong theo o, so quan doan x 3, chi sang o sau khi hien dong do
"Dieu kien tang cap"; het EXP thi dung. O ⚡ thanh tren khong doc nua.
24/12/2026, chu du an: tick "Tai khoan chinh" theo may (nhieu tai khoan); Store dien main_accounts vao moi cfg,
khong con so sanh voi mot main_idx. Mo co day mui ten xanh ket thuc o do = can cu khac dang keo quan toi, bo mo.
Bang "Dang de" tren web sua / xoa duoc.
24/12/2026, chu du an: mac dinh 1 tho, chi 2 khi thay 2 o tho dung duoc. Game bao x/2 ca voi tai khoan chua mua nen
phai nhin bang tho. Moi ngay cham icon bua mot lan de doc.
24/12/2026, chu du an duyet "Lam ca ke hoach": so xuc xac va bong tuyet doc bang anh mau theo tung kieu chu; moi luot
ghe vao su kien mot lan, vao khong duoc gi thi nghi 1 gio; man su kien khong quet chung.
24/12/2026, chu du an: xe SR/SSR thue ho tro 1 lan/ngay; khong co ai du luc chien thi tu di (thay luat de xe trong
24/11); nguoi du luc chien deu ban thi cho, SSR 5 lan, SR 3 lan, roi tu di. Cuop xe va muc luc chien thue dat theo
tung tai khoan.
24/12/2026: chi thue ho tro khi xe SR/SSR cho tinh the. Nhan tinh the tren popup xe cua minh bang anh mau nhu khi
cuop xe.
24/12/2026, chu du an: so may chay cung luc toi thieu 1, khong co toi da (bo luat "toi da 2" ngay 18/11).
24/12/2026, chu du an can ho tro setup khi doi so instance: hop "May LDPlayer" tren web (chon may, chinh cau hinh,
chep may). Chi cho lam khi bot da dung.
Chu du an (24/12/2026): so may va so tai khoan khong con co dinh, chay N may song song thi moi tai khoan tu chia vao may ranh (bo luat so chan may dau, so le may sau). May dang giu san tai khoan do duoc uu tien, va nho lai may nao giu tai khoan nao qua lan khoi dong lai.
In the code: bot/accounts.py pick_vm; bot/runner.py _assign / _pick / _blocked / _quiet_unknown_hosts; data/vm_accounts.json.
Chu du an (24/12/2026): agent la mac dinh. Agent chay cuoi luot, lich cu giu nguyen ca buoc thu thap; agent chi lap cho con trong va hen ghe lai theo gio quan ve. Agent cung theo cong tac tung buoc cua tai khoan.
In the code: config.yaml agent.enabled; bot/runner.py run_account (sau vong buoc); bot/scheduler.py; src/aowbot/infrastructure/legacy/actions.py.

## Tried and ruled out
Nhap 3 ham run thanh 1 module: khong lam, mat kiem soat nhuong tho va gian chu ky rieng tung buoc ma khong bot thao tac nao.
Do loi cho thua tran / khoa lop ghim: ghim Chien dich cua #1 tu 17/12 deu thang, khong co tri nho khoa. Chi do loi cho ghim xanh bi loc: dung mot phan, nhung khong giai thich ghim vang / tim.
Quet chung (claim_content / tap_red_dots / event_tiles) tren man nay: thung dau do "20K" tren goi tra phi bi nhan la cham do, cham ra tooltip, "dot_gone" nen bi tinh la co ich -> 9 lan / luot, log "lam 9" gia.
Tinh suc chua tu cap tuong + bang Sanh chien tranh: bo, bot chua doc cap tuong va bang chi toi cap 20; man quan doan hien san "dang xep/suc chua" cho 3 loai quan (mau so dung ke ca khi nhieu quan thieu).
Doi psm / cat sat chu so cho Tesseract: van rong. Tron anh mau chu so xuc xac voi bong tuyet: hai co chu khac nhau, lam truot "2", "4".
Dung lai ham ruong moc cua man Su menh cho tab nay: nhan theo mau tim nen o thuong xuc xac bi coi la ruong,
bi cham moi lan ghe va khong bao gio nhan duoc gi.
Nguong do day nut gat 0.5: nut OFF co num trang che gan nua nen truot. Vung OCR rong quanh bong X18 doc rong,
phai cat sat chu.
Chi tim mui ten xanh gan tam mo: day di ngang qua cung khop, nen doi mui ten chi o mot phia cua mo.
Chi doc bang khi game bao het tho: voi mac dinh 1 bot khong bao gio thu cong trinh thu hai nen khong bao gio thay
bang cua tai khoan 2 tho.
OCR va mot dai anh mau cua rieng o bong tuyet: chu so con lai (8 xuc xac, 7 bong tuyet) doc rong, bot dung o dung so do
va khong bao gio dung tiep. Nhan anh theo so OCR doc luc chay cung sai nhieu (38 that ra 98).
Tim nut theo mau (buttons.with_text): nut xam bao hoa 0 nen bi bo sot, "dang ban" trong nhu "khong co ai".
Dem diem anh xanh nhat: anh that xe N (hom vang, tang toc, the xanh, khong tinh the) van ra "co"; log 310/310 xe
deu "co tinh the". Anh mau cho 0.44 tren xe do, 1.0 tren o tinh the that.
Chi bo max cua o nhap tren web: khong du, con bi cat o nhieu noi va boi ldplayer.max_running.
Tao may trong roi cai game: mo game lan dau sinh khach moi chua co trong kho, bo doi tai khoan tu choi ghi de ->
dung chep may dang dung (dinh danh tren ban chep da co trong kho). Tu xoa dinh danh la tren may moi: khong lam.
Dung may mac dinh khi khong con may ranh: bo, may do co the dang chay tai khoan khac nen phai bo luot.
Cach cu (agent thay buoc thu thap, chay dau luot): bo, vi gui quan som chiem het quan doan, cuop xe / phan quan / tinh bao bi bo.

## Watch out
Ngay truoc khi gop, xay cong trinh moi dang tat o moi farm; bat cong tac chung la no chay lai. Muon tat rieng thi bo `construct` khoi `modules_merged`. Tat cong tac chung van nhan thuong nhiem vu.
Anh data/exp/crops dat ten theo hash hinh nen mau trong anh co the la cua lan cham khac; xem gio sua file truoc khi tin. Chua chay that.
Tab Nhiem vu hang ngay dang chon khop mau chi 0,78 -> nguong 0,7 va phai thay icon Qua ky dieu o hang tren cung. Script thu OCR doc rong neu quen ocr.init. Chua chay that.
Chay that #0 21/12 22:33: icon cay thong duoc mo tu buoc quet cham do (reddots._open_dot), buoc nay goi notify.hub voi cards=True; ban dau festival_tab chi chay khi cards tat nen nhanh le hoi khong bao gio chay, bot van cham thung dau (225,768) 9 lan. Moi duong vao hub phai di qua festival_tab. Icon Qua ky dieu khop 0,83, sat nguong chung 0,82 -> dung nguong rieng 0,7 (600 anh logs/shots khong anh nao khop >= 0,65).
#4 khong co loi doc so: ghim guns tim / xanh / vang bi bo theo dung luat chu du an 20/12 (thua hoac du doan chu do 1 lan -> bo mau do toi khi luc chien +5 %), luc chien farm chi tang ~1 %/ngay nen ghim don lai nhieu ngay. Doi nguong la viec chu du an quyet.
So that da doc: tai trong kim loai / thuc pham ~ 20 lan hop kim (#1 3087951 / 154397), tuc o man hop kim tai trong ~ so linh. Farm mang ~12-17 nghin linh moi quan doan, trong khi `train.troops_per_march` dang la 1200. Bang chua co cap tren 20.
Doc dong do bang OCR: icon dinh vao tu so ("5111398/111398") nen chi lay mau so. Vi tri dong = hang tab quan doan + 21 px. Chua chay that; chua doc duoc thi van theo `troops_per_march` 1200.
Nut Dong do cua bang doi hinh khop `common/btn_close` (0,96), khong phai btn_x (0,73). Chua chay that; khong chon duong (Trai / Giua / Phai).
Nut "+" canh so xuc xac la mua bang kim cuong. Chua chay that: chua co anh cua hang trong gio va anh o tich da chon.
Chua chay that: chua biet bang thuong sau cu nem trong ra sao; man la thi luu anh `snow_unknown`.
Xem thu giao dien bang web gia doc-only (create_app voi runner gia, Store khong ghi), khong dong vao bot dang chay.
Chu du an bao so xuc xac / bong tuyet doc sai; tren cac anh co duoc (48, 116, 23) doc dung. Da them luu anh `dice_read_<so>` / `snow_read_<so>` de doi chieu, chua sua cach doc so.
Cung luc #1 con 1 quan doan ranh do luat de danh cho phan quan (legion_levels): doi manh nhat co the dang di ngoai nen giu mot doi yeu vo ich. Chua sua, cho chu du an quyet.
Khi doi manh nhat o nha va la doi ranh duy nhat, ton them 1 lan tim mo roi quay ra. Chua chay that.
Chua co anh that cua bang qua; lan chay dau luu `zone_chest_popup` trong logs/shots de kiem. Chua chay that.
Neu tra ve None cho tab nay thi event_tiles van cham vao cham do nut "Vao lich thi dau". Chua chay that.
Khi thu OCR bang script rieng phai goi ocr.init truoc, khong thi moi lan doc deu tra rong ma khong bao loi. Do tren logs/shots *_read_* (ten file ghi so doc duoc luc chay). Chua chay that sau khi sua.
Net chu dut doc phai noi lai, nhung kernel cao qua se dinh chu so vao nen sang phia tren (anh chup lai kich thuoc khac). Chua chay that.
Ruong tim khong nam dung hoanh do moc van lot qua bo loc moc diem (moc = None khong bi loai).
In the code: bot/modules/mission.py festival_tab; bot/modules/daily.py ready_chests, milestone_targets.
Chua chay that. Duong vao man "Chien tranh lien minh" tu tab Su vu khi lien minh khong co tap ket nao chua co anh.
Anh chu du an co khung khoanh do: phai inpaint khi lam anh mau, khong thi nhan dien mau do sai.
In the code: bot/modules/autorally.py; bot/modules/notify.py level_in_order; bot/modules/hero_up.py slots, capped.
Chua chay that; anh chi la mot khung cat, chua biet mau duong quan cua chinh minh. Goi siphon.start phai dua cfg tu
store.cfg_for, base_cfg khong co main_accounts.
In the code: bot/state.py cfg_for; bot/modules/siphon.py mains; bot/modules/gather.py march_line_to.
Chua chay that, chua biet cham icon bua co mo dung bang khong (khong mo thi luu anh builder_panel_unknown). Chi co
anh bang voi o thu 2 khoa. Gia tri ghi de cu trong settings.json van dung cho toi khi doc duoc.
In the code: bot/build.py builder_slots, probe_slots, max_builders; bot/scheduler.py build_slots.
Chua chay that. Su kien moi co kieu chu khac thi phai gat them dai anh mau. Cong tac bat/tat phai kiem num trang: nut
mo phia sau hop thoai co the dung co va mau.
In the code: bot/digits.py STRIPS, bot/modules/mission.py festival_tab / festival_skip, bot/modules/autorally.py find_toggle.
Chua chay that. Chua co anh 540x960 cua bang Ho tro (bot luu support_list / support_unknown); nut xam = dang ban la
suy ra tu anh chu du an va yeu cau, chua thay dong ho cho.
In the code: bot/modules/mine_trucks.py grey_buttons, depart_high; bot/modules/play.py road_trucks.
Chua co anh that popup xe SR/SSR cua minh co tinh the: neu o vat pham khac co, bot se doc la khong co va tu di ma
khong thue. Bot luu anh mine_cargo o moi xe SR/SSR de doi chieu.
In the code: bot/modules/mine_trucks.py run -> play.has_crystal(ctx, img, CARGO_ROI).
Hien chi co 2 may LDPlayer va nhieu tai khoan chung may (accounts.hosts) nen dat 3 tro len chua chay them duoc may nao.
In the code: bot/state.py cfg_for dat ldplayer.max_running = schedule.parallel; aowbot.domain.rollout khong con HARD_MAX_RUNNING.
Chua chep thu may nao va chua chay that voi 3-4 may. Doi danh sach may se chia lai tai khoan theo so % so may.
In the code: bot/vmsetup.py, web/server.py /api/vms, ghi global.accounts.hosts vao data/settings.json.
Hai may mo cung mot tai khoan se da nhau. Vi vay khi vong auto bat dau, may dang bat ma chua biet giu ai thi tat game truoc (force-stop, khong dung du lieu). Cong cu dong lenh doi tai khoan khong cap nhat ban nho nay.
Agent la luat cong diem utility, khong tu huan luyen mo hinh. Chua chay that.
