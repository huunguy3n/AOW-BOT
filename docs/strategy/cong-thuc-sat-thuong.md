# Công thức sát thương (đo từ báo cáo trận)

Ngày 29/12/2026. Bot đọc thư trận của các tài khoản ([bot/battle_report.py](../../bot/battle_report.py)), công thức nằm ở [damage.py](../../src/aowbot/domain/damage.py). Đây là ước tính từ số đo, nhà làm game không công bố công thức.

## Công thức

```
lính hạ mỗi đòn = K × hệ số loại × (số lính)^0,88 × CÔNG × (1 + ST gây ra) / (THỦ × MÁU × (1 + giảm ST))

CÔNG = (1 + công riêng loại quân) × (1 + công toàn diện)     (THỦ, MÁU tính cùng cách)
hệ số loại: tank 1 · xe 1,9 · lính 1,95
```

- Đòn thường đánh vào hàng trước nhất còn sống của địch: tank → xe → lính. **Kỹ năng đánh cả hàng sau**: trận cướp mỏ 29/12, tank #1 còn sống tới cuối mà xe và lính vẫn mất 74.000.
- **Bạo kích thật = xác suất chí mạng của mình − mức giảm bị chí mạng của địch**, dưới 0 thì không có đòn nào. Đo trên khoảng 1.700 đòn (`crit`): hiệu âm 0/422 đòn; hiệu khoảng 20 % ra 22,7 %. Đòn thường bạo kích mạnh khoảng 1,4 lần (ước lượng thô, đánh Cơ giáp cấp 30).
- Trong cùng một đội, mỗi lính T4 hạ được gấp khoảng 1,3 lần lính T3.
- Trận dài tối đa 25 lượt: 5/5 trận chưa phân thắng bại đều dừng đúng lượt 25, khi đó bên thủ giữ được nhà (ở mỏ thì ghi "Hòa").
- Kỹ năng tướng cộng thêm vào đòn thường; ở đội mạnh, kỹ năng chiếm 50–70 % số lính hạ được.

## Chỉ số gốc của lính (công / thủ / máu)

Đọc ở nhà huấn luyện của #1 ngày 29/12. Các mục % trong báo cáo nhân lên trên số này.

| Bậc | Tank | Xe tăng | Quân lính |
|---|---|---|---|
| T1 | 9 / 11 / 4 | 11 / 8 / 4 | 15 / 6 / 3 |
| T2 | 13 / 15 / 5 | 16 / 11 / 4 | 21 / 9 / 3 |
| T3 | 18 / 20 / 7 | 21 / 15 / 6 | 28 / 13 / 4 |
| T4 | 23 / 27 / 8 | 31 / 17 / 7 | 37 / 17 / 5 |
| T5 | 32 / 33 / 10 | 40 / 22 / 9 | 48 / 20 / 7 |
| T6 | 38 / 44 / 13 | 46 / 32 / 11 | 60 / 26 / 8 |
| T7 | 46 / 53 / 15 | 61 / 34 / 13 | 73 / 34 / 10 |
| T8 | 59 / 61 / 17 | 67 / 47 / 15 | 89 / 38 / 12 |
| T9 | 70 / 73 / 20 | 87 / 49 / 18 | 105 / 49 / 13 |
| T10 | 77 / 90 / 25 | 94 / 65 / 22 | 124 / 53 / 17 |

- **Đúng khi so hai bậc cùng đánh một loại quái:** quái hạ T3 nhanh gấp 1,49 lần T4, chỉ số gốc (thủ × máu) nói 1,54. T9 đánh mạnh hơn T8 24 %, công gốc hơn 19 %.
- **4 trận người chơi:** thay "hệ số loại" bằng công gốc thật và (thủ × máu)^0,5 thì số lính mất lệch từ −13 % đến +10 % (trước là +34 % ở trận nặng nhất); trận SócNhím (có lính T9) từ +24 % còn −2 %. K và số mũ chỉnh trên chính 4 trận này nên cần trận mới để kiểm. `simulate(..., tiers=...)` dùng cách này, K = 0,29.
- **Chưa khớp:** một hằng số chung cho mọi bậc không dùng được. Đưa thẳng thủ × máu gốc vào thì T10 đánh người chơi lệch nhiều lần so với farm đánh quái. Có thể vì chưa biết chỉ số gốc thật của quái, hoặc các mục % lớn không nhân thẳng với nhau.

## Chỉ số đáng nâng nhất

Các mục nhân với nhau, nên **mục nào đang có % thấp nhất thì thêm vào đó lời nhất**. Thêm 10 điểm % cho #1:

| Mục | Mạnh thêm |
|---|---|
| ST gây ra, giảm ST | 6,3 % |
| Máu toàn diện | 4,3 % |
| Công toàn diện | 4,1 % |
| Máu từng loại | 4,0 % |
| Thủ toàn diện | 3,9 % |
| Thủ từng loại | 2,1 % |
| Công từng loại | 1,7 % |

Thêm 10 % lính thì mạnh thêm khoảng 20 % (lính vừa tăng sát thương vừa tăng tổng máu), nên lấp đầy sức chứa trước.

## Tin được tới đâu

| Phần | Căn cứ | Sai số |
|---|---|---|
| Số mũ 0,88, hệ số loại, thứ tự hàng | 25 trận farm đánh Phản quân; bỏ từng tài khoản rồi dự đoán lại | số lính mất lệch 0–31 %, số lượt lệch 0–40 % |
| Kiểm trên tài khoản đọc sau (#9, #10) | 8 trận chưa dùng để tính, cùng loại quái | lệch −29 % đến +19 % |
| Kiểm trên 2 trận cướp mỏ 29/12 (110–132 nghìn lính mỗi loại, chưa dùng để tính) | đúng kết quả cả hai: hòa ở lượt 25 và #1 thắng | số lính mất lệch −6 %, −12 % và +24 % |
| Thủ × máu, nhân với toàn diện | 2 đội hình #1 đánh Cơ giáp cấp 25: dự đoán tỉ lệ mất lính 0,81, đo 0,81 | khớp |
| ST gây ra / (1 + giảm ST) | **chỉ 2 trận** với người chơi T10; dạng tốt nhất trong 18 dạng thử | tính 14.869 / thật 11.066; tính 28.920 / thật 27.123 |

Quái khác cấp và quân bậc khác (vd #11–#13) cần hằng số riêng, công thức với hằng số T3 ở trên không dùng được cho chúng (#13 lệch +93 %).

Tính riêng từng đòn thường ở 4 trận người chơi thì "ST gây ra" có vẻ mạnh hơn trong công thức (số mũ gần 1,9), "giảm ST" yếu hơn (khoảng 0,7). Mới 4 trận, tướng lại khác nhau nên chưa sửa công thức; cần thêm trận có ST chênh nhau nhiều.

Lực chiến mất: T10 30,2 mỗi lính, T9 khoảng 20,6.

Hai trận cướp mỏ này ghi bị thương 0–1, còn lại đều "chấn thương nhỏ"; hai trận với Thor thì chia đôi. Chưa rõ vì sao khác nhau.

Chưa biết: hệ số sát thương chí mạng, hệ số từng kỹ năng, khắc chế giữa các loại quân. Với trận người chơi, phần kỹ năng lấy từ chính báo cáo đó chứ chưa đoán trước được.

## Công cụ

```bash
python tools/battle_formula.py value      # mỗi tài khoản nên nâng chỉ số nào
python tools/battle_formula.py check      # so công thức với trận thật
python tools/battle_formula.py crit       # tỉ lệ bạo kích thật
python tools/battle_formula.py list       # các trận đã đọc
python tools/battle_formula.py reparse    # đọc lại ảnh sau khi sửa cách đọc
```
