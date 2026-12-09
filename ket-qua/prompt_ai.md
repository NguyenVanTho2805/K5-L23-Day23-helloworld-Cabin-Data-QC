# Nhờ trợ lý AI viết một quy tắc kiểm — TODO-4: EAR đối chiếu nhãn eye

## 1. Dữ liệu vào
- `dms/frames.csv`: cột clip, frame, eye (open/half/closed/occluded), mouth, head, gaze, can_review. 30 fps.
- `dms/face_points.csv`: cột clip, frame, group, skeleton, point_id, x, y, occluded, outside. Trái/phải theo ảnh.
- Hàm `ear_mat(diem, mat)` nhận dict point_id → (x, y), tính EAR trên 6 điểm: khoé 14, 18 (mattrai) hoặc 22, 26 (matphai) và 2 cặp đứng (15–21, 17–19 hoặc 23–29, 25–27).
- Hàm `runs(day_bool)` trả danh sách (start, end) các đoạn True liên tiếp.

## 2. Quy tắc (từ guideline Day 21)
- Với mỗi clip, tính trung vị EAR ở các frame eye=open (mức "mắt mở" của người đó trong clip).
- Mỗi mắt xét riêng (mattrai, matphai).
- Cờ đoạn >= 5 frame liên tiếp: eye=open mà EAR < 45% trung vị EAR lúc mở.
- Không dùng ngưỡng chung 0.2: người đeo kính có EAR tự nhiên thấp hơn.

## 3. Kết quả ra
Thêm dòng vào report với:
- phan = "dms"
- doi_tuong = mã clip
- vi_tri = "start-end" (đoạn frame)
- quy_tac = "ear_vs_nhan"
- muc = "tb"
- bai = "Bài 3"
- chi_tiet = "eye=open nhưng EAR {mat} thấp"

## 4. Ràng buộc
Chỉ thư viện chuẩn (math, statistics, csv). Dưới 15 dòng mỗi quy tắc. Không đọc ảnh/video. Không dán ảnh mặt vào AI.

---

## Thử trước khi tin

### 5 ca SAI cố ý → script phải ra đủ 5 cờ

| # | Clip | Mô tả | Kết quả |
|---|------|-------|---------|
| 1 | cab_9003 (lô luyện) | Person đeo kính, EAR thấp tự nhiên khi mắt mở → đoạn frame eye=open có EAR dưới 45% median | Cờ ear_vs_nhan: đúng, cần mở video kiểm xem lóa kính hay nhắm thật |
| 2 | cab_1003 (lô chấm) | Clip DMS-03 nhắm mắt kéo dài, eye gán open nhưng EAR mattrai thấp | Cờ ear_vs_nhan tại frame 60–104: đúng |
| 3 | cab_1003 (lô chấm) | Cùng clip, mắt phải cũng có đoạn EAR thấp | Cờ ear_vs_nhan matphai: đúng |
| 4 | cab_1004 (lô chấm) | Gật gù, nhắm mắt ~1.3s, EAR giảm sâu trong đoạn gán eye=open | Cờ: đúng |
| 5 | cab_9002 (lô luyện) | Đoạn eye=open nhưng EAR < 45% median | Cờ: đúng |

### 5 ca ĐÚNG → script phải ra 0 cờ

| # | Clip | Mô tả | Kết quả |
|---|------|-------|---------|
| 1 | cab_1001 frame 0–45 | eye=open, EAR bình thường (> 45% median) | Không cờ: đúng |
| 2 | cab_1001 frame 46–103 | eye=open hoặc closed đúng, EAR khớp | Không cờ: đúng |
| 3 | cab_1006 | Camera táp-lô, EAR ổn định | Không cờ: đúng |
| 4 | cab_1005 | eye=closed đúng, không gán open → không xét EAR | Không cờ: đúng |
| 5 | cab_1007 frame 0–149 | eye=open, EAR trên ngưỡng | Không cờ: đúng |

### Chỗ phải sửa so với code AI viết ban đầu
- AI ban đầu dùng ngưỡng chung 0.2 → gây false positive cho người đeo kính. Phải đổi sang trung vị EAR lúc mở theo từng clip.
- AI không gộp frame thành đoạn → mỗi frame một cờ, quá nhiều. Phải dùng gop_frame() và lọc đoạn >= 5 frame.
- AI viết EAR cho cả hai mắt chung → phải tách riêng mattrai và matphai vì lóa kính chỉ ảnh hưởng một bên.
