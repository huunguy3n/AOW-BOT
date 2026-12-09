---
title: "Tai khoan chinh tim mo theo uu tien loai rieng may, het loai nay moi sang loai sau; farm van cap truoc roi loai"
author: Trần
date: 2026-12-09
branch: main
cost: { minutes: 10, tokens: 206125 }
id: l-e3fbc6de
scope: repo
status: active
src: agent
touches:
  - config.yaml
---

## Decided
Chu du an (09/12/2026): #1 co uu tien loai mo rieng may (Hop kim > Kim loai > Thuc pham), nen thu thap tren #1 tim het mot loai (cap cao -> thap) roi moi sang loai sau. Cac may khac giu luat 08/12: cap truoc, roi loai.
Cung ngay: 14 buoc (notify, reddots, rewards, mission, collect_city, champion, intel, alliance, train, research, campaign, rebels, mainquest, daily) bat buoc, khong con cong tac tren web; buoc nao #1 dang tat rieng (quests, teams, upgrade, expand, construct, tutorial) van la option. May kia khong con bi dung cho khi mot may dang lai tran chien dich.

## Tried and ruled out
Giu luat "cap truoc" cho #1: tai trong #1 chi cho het metal/food toi cap 2 nen thuc te da ra alloy truoc, nhung ve nguyen tac sai uu tien rieng may.
Gop cac buoc thanh mot buoc chay: bo, vi thu tu ORDER, stepgate, stats va drain gan theo ten tung buoc.

## Watch out
Chua chay that. Chua biet "sai voi #1" cua chu du an co dung la thu tu tim mo khong (chua xac nhan them).
In the code: gather_rules.search_order(type_first), gather.type_first_accounts trong config.yaml, modules_required trong config.yaml + Store.cfg_for, battle.pause_others trong config.yaml.
