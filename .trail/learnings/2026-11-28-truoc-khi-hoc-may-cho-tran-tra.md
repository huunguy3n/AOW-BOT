---
title: "Truoc khi hoc may cho tran chay duong phai tang toc vong lai va luu khung tho, khung debug hien tai da ve chu thich"
author: Trần
date: 2026-11-28
branch: p7-live-fixes
cost: { minutes: 40, tokens: 543557 }
id: l-7ed7ba9f
scope: repo
status: active
src: agent
touches:
  - bot/steer.py
  - bot/stream.py
  - docs/strategy/ml-roadmap.md
  - bot/touch.py
  - bot/steerrec.py
  - bot/modules/campaign.py
  - bot/modules/tutorial.py
  - bot/battles.py
  - config.yaml
  - web/options.py
---

## Decided
De xuat (chua duyet, 28/11/2026): ML cho tran chay duong chia S0 tang toc vong lai -> S1 thu khung tho + tin hieu thuong (che do bong) -> S2 bo nhan dien hoc duoc thay HSV -> S3 hoc trong so choose() (toi uu offline + bandit), khong RL thuan. Lam S0+S1 truoc vi chua biet thua do ne kem hay do luc chien.
Khi chay toan bo pytest (28/11/2026, luc lam S0+S1 tran chay duong) gap 2 loi KHONG lien quan thay doi: coi la loi san co, khong sua theo.
Chu du an (28/11/2026) bao "lam luon" S2+S3 du S1 chua ghi tran nao (logs/steer_rec trong). Chon cach tu hoc dan:
S3 bandit Thompson 4 bo trong so choose() theo nhom tran, thuong thang=1 / thua=0,8 x tien do quang duong (day dac hon thang/thua);
S2 bo loc ung vien HSV bang kNN tu nhan chu du an, chi LOAI lop co >= 100 nhan va doan "nham" dung >= 95 % (bo-ra 5 phan).
Chay that #0 29/11: sau S0 ngon tay cham mep 12 lan/30 s vi buoc toi da 100 px/quyet dinh giu nguyen khi quyet dinh day gap 3 -> buoc theo thoi gian (step_limit) + giu lan cu (LANE_KEEP 0,5).

## Tried and ruled out
Huan luyen thang tren logs/steer/*.jpg: khong dung duoc, bot da VE vong chu thich (buff/nerf/danger, vach ngon tay) len khung.
- cv2.ml.RTrees: ban OpenCV tren may khong co module cv2.ml -> dung kNN numpy (khong cai them).
- Hoc tu khung logs/steer cu: da ve vong chu thich quanh chinh ung vien -> mo hinh hoc vong ve.
- Tin squad_x (trong tam diem xanh dong phuc dai y 560-820): tuong quan voi do keo ~0 tren 60 tran cu va 4 tran moi -> khong dung lam thuoc do doi quan co theo tay khong.
- Do dich ngang bang tuong quan khung-khung dai duoi / canh duong: 2 tran thua dich trung vi 0 px; camera khong di theo ngang.

## Watch out
- So do 21-28/11: 311 tran lai, 26-28/11 thang 96 / thua 140 (~41 %). Luong anh 2,5-3,5 khung/s, vong lai trung vi 1-1,5 s/quyet dinh (24-27/11).
- Thoi gian/khung CPU: detect 37 ms, template_blocks 72 ms, kiem HUD campaign_battle ~270 ms (luong rieng nhung tranh CPU khi 2 may chay).
- Tran thua ngan hon tran thang (27 s vs 39 s); phan lon tran lai la Tinh bao / mo rong lanh tho -> luc chien quyet dinh nhieu.
- Khung 1795882753_010/020: HSV khoanh bao cat ven duong thanh "danger", bo sot mui ten xanh "+1".
- Khong co nhan nhat/ne thanh cong; tin hieu thuong co san tren man: thanh khoang cach "N M" ben phai, thanh mau doi ta.
- May chua co torch/onnxruntime/sklearn; co GTX 1050 Ti 4 GB.

In the code: bot/steer.py _run_battle (trace csv + jpg debug khi battle.debug_dir), detect, choose; bot/stream.py FrameStream (screencap lien tuc).
- test_p4_follow::test_real_stuck_shots_mostly_have_exit doc anh ket THAT trong logs/shots (khong co trong git) va doi >= 90 % co loi thoat; logs/shots tang theo ngay chay -> ti le roi (28/11: 24/33) du code khong doi. Chay rieng van hong.
- test_p13l_intel::test_intel_mech_rally_only_from_hq_15[8-False] hong khi chay ca bo (-x), chay rieng / lan chay ca bo sau thi qua -> phu thuoc thu tu / trang thai chung giua test.

In the code: tests/legacy/test_p4_follow.py (SHOTS tu logs/shots), tests/legacy/test_p13l_intel.py; kiem: python -m pytest tests/legacy/test_p4_follow.py -k real_stuck
- S2 chi bot nhan nham (vd bao cat thanh "danger"), KHONG them vat bi bo sot (mui ten "+1") - can S2b.
- Bandit can ~20 tran/nhom de bat dau nghieng, vai tram tran de thay chenh ~10 diem % thang; S0 cung doi hanh vi cung luc nen so truoc/sau S0 lan voi bandit.
- Chen khoi config moi giua muc battle tung lam enter_wait_s roi sang steer_ml (sua o commit sau).

In the code: bot/steerml.py (ARMS, pick_arm, Verifier, KNN), tools/steer_label.py label|train|report, config steer_ml.*, data/steer_labels.jsonl, data/steer_verifier/model.npz
- Chua biet tran Tinh bao (doi hinh tuong + xe) co cho lai ngang hay khong; can chu du an thu tay. Neu khong, lai trong cac tran nay chi ton keo, thang thua do luc chien.
- Thua "That bai nang ne" o luc chien 1,5M la do luc chien, khong phai lai.
- Bot dang chay giu code cu toi khi khoi dong lai.

In the code: bot/steer.py step_limit, LANE_KEEP, choose(prev=), DragWatch(need=8); logs/steer_rec/*_i0 (29/11 00:24-00:29)
