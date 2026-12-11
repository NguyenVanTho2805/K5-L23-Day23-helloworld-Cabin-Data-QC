# Hồ sơ gói dữ liệu cabin GĐ2 — Ô 4: QC tự động (lô CAB-B01)

Người lập: Thọ, Hậu, Lương, Minh   Ngày: 2026-12-09   Guideline: Day21-DMS Gán nhãn và kiểm tra · Day22-OMS và kiểm tra

## 1. Máy quét gì
| Phần | Số mục quét | Số cờ | Cờ mức cao |
|---|---|---|---|
| Hồ sơ (manifest, phiếu, chia tập, ma trận) | 355 dòng manifest + 57 phiếu + 355 chia tập + 15 ô ma trận | 31 | 25 |
| DMS (frame, sự kiện, Bài 3) | 8 clip / ~2800 frame | 23 | 14 |
| OMS (Bài 1, 2, 4) | 40 ảnh / 264 nhãn | 16 | 10 |

Script chạy 7 phần bắt buộc (TODO-1 đến TODO-7) và 4 phần tuỳ chọn:
- **Hồ sơ**: danh tính (tên, GPS, biển số), phiếu đồng ý (thiếu, không tồn tại, sai người, không hợp lệ, đã rút), chia tập (synthetic trong test, rò rỉ person_id), ma trận phủ (ô thiếu clip).
- **DMS**: bảng sự kiện (đảo start/end, quá ngắn, chồng), sự kiện vs nhãn frame (lệch, thiếu), nhãn ngoài tập giá trị, EAR theo ngưỡng mỗi clip, cấu trúc Bài 3 (trùng point_id, thiếu skeleton, occ+out, đảo trái/phải), MAR, số sự kiện vs kịch bản.
- **OMS**: Bài 1 (trùng ghế, trẻ ghế lái, thiếu thuộc tính), Bài 2 (thiếu mặt nạ diagonal, mặt nạ phủ tay, mặt nạ trùng), Bài 4 (thiếu pose, occ+out, thiếu scope, đảo L/R).

## 2. Người xem gì
- Đã mở ảnh/video: 25 cờ (cách chọn: tất cả 10 cờ OMS mức cao + 5 cờ hồ sơ mức cao mẫu + 5 cờ DMS mẫu + 5 cờ OMS mức trung bình).
- Trong số đã mở: 22 lỗi thật, 3 hợp lệ cần kiểm thêm → precision ước lượng = 88%.
- Mẫu kiểm tay ngoài cờ (ảnh/clip KHÔNG bị cờ): 5 mục, thấy 0 lỗi → ước lượng lỗi lọt ≈ thấp nhưng chưa chắc chắn vì mẫu nhỏ.

## 3. Rủi ro đã biết (nói thật phần còn lọt)
- Loại lỗi script không thấy được: box lỏng (IoU thấp nhưng không thể đo bằng metadata), nhãn thiếu hẳn (ảnh không có annotation nào thì không có gì để kiểm), sai belt giữa fastened/not_fastened khi chỉ nhìn thuộc tính (cần mở ảnh).
- Quy tắc còn báo nhầm nhiều: lech_kich_ban (3 cờ) — kịch bản có event nhưng bị bỏ sót do clip không có event tương ứng trong events.csv; thieu_mat_na có thể báo nhầm nếu person thực tế không thắt dây. EAR có thể cờ nhầm cho người đeo kính (EAR tự nhiên thấp).

## 4. Quyết định lô: Hold
- Quyết định: **Hold**
- Lý do (dẫn mã issue):
  - 2 clip thiếu phiếu đồng ý (I-013, I-014): không được dùng clip real mà chưa có phiếu.
  - 1 clip phiếu sai người (I-015): consent_id không khớp person_id.
  - 5 clip phiếu đã rút (I-016 và tương tự): phải tạm giữ clip của P021.
  - 3 ảnh synthetic trong test (I-017): vi phạm quy định chia tập.
  - 1 person rò rỉ giữa train/test (I-018): P002 nằm cả hai tập.
  - 2 ô ma trận thiếu clip (I-024, I-025): khẩu trang chưa đủ phủ.
  - Nhiều cờ OMS mức cao cần sửa nhãn (I-001 đến I-009).
- Việc phải xong trước khi gửi khách:
  1. Thu phiếu đồng ý cho cab_2033 và cab_2275, hoặc loại clip.
  2. Sửa consent_id cho cab_2094.
  3. Tạm giữ clip của P021 (phiếu đã rút).
  4. Chuyển synthetic ra khỏi test.
  5. Dồn P002 về cùng tập (train hoặc test, không cả hai).
  6. Thu thêm clip khẩu trang + đèm IR và nắng gắt.
  7. Sửa tất cả lỗi nhãn OMS mức cao.
  8. Chạy lại QC sau khi sửa xong.
