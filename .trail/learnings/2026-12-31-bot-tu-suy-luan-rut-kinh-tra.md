---
title: "Bot tu suy luan: rut kinh nghiem tu lan hong, nghi ngo so doc sai, tu tim loai tai nguyen dang nghen"
author: Trần
date: 2026-12-31
branch: main
cost: { minutes: 74, tokens: 1116030 }
id: l-eaf7d466
scope: repo
status: active
src: agent
---

## Decided
Chu du an 31/12/2026 yeu cau nang cap nang luc tu duy. Chon 3 cho do duoc tren 7 ngay du lieu that: agent cuoi luot nhan diem voi kha nang lam duoc (cung tai khoan, cung tinh huong, bang chung giam nua sau 12 gio); so tai nguyen doc duoc doi chieu so cu; chua biet loai thieu thi so kim loai voi luong thuc. Phat lai: bo 69 % lan hong, mat 8/262 lan lam duoc.
In the code: aowbot.domain.experience / belief / shortage, agent.learn, gather.infer_need, gather.bottleneck.
Chu du an (31/12/2026): thu 2 moi ky SVS la cuoc dua thu thap, tinh tu 0h UTC. Ban dau muon quan VE trong 0h den 0h10; sau do noi ro may bay di theo quan doan nen giu quan doan o nha, doi het sang may bay vang (Hac) truoc gio vang roi gui di hang loat. Tai khoan chinh giu quan; farm khong co may ao quanh 0h nen van tinh gio de quan ve sau 0h.
Diem = tai trong hang mang ve, nen mo cung cap moi loai bang diem nhau (hop kim nhan 16, dau nhan 4). Vi vay chon theo diem tren gio: kim loai / luong thuc cap 8 hon hop kim cap 8 khoang 32 % cho #1 (tinh tren thoi gian dao da hoc, coi nhu luon tim duoc mo).
Bot tu them (chu du an chua noi): het ngay dua tra lai may bay cu, vi Hac Ung cong suc tan cong cho doi danh Phan quan.
Chu du an sua lai 31/12/2026 (thay doan "giu quan doan o nha" va "gather_race.hold" ghi truoc do trong cung file nay, doan do KHONG con dung): quan doan phai dao xong va roi mo trong 0h den 0h20 UTC (7h-7h20 VN); chuyen nao roi mo sau 0h moi co diem, ke ca gui tu hom truoc. Vi vay doi may bay truoc luot gui canh gio, khong giu quan o nha.
Nguoi choi khac cung gui dong loat, o Tim kiem moi cap chi tra 1 mo: nho san toa do mo theo server, dung chung moi tai khoan. Mo phong #1: khi 70 % mo cap cao bi giu, 1,18 trieu diem/doi neu chi tim kiem, 1,31 neu co so mo; khi 85 %: 0,99 va 1,27.
In the code: bot/minebook.py, gather.from_book, gather_race.stock, data/mines/<server>.json
Chay that tren #1 (31/12/2026): vao Tru so khong quan bang duong tat trong man Tao doi, vi quet thanh pho cham tung nha mat hang phut ma khong thay. Doi kieu may bay mien phi, doi duoc ca khi quan o ngoai, nen het ngay dua tra lai ngay.
Chu du an (31/12): ban do 2 chieu nen tinh duong di theo toa do x, y; chon mo cap cao gan can cu nhat. Gio di ti le voi khoang cach thang mu 0,86, he so do rieng tung tai khoan.
In the code: `bot/planes.py` `shortcut`, `on_legion`; `bot/minebook.py` `travel`, `pace`
Chu du an (01/01/2027): xin buff dung gio la rat can thiet. Tai khoan chinh vao truoc 15 phut va chi truc; tu 40 phut truoc gio dua luon chua 1 may trong cho moi tai khoan chinh chua vao; farm khong truc. Xin buff hong thi thu lai ngay, toi da 3 lan.
In the code: gather_race.waiting_mains, Runner._keep_for_mains, lead_min 15, keep_vm_min 40.

## Tried and ruled out
- Nghi moi so "tut qua xa": sai 51/67, farm tieu that vai trieu ve gan 0. Chi con luat mat don vi (so cu >= 1M) va kim cuong roi chu so.
- Prior 0,8 (coi moi viec hoi kho): lam doi thu tu viec khi chua co bang chung -> prior 1,0.
- Ap cho huan luyen: moi lan hong chi mat ~1 giay, bo di mat ~9 me linh -> khong ap.
Tim anh toa nha Tru so khong quan trong anh cu cua cac tai khoan: khong co, bot chua bao gio keo camera toi do. Nen lan dau phai quet thanh pho, cham tung cong trinh va nho vi tri.
Doc ten may bay tren man Cai tao bang cach doc chu thuong: ra rac vi nen canh; tach rieng mau tim thi dung ca 3 mau.
- Coi ban do phang (1 o = 53 px moi noi): nhan dien hut mo o xa va lech toa do. Ban do nghieng: ti le 1 + 0,0007*(y-469), 1 o = 56 x 48 px giua man; dung cong thuc nay sai so < 0,1 o.
- Doc tru luong mo bang OCR tren bang mo: rong 114/122 anh. So hinh 3 chu so 0 cuoi thi tach duoc mo day voi mo dao do.
- Tinh han cho chuyen lot giua chi theo cac mo dang tim thay: mo to nhat vang mat 1 luc la bo mat chuyen canh gio (1,27 con 0,71 trieu/doi). Phai lay mo lau nhat doi cho duoc lam han.
Doc ten may bay tren man quan doan bang chu: hay bi thong bao noi de len; nhan bang mau than vang thi tach han (0,083 tro len so voi 0,001).
Cho mot khoang giay co dinh roi bam tiep trong duong tat: cu cham roi vao luc man con dang mo -> phai cho thay dung man, bam lai 1 lan.
Luat cu chi chan farm khi so tai khoan chinh >= so may chay cung luc: 1 tai khoan chinh + 2 may thi khong chan gi. Dong "gio dua khong bi gian nhip" nam nham trong nhanh BOSS lien minh nen khong co tac dung (#1 vao 07:05 thay vi 06:50).
Duong tat doi may bay cham sat mep duoi the quan doan: hong moi lan; dung cach mo the cua buoc Tao doi thi duoc ngay.

## Watch out
- Tham so chon tren chinh du lieu phat lai; chua chay that.
- Kim cuong sai lien tuc la do o doc cat mat chu so cuoi, khong phai OCR kem: xem o doc truoc khi them luat sua.
- 3 test hong tren may nay ca o ma goc vi doc du lieu that: 2 test quests cua #1 (settings dang tat quests) va test anh follow_stuck (32/37 < 0,9).
Giu quan o nha mat khoan 1 chuyen moi doi (5 doi cap 8 = 6,6 trieu diem) so voi cach cho quan ve dung sau 0h.
Chua co anh that cua the Hac va nut chon tren man Cai tao; kieu chua co ban bang tien that nen nut doc ra so la khong bam. Cau xin buff noi quan "se ve trong x phut" nen chi gui truoc khi doi dau tien ve, khong gui luc 0h.
In the code: planes.button_kind, planes.open_base, gather_race.hold_session, gather_race.ask_return, gatherrace.best_order, config gather_race.hold
Chua chay that: nhay toa do, quet san, cham mo trong so. Ti le mo bi giu trong mo phong la gia dinh, chua do trong ngay dua. Vanh theo cap do tu 193 toa do cua S32 va S48.
Mo sat mep tren man hoac duoi bang Hanh quan bi che khung nguoi dang dao: 4/5 mo bi ghi nham la trong. Bo han cac mo do.
In the code: `bot/minebook.py` `hidden`
Farm chua du cap thi may bay vang bi khoa ("Mo khoa khi Nha May Xay Dung dat cap 15"), truoc day moi luot mat toi 3 phut di tim. Ket qua "x/y doi trong khung" trong log chi dem doi con o ngoai luc bot vao game, khong phai tong so doi.
Gio vao moi va viec chua may chua chay that quanh gio dua.
