---
title: "Tai trong quan doan phu thuoc loai tai nguyen nen phai nho va loc mo theo tung loai, khong dung mot so tai trong chung"
author: Trần
date: 2026-12-09
branch: main
cost: { minutes: 8, tokens: 60906 }
id: l-03ceffe5
scope: repo
status: active
replaces: l-556968ea
src: agent
touches:
  - bot/modules/gather.py
  - bot/ctx.py
  - bot/gather_rules.py
  - bot/state.py
  - config.yaml
  - tests/legacy/test_gather_load.py
  - web/options.py
  - bot/modules/research.py
  - tests/legacy/test_research_capped.py
---

## Decided
Chu du an (09/12/2026): cung doi quan, tai trong khi thu thap khac nhau theo loai tai nguyen (hop kim ~90K, kim loai ~1,8M). Bang dung tich mo (gather.mine_caps) la dung. Bot phai so tai trong DUNG LOAI voi dung tich mo cua loai do. Thu tu tim mo van la cap truoc roi loai (Hop kim 8 > Kim loai 8 > Thuc pham 8 > Hop kim 7 ...) cho moi may ke ca #1.
Cung ngay: 14 buoc (notify, reddots, rewards, mission, collect_city, champion, intel, alliance, train, research, campaign, rebels, mainquest, daily) bat buoc khong con cong tac web; may kia khong con bi dung cho khi mot may lai tran chien dich (battle.pause_others false).
Chu du an (09/12/2026) muon luu node nghien cuu va tien do x/y theo tung may de khoi cuon va chuyen tab do lai moi luot. Node dinh danh bang nhanh, trang, vi tri (khong doc ten bang OCR vi cham). Nhanh vua quet xong ma khong co node lam duoc thi bo qua trong 3 gio hoac toi khi cap nha chinh doi.
Chu du an (09/12/2026) muon 2 may chay song song ke ca khi mot may dang chien dich. Co 2 cho chan, da tat ca hai bang config, mac dinh tat: battle.pause_others (may kia cho trong ctx.shot toi 150 s) va battle.serialize (run_battle chi cho mot may lai tai mot thoi diem, may sau cho het tran may truoc).

## Tried and ruled out
Dung mot so tai trong chung de loc moi loai: sai, tai trong doc o man hop kim lam kim loai va thuc pham bi bo tu cap 3 tro len. #1 chi thu hop kim cap 4-7, bo qua kim loai cap 5-6.
"Loai truoc, cap sau" cho #1: hieu sai y chu du an, da hoan lai.
Gop cac buoc thanh mot buoc chay: bo, vi ORDER, stepgate, stats, drain gan theo ten buoc.

## Watch out
Loai chua tung doc tai trong thi khong loc truoc, lan ghe dau mo ban do tim tu cap cao de hoc. Chua chay that. Co the dat he so co dinh neu chu du an cung cap.
In the code: gather.note_load(ctx, load, rtype), gather.max_load(ctx, rtype) voi fact march_load_max:<loai> trong bot/modules/gather.py, test_load_is_per_resource_type.
Chua chay that, chua commit. Cung mot node co the xuat hien o hai trang khi cuon nen so node trong tom tat co the dem trung. Web chua hien bang nay.
In the code: research.tree_update, tree_branch_idle, TREE_FACT = research_tree, research.tree_ttl_h trong config.yaml.
Chua chay that, chua commit. Khi hai tran chay chong nhau, khung hinh/giay moi tran co the giam (so do cu 1,6 xuong 1,0) va ti le thua co the tang; neu vay dat serialize hoac pause_others lai true. Can khoi dong lai runner moi ap dung. Sau khi tat pause_others, log 23:36-23:44 cho thay may kia van lam viec, nhung tran van noi duoi nhau vi khoa serialize.
In the code: steer.run_battle (opts serialize), ctx.shot (pause_others), config.yaml muc battle.
