---
title: "Thue ho tro xe SR SSR: khong doi nao du luc chien thi tu di, co doi du ma dang ban thi phai cho, moi tai khoan"
author: Trần
date: 2027-01-01
branch: main
cost: { minutes: 15, tokens: 104405 }
id: l-bbec7e33
scope: repo
status: active
replaces: l-5c02234b
src: agent
touches:
  - bot/modules/mine_trucks.py
  - bot/scheduler.py
  - bot/modules/play.py
  - config.yaml
---

## Decided
Chu du an 01/01/2027, chung luat cho tai khoan chinh va farm: danh sach khong co doi nao dat luc chien -> khong cho, gui xe di. Co doi dat nhung dang ban -> cho doi do ranh, khong gioi han so lan, giu mot luot khai thac, hen dung luc theo thoi gian con lai. Van chi thue 1 lan mot ngay.
01/01/2027. Lua o than xe ngay duoi anh dai dien tinh cho ca xe. Truoc do bot thay "xe cam chay" va "xe tim khong chay" tren cung mot xe roi chon cai khong chay.
01/01/2027, chu du an: cham tay thi nguoi khac cuop truoc (giai thich cac tran qua duoc kiem 2/2 ma van trung xe da bi cuop). Gap xe ho ve yeu han luc chien ta thi danh ngay tu popup dang mo, khong doc tiep cac xe khac. Xe ngang suc van so sanh, chon yeu nhat. Nguong 0.9 la do phien lam tu chon.
01/01/2027, chu du an chot: gap xe dat thi danh ngay, bo buoc chon doi thu yeu nhat va nguong 0.9 phien lam tu dat. Ly do: cham tay thi nguoi khac cuop truoc. Bo luon soi lua qua 4 khung (chu du an 08/12) vi ton thoi gian; chot con lai la doc 2/2 o popup ban do.

## Tried and ruled out
- Tu di sau vai lan cho (luat 24/12): chu du an bo.
- Rieng tai khoan chinh chi gui khi thue duoc, ke ca khi khong thay ai: chu du an chinh lai.
- Nghi nguong mau lua qua chat: sai, than xe duoc bao chay dung, chi diem duoc chon la anh dai dien.
- Keo dai o quet xuong duoi: khong chon vi de dinh hang xe duoi.
- Chi danh ngay khi ho ve yeu han: chu du an bo.

## Watch out
Chua chay that. Chua co anh dong doi dang ban; neu doi ban khong hien hoac khong nhan duoc nut xam thi bot tuong khong co ai va tu di. Doi van ban toi gio reset thi mat luot.

In the code:
- bot/modules/mine_trucks.py: depart_high, busy_rows, busy_left, pending_hire, next_retry
- bot/scheduler.py: decide_one (hire_at)
- Anh kiem: logs/shots/*support_list*.png
Chua chay that. Tren khung cu, 30/48 khung lot nay duoc bat; so con lai co xe khong co lua ma van chi con 1/2, phai dua vao popup. Ngay 31/12 ba tran thang co lua duoi anh nhung popup van qua kiem 2/2: chua giai thich duoc (khong luu popup), nay luu loot_go de doi chieu.

- bot/modules/play.py: is_burning, road_trucks, robbed_left, _loot_once
- Anh: logs/inv/loot_burn_miss/, logs/shots/*loot_go*
Chua chay that. Khong rut duoc doan tu popup ban do toi nut Chien dau (can doc luc chien sau Doi hinh de xuat).

- bot/modules/play.py: strike_now, _strike, _loot_once
- config.yaml: loot.fast_ratio
Chua chay that. Co the gap xe ngang suc som hon truoc (nguong loc cho phep ho ve manh hon toi 10 %), thua khong mat luot.

- bot/modules/play.py: _loot_once, _strike
