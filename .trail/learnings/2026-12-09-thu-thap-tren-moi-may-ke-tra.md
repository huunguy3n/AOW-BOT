---
title: Thu thap tren moi may ke ca tai khoan chinh tim mo cap truoc roi loai; mo kim loai va thuc pham cap cao khong di duoc vi tai trong doi nho
author: Trần
date: 2026-12-09
branch: main
cost: { minutes: 1, tokens: 3366 }
id: l-556968ea
scope: repo
status: active
replaces: l-e3fbc6de
src: agent
touches:
  - config.yaml
---

## Decided
Chu du an (09/12/2026): thu tu tim mo la Hop kim 8 > Kim loai 8 > Thuc pham 8 > Hop kim 7 > ... (cap truoc, roi loai) cho MOI may, ke ca #1. Uu tien loai rieng may chi quyet dinh thu tu trong cung mot cap. Ban "loai truoc, cap sau cho #1" da lam roi hoan lai.
Cung ngay: 14 buoc (notify, reddots, rewards, mission, collect_city, champion, intel, alliance, train, research, campaign, rebels, mainquest, daily) bat buoc khong con cong tac web; buoc #1 dang tat rieng van la option; may kia khong con bi dung cho khi mot may lai tran chien dich (battle.pause_others false).

## Tried and ruled out
"Loai truoc, cap sau" cho #1: hieu sai y chu du an. Log #1 20:05 chi thu hop kim cap 4-7 vi tai trong doi 72-96K chi cho het kim loai/thuc pham toi cap 2 (bang mine_caps: cap 6 = 800K), khong phai loi thu tu.
Gop cac buoc thanh mot buoc chay: bo, vi ORDER, stepgate, stats, drain gan theo ten buoc.

## Watch out
Neu chu du an thay kim loai/thuc pham cap 5-6 "rat nhieu" ma bot khong di: bang mine_caps metal/food co the qua lon so voi thuc te (gia tri chua do tu game). Chua xac nhan.
In the code: gather_rules.search_order, gather.mine_caps trong config.yaml, modules_required, battle.pause_others.
