---
title: "Dong bang node nghien cuu phai bam nut X, nut quay lai mo phia sau van khop anh mau lam bot ket va khong sang nhanh khac"
author: Trần
date: 2026-11-30
branch: p7-live-fixes
cost: { minutes: 11, tokens: 140423 }
id: l-ec94c5e0
scope: repo
status: active
src: agent
touches:
  - bot/modules/research.py
  - config.yaml
  - tests/legacy/test_research_capped.py
  - CLAUDE.md
  - bot/ctx.py
---

## Decided
Chu du an (30/11/2026): nhanh Phat trien cham moc So Cong Nghe thi sang Dao tao, Quan su. Luat do da co tu 29/11 nhung chua bao gio chay duoc tren may that.
Nguyen nhan: bang chi tiet node la bang noi, mui ten quay lai phia sau chi bi lam mo nen van khop anh mau (0,85, nguong 0,82) va duoc bam truoc nut X. Game khong phan ung, cac lan cuon sau do cuon tren bang, kiem "con o cay" sai va bot dung han.
Dong bang node bang nut X truoc; chi dung duong quay lai chung khi khong thay nut X. Them tran so node cham moc moi nhanh, vi node sau hon mac dinh cung bi khoa va moi node ton vai giay trong quy thoi gian chung cua luot.

## Tried and ruled out
Doi thu tu nut trong ham thoat chung (X truoc quay lai): khong lam, ham do dung o khap noi va thu tu "Dong truoc <" la yeu cau cu cua chu du an.
Nang nguong anh mau nut quay lai: bien do qua hep (0,85 mo so voi 0,97 that).

## Watch out
Test cu dung ctx gia co ham thoat rong nen khong bat duoc loi. Moi bang noi khac che man co nut quay lai deu co the dinh cung bay nay.
Chua chay live. Tran 4 node moi nhanh la chon theo uoc luong, chua do.

In the code: bot/modules/research.py close_node, NODE_CLOSERS, pick_and_start; config.yaml research.capped_per_branch; bang exp trong data/memory.db: common/btn_back @61,27 why=research.recommended outcome=none.
