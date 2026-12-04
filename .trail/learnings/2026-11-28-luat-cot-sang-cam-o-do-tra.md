---
title: "Luat cot sang cam + o do chi dung trong thanh, loc do giao dien thay vi loc theo toa do x"
author: Trần
date: 2026-11-28
branch: p7-live-fixes
cost: { minutes: 171, tokens: 2270296 }
id: l-b409a551
scope: repo
status: active
src: agent
touches:
  - bot/modules/tutorial.py
  - CLAUDE.md
  - bot/modules/rebels.py
  - tests/legacy/test_p9_rally.py
  - bot/modules/campaign.py
  - bot/stepgate.py
  - config.yaml
  - tests/legacy/test_campaign_hard_retry.py
  - tests/legacy/test_stepgate.py
  - web/options.py
---

## Decided
- Chu du an bao #6 (29/11/2026) bam sai toa do: ra ban do the gioi, khung dau chua thay mui ten xanh nen luat "cot sang cam + o do" bat nham xe/quai do. Luat nay chi la huong dan TRONG THANH -> tren ban do the gioi (nut ve thanh) bo, de luat mui ten xanh lam.
- Khop nham trong thanh: toc nhan vat tren bang thong bao tro giup = "cot", toc do tuong + cham do icon cot trai = "o do". Sua bang cach xoa mau do o vung giao dien (cot icon trai, thanh nhiem vu/duoi) va bo cot dien tich < 90 px (tia sang vang nha chinh dang nang cap). Quet 2900 anh logs: 89 -> 46 lan bat.
- Chu du an (29/11/2026): ngay chien tranh khien la uu tien so 1 (khong khien = mat quan, mat tai nguyen). #3 luc 01:18 con khien 21h26 (vat pham 24h), toi 02:12 man hinh "Chua bao ho". Luc 02:00 buoc shield ghi "ngay chien tranh - buoc warday giu khien - bo qua" trong khi lich lan ghe do KHONG co buoc warday -> khong ai bat khien.
- Luat moi: buoc shield (dau + cuoi luot) trong cua so chien tranh doc man hinh; khong khien hoac con < renew_before_min -> goi warday.ensure ngay. Runner doc dong ho khien truoc MOI buoc (toi da 1 lan / 2 phut / may) de bat lai khien mat giua luot.
- Chu du an (29/11/2026, #1): may co legion_levels thi danh moi cap <= quan doan manh nhat, bo moc "du doan thua" cu va luat leo best+1. Truoc do moc thua ghi luc 01:52 (luat cho chu du doan, man tap ket khong co chu nay) khien #1 ca ngay chi danh Lv.20.
- Nha chinh cap toi da (30) khong con mo rong lanh tho -> buoc expand bo qua.
- Tim kiem mo / Co giap: game doi khi chua tai vat o diem nhay toi -> cham 3 lan khong ra thi keo ban do 40 px qua roi ve, cham lai.
- Khung Hanh quan trong suot, dong duoi bi chu/icon ban do che -> keo ban do (khong keo ve) roi doc lai, gop dong.
Doc "Tai trong quan doi:N" bang OCR ca dong (vung 90,836,300,24) roi lay so sau dau ":". Chu can giua nen so 7 chu so lan sang trai; vung 50 px cu chi bat 5 chu so giua (3087951 -> 8795, 617590 -> 517590).
Tri nho tai trong lon nhat (march_load_max, 3 ngay) sai thap -> best_level chon mo metal cap 2 cho doi 3 trieu. Them chot UNDER: doc duoc tai trong that cho het cap cao hon cap dang mo -> quay ra, tim lai tu cap cao (moi (loai, cap) 1 lan, chi khi con cap cao chua thu trong luot).
#2 29/11 (chu du an: "phai click vao man hinh moi di chuyen"): tran tinh bao 20:49 keo ngon 270 -> 476, nhac tay dat lai 3 lan, doi quan van dung yen x~262; tran chien dich ngay sau keo an binh thuong. event2 cua LDPlayer la cam ung nhieu khe (ABS_MT_SLOT 0-15) ma lenh sendevent cu KHONG chon khe -> ghi vao khe hien tai cua thiet bi (chuot LDPlayer / thao tac khac co the doi). Nghi con 1 ngon ket o khe khac, game bam ngon dau tien; click chuot that nhac ngon do nen chay lai.
Sua: moi lenh Finger chon khe 0 truoc (3 47 0); truoc khi dat tay vao tran va moi lan regrip: release_all nhac 10 khe roi quay ve khe 0.
#1 30/11: ghim tiep te (thung go) nam ngay duoi-phai co cua nhan "(LSS)MF004" -> luat can cu hep (co trong +-45 x +-30 px quanh diem cham) bo ca 4 diem cham -> unknown_target, ghim tiep te khong bao gio lam. Co nam CUOI nhan ten, than can cu o tren nhan (tren-trai co), nen diem duoi-phai co (dx >= 10, dy >= 20) khong tinh la can cu cua co do. Luat rong (wide, diem mu) giu nguyen.
Chu du an 03/12 ("chua biet bam mo khoa, mo rong ban do", anh #2): buoc mo rong thanh pho quet 22:23 bao khong thay icon o khoa mo. Anh chu du an: icon nho hon anh mau ~10 % -> khop 0,55 o ti le 1,0, 0,91 o ti le 0,9. Nay khop ti le 1,0 / 0,9 / 1,1, nguong van 0,8. Quet hut thi luu ghep moi khung camera da xem + diem khop cao nhat (logs/inv/expand_sweep) de biet camera co toi o khoa khong.
Chu du an 03/12/2026: bong bong chua tri (hinh linh lap lanh tren benh vien) dung dua qua lai. Mau trung vi 40 khung that (templates/build/heal_bubble@median.png) + xoay 0, +-8, +-16, -24 do, nguong 0.75, chup toi 3 khung cach 0.3 s. observe dung chung heal.find_bubble.
Chu du an 04/12/2026 (anh Linh quan dich, Robot khung bo): tab Ky nang - chon o ky nang co cham do, bam "Tang cap" khi nut co cham do. Trang bi - o co mui ten xanh goc tren-phai -> Chi tiet -> "Nang cao" -> chon o vat lieu dau tien -> "Xac nhan cuong hoa". Chu du an khoanh o vat lieu, khong khoanh "Chon nhanh", nen bot chi chon o dau va kiem thanh cap doi truoc khi xac nhan.
Tuy chon theo may notify.hero_upgrade (mac dinh bat). May 1 tat: chu du an khong cho bot dung vao tuong o tai khoan chinh, chan ca vao danh sach tuong (heroes()), nen nhiem vu "Den" ra man Tuong cung khong lam.
Luon mo tab Trang bi mot lan moi lan vao chi tiet tuong: anh chu du an cho thay tab Trang bi KHONG co cham do ma o van co mui ten xanh.
Chu du an 04/12/2026 (anh #1 khoanh ghim dau lau xanh va hop tiep te xanh): loc intel_only_gold chi cho ghim VANG / TIM, moi bieu tuong; bo ngoai le 30/11 "hop tiep te moi mau". Log: #1 lam crate-blue luc 21:15 04/12; dau lau xanh khong lam lan nao trong thang 12.
Tang cap (Lv) tuong + dung EXP Tuong la cong tac theo may rieng (notify.hero_levelup), tach khoi tang sao / ky nang / cuong hoa trang bi (notify.hero_upgrade). May 1 tat ca hai.

## Tried and ruled out
- Bo cot sat mep trai (x < 100): co cot sang THAT o x~45 (#5 27/11 construct_no_spot), se mat.
- Tach bang mau H: cot that H 11-16, tia sang nha chinh H 16-17, chong lan.
- Giu luat cu "ngay chien tranh buoc shield khong lam gi" (test P9/P10/P12 khang dinh dieu nay): chinh no gay lo hong vi buoc warday co the khong nam trong lan ghe theo lich. Da sua 3 test do theo luat moi.
Mau mot anh thang + nguong 0.8: truot nhieu ngay tren #1 (bong bong co that, diem 0.56-0.77), nen heal va stepgate tuong khong co thuong binh.
Ha nguong ma giu mau cu: khong duoc, bong bong that xuong toi 0.56, sat vung nhieu.
Doc chu nut "Tang cap" ky nang bang OCR: nut 2 dong (chu + "48/30"), Tesseract eng tra rong tren moi may 04/12, log "Tuong: tab @343,914 -> 0 lan bam". Nhan theo vi tri + nut xanh ngoc + cham do goc tren-phai (269,823 / cham 339,807).
Doc chu "Xac nhan cuong hoa" (2 dong): cung rong; lay nut xanh ngoc cung hang ben phai "Chon nhanh".

## Watch out
- Tia sang nha chinh rong (dien tich ~460) + chu thap do benh vien van con khop nham (20261127-005640-i0-follow_maxsteps). Khung loi cua #6 tren ban do khong duoc luu, chua tai hien dung.
In the code: bot/modules/tutorial.py find_beam (UI_RED_MASK, a >= 90), decide buoc 5d (on_world).
- Chua biet vi sao khien #3 mat giua 01:18 va 02:12. Nghi van (chua xac minh): buoc Tinh bao 02:02-02:04 cham diem can cu nguoi choi ("bo diem ... can cu nguoi choi") va mot lan "Hanh quan 1/1 marched" sau unknown_target; danh / trinh sat nguoi choi lam vo khien.
- Bot dang chay dung ma cu; phai khoi dong lai runner moi co hieu luc.
In the code: bot/modules/shield.py (war_needs_shield, war_keep, war_guard, run), bot/runner.py (goi shield.war_guard truoc moi buoc), config warday.renew_before_min (20).
- Tai trong quan doan #1 doc ra 44-83 nghin du luc chien 74M: nghi o doc tai trong 50 px cat chu so. Chua co anh man xuat chinh thu thap de xac minh.
- Lan pytest hong khi do la test kien truc tren file stepgoal.py cua phien khac (bien cap module GOAL_NAMES), khong lien quan cac sua nay.
In the code: rebels.target_ok / ladder_levels (rec['lvmax']), expand.hq_done, gather.nudge_map (gather.nudge_map / nudge_px), observe.reread_hidden_rows (observe.march_reread), gather.load_roi [300, 843, 50, 18].
Tai trong khac nhau theo loai tai nguyen va quan doan (alloy ~72k-154k, oil ~290k-617k, metal 1,4-3 trieu tren #1) - so nho voi alloy khong phai loi doc.

In the code: bot/modules/gather.py parse_load / read_load / UNDER; config gather.load_roi; tests/test_gather_load_read.py.
Chua kiem live (runner dang chay ma cu). Neu van ket sau khi sua: gia thuyet khe sai -> xem getevent tren may luc tran ket.

In the code: bot/touch.py Finger.release_all / SLOT, DragWorker.regrip; bot/steer.py run_battle; tests/test_touch_slots.py. Do hieu luc keo theo tran: trace.jsonl cot finger / sq_raw / moved.
Test tests/legacy/test_p8_quests_main.py doc data/settings.json that: chu du an tat quests o #1 (30/11) thi 2 test do hong - khong phai loi ma.

In the code: bot/world_target.py after_tag / city_near; tests/test_crate_near_base_tag.py (anh tests/fixtures/intel/crate_near_base_tag.png).
Chua kiem live. Anh chu du an la anh cat da thu nho (526 px) nen ti le 0,9 co the do anh cat chu khong phai man that; neu man that van hut thi xem anh expand_sweep: co the camera 2 vong (toi 400 x 600 px quanh nha chinh) chua toi goc tuong.

In the code: bot/modules/expand.py unlock_score / find_unlock / save_sweep; tests/test_expand_unlock_scale.py.
Kho anh thang 12: moi khung >= 0.767 deu la bong bong that; khung sai cao nhat 0.685 (dom lap lanh tren nen toi). Khung 0.683-0.688 la bong bong that duoi lop phu toi (dang mo hop thoai), bo qua la dung.
Chua chay that: chua biet bam bong bong moi co mo thang bang chua tri khong (heal.run van kiem nut "Hoi phuc").

In the code: bot/modules/heal.py (BUBBLE_TH, BUBBLE_ANGLES, bubble_score, find_bubble_live), bot/modules/observe.py (note_heal), tests/test_heal_bubble_sway.py.
Toa do bang Chi tiet / bang cuong hoa lay tu anh chu du an (cat 505 rong), chua co khung that 540x960; thieu nut thi luu anh logs/inv/hero_equip_detail, hero_enhance_unknown, hero_enhance_nosel. Anh mau the ao giap (hero/equip_up) cat tu anh dien thoai: ao giap khop 0.72-1.0, quyen sach duoi 0.6.
Truoc khi bam tab, bang "EXP Tuong" (sau khi dung EXP) co the con mo va nuot cu cham tab.

In the code: bot/modules/notify.py (skill_up_button, skill_slots, _hero_skills, equip_arrows, equip_cards, enhance_button, mat_cell_filled, _hero_enhance, _hero_equip_up, hero_upgrade_on), web/options.py INSTANCE_OPTIONS, config.yaml notify.hero_upgrade, data/settings.json instances.1, tests/test_hero_skill_equip.py.
Thay learning 30/11 ve hop tiep te: dung lam lai ngoai le hop tiep te mau xanh.
In the code: bot/modules/notify.py (gold_only_pin, hero_levelup_on, hero_detail, heroes), web/options.py, config.yaml, data/settings.json instances.1.notify.
