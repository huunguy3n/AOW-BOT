---
title: "Luat cot sang cam + o do chi dung trong thanh, loc do giao dien thay vi loc theo toa do x"
author: Trần
date: 2026-11-28
branch: p7-live-fixes
cost: { minutes: 31, tokens: 424780 }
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

## Tried and ruled out
- Bo cot sat mep trai (x < 100): co cot sang THAT o x~45 (#5 27/11 construct_no_spot), se mat.
- Tach bang mau H: cot that H 11-16, tia sang nha chinh H 16-17, chong lan.
- Giu luat cu "ngay chien tranh buoc shield khong lam gi" (test P9/P10/P12 khang dinh dieu nay): chinh no gay lo hong vi buoc warday co the khong nam trong lan ghe theo lich. Da sua 3 test do theo luat moi.

## Watch out
- Tia sang nha chinh rong (dien tich ~460) + chu thap do benh vien van con khop nham (20261127-005640-i0-follow_maxsteps). Khung loi cua #6 tren ban do khong duoc luu, chua tai hien dung.
In the code: bot/modules/tutorial.py find_beam (UI_RED_MASK, a >= 90), decide buoc 5d (on_world).
- Chua biet vi sao khien #3 mat giua 01:18 va 02:12. Nghi van (chua xac minh): buoc Tinh bao 02:02-02:04 cham diem can cu nguoi choi ("bo diem ... can cu nguoi choi") va mot lan "Hanh quan 1/1 marched" sau unknown_target; danh / trinh sat nguoi choi lam vo khien.
- Bot dang chay dung ma cu; phai khoi dong lai runner moi co hieu luc.
In the code: bot/modules/shield.py (war_needs_shield, war_keep, war_guard, run), bot/runner.py (goi shield.war_guard truoc moi buoc), config warday.renew_before_min (20).
- Tai trong quan doan #1 doc ra 44-83 nghin du luc chien 74M: nghi o doc tai trong 50 px cat chu so. Chua co anh man xuat chinh thu thap de xac minh.
- Lan pytest hong khi do la test kien truc tren file stepgoal.py cua phien khac (bien cap module GOAL_NAMES), khong lien quan cac sua nay.
In the code: rebels.target_ok / ladder_levels (rec['lvmax']), expand.hq_done, gather.nudge_map (gather.nudge_map / nudge_px), observe.reread_hidden_rows (observe.march_reread), gather.load_roi [300, 843, 50, 18].
