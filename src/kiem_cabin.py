"""kiem_cabin.py — script QC lô cabin, Day 23 · GĐ2 (bản học viên).

Chạy:   python src/kiem_cabin.py lo/CAB-B01 --out report.csv
Chấm thử trên lô luyện:  python src/kiem_cabin.py luyen/CAB-L01 --out r.csv
                         python src/cham_report.py r.csv luyen/dap_an_CAB-L01.csv

Mỗi dòng report là MỘT CÂU HỎI cho người kiểm, chưa phải kết luận (Day 21).
Cột report: phan, doi_tuong, vi_tri, quy_tac, muc, bai, chi_tiet
  phan      : hoso | dms | oms
  doi_tuong : hoso -> tên file / consent_id / person_id / "ma_tran"
              dms  -> mã clip        oms -> image_id
  vi_tri    : dms  -> "start-end" (frame, tính cả hai đầu), để trống nếu cấp clip
              oms  -> "ann=<id>[;<id>...]"
              hoso -> tên cột liên quan: file | ghi_chu | consent_id | split; ô ma trận: "<phu_kien>|<light>"
  muc       : cao | tb | thap

Đã có sẵn (lấy từ script trong video Day 21, 22, 23):
  hoso_danh_tinh_co_ban, hoso_thieu_phieu_co_ban, dms_bang_su_kien, oms_bai1_co_ban
Phần TODO-1 … TODO-7 là phần bắt buộc của Lab. Phần TUỲ CHỌN (+) có điểm cộng.
Được nhờ trợ lý AI viết code, nhưng: quy tắc lấy từ guideline, không để AI đoán;
chạy thử trên dòng sai cố ý và dòng đúng trước khi tin; không dán ảnh mặt vào AI.
"""
import argparse, csv, json, math, os, re, statistics
from collections import Counter, defaultdict

from cabin_chuan import (GIA_TRI, SU_KIEN, SO_FRAME_TOI_THIEU, SKELETON, EAR_DIEM, GHE,
                         THUOC_TINH_PERSON, CAP_POSE, MOC_DAU, NGUONG_POSE_VISIBLE,
                         doc_csv, ear_mat, mar, runs, doc_coco)

FLAGS = []
def flag(phan, doi_tuong, vi_tri, quy_tac, muc, bai, chi_tiet):
    FLAGS.append(dict(phan=phan, doi_tuong=str(doi_tuong), vi_tri=vi_tri, quy_tac=quy_tac,
                      muc=muc, bai=bai, chi_tiet=chi_tiet))

def gop_frame(frames, gap=1):
    """[3,4,5,9,10] -> [[3,5],[9,10]]: gộp frame liền nhau để báo theo đoạn."""
    out = []
    for f in sorted(set(frames)):
        if out and f - out[-1][1] <= gap: out[-1][1] = f
        else: out.append([f, f])
    return out

# =====================================================================
# Nạp lô — đã viết sẵn, không cần sửa
# =====================================================================
def nap_lo(lo):
    L = {}
    hd, dd, od = (os.path.join(lo, x) for x in ("hoso", "dms", "oms"))
    L["manifest"] = doc_csv(os.path.join(hd, "manifest.csv"))
    L["nguoi"] = {r["person_id"]: r for r in doc_csv(os.path.join(hd, "nguoi_tham_gia.csv"))}
    L["phieu"] = {r["consent_id"]: r for r in doc_csv(os.path.join(hd, "phieu_dong_y.csv"))}
    L["chia_tap"] = {r["file"]: r["split"] for r in doc_csv(os.path.join(hd, "chia_tap.csv"))}
    L["kich_ban"] = {r["scenario"]: r for r in doc_csv(os.path.join(hd, "kich_ban.csv"))}
    L["muc_tieu"] = json.load(open(os.path.join(hd, "muc_tieu.json"), encoding="utf-8"))
    # DMS
    L["frames"] = defaultdict(list)                    # clip -> list dòng frames.csv (đã sắp theo frame)
    for r in doc_csv(os.path.join(dd, "frames.csv")):
        L["frames"][r["clip"]].append(r)
    for c in L["frames"]:
        L["frames"][c].sort(key=lambda r: int(r["frame"]))
    L["events"] = defaultdict(list)                    # clip -> list dòng events.csv
    for r in doc_csv(os.path.join(dd, "events.csv")):
        L["events"][r["clip"]].append(r)
    L["diem"] = defaultdict(list)                      # (clip, frame) -> list dòng face_points.csv
    with open(os.path.join(dd, "face_points.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            L["diem"][(r["clip"], int(r["frame"]))].append(r)
    # OMS
    L["coco"], L["ten_lop"] = doc_coco(os.path.join(od, "instances_default.json"))
    L["anh"] = defaultdict(list)                       # image_id -> list annotation
    for a in L["coco"]["annotations"]:
        L["anh"][a["image_id"]].append(a)
    L["pose"] = defaultdict(dict)                      # person_ann_id -> {point: dòng pose_points.csv}
    for r in doc_csv(os.path.join(od, "pose_points.csv")):
        L["pose"][int(r["person_ann_id"])][int(r["point"])] = r
    L["vung_ghe"] = json.load(open(os.path.join(od, "so_do_ghe.json"), encoding="utf-8"))["vung"]
    return L

def diem_dung_duoc(L, clip, frame):
    """dict point_id -> (x, y) cho các điểm có toạ độ và không Outside."""
    return {int(p["point_id"]): (float(p["x"]), float(p["y"]))
            for p in L["diem"][(clip, frame)] if p["x"] != "" and p["outside"] == "0"}

# =====================================================================
# ĐÃ CÓ SẴN — bản cơ bản theo video
# =====================================================================
def hoso_danh_tinh_co_ban(L):
    """Video Day 23 · chặng 2: check_danh_tinh.py. Chỉ bắt dạng Ho_Ten và chữ GPS."""
    bt = re.compile(r"[A-Z][a-z]+_[A-Z][a-z]+|GPS|gps")
    for r in L["manifest"]:
        txt = r["file"] + " " + r["ghi_chu"]
        if "GPS tắt" in r["ghi_chu"] or "gps tắt" in r["ghi_chu"]:
            continue
        if bt.search(txt):
            flag("hoso", r["file"], "file+ghi_chu", "danh_tinh", "cao", "Ô 2", "DANH TINH")

def hoso_thieu_phieu_co_ban(L):
    """Video: ai chưa có mã phiếu thì in THIEU PHIEU. (Bản này còn ngây thơ — xem TODO-1.)"""
    for r in L["manifest"]:
        if not r["consent_id"]:
            flag("hoso", r["file"], "consent_id", "thieu_phieu", "cao", "Ô 2", "THIEU PHIEU")

def dms_bang_su_kien(L):
    """Video Day 21 · chặng 5: check_events.py (đã sửa: nhắm mắt <= 15 frame là quá ngắn)."""
    for clip, evs in L["events"].items():
        for e in evs:
            s, t, ten = int(e["start"]), int(e["end"]), e["event"]
            if t < s:
                flag("dms", clip, f"{t}-{s}", "end_nho_hon_start", "cao", "DMS", f"dòng {e['row']}: end < start")
                continue
            if t - s + 1 < SO_FRAME_TOI_THIEU.get(ten, 1):
                flag("dms", clip, f"{s}-{t}", "su_kien_qua_ngan", "cao", "DMS", f"dòng {e['row']}: {ten} {t-s+1} frame")

def oms_bai1_co_ban(L):
    """Video Day 22 (kiem_oms.py) + Day 23 (check_oms.py đã sửa: chỉ đếm person, trừ 1 người lớn + 1 trẻ)."""
    ten = L["ten_lop"]
    for img, anns in L["anh"].items():
        ghe = defaultdict(list)
        for a in anns:
            if ten[a["category_id"]] != "person":
                continue
            at = a.get("attributes", {})
            thieu = [k for k in ("seat", "age", "belt") if not at.get(k)]
            if thieu:
                flag("oms", img, f"ann={a['id']}", "thieu_thuoc_tinh", "cao", "Bài 1", "THIEU " + ",".join(thieu))
            if at.get("age") == "child" and at.get("seat") == "S1":
                flag("oms", img, f"ann={a['id']}", "tre_ghe_lai", "cao", "Bài 1", "TRE O GHE LAI")
            if at.get("seat"):
                ghe[at["seat"]].append(a)
        for s, ps in ghe.items():
            tuoi = [p.get("attributes", {}).get("age") or "chua_gan" for p in ps]
            if len(ps) > 1 and not (len(ps) == 2 and {"adult", "child"} == set(tuoi)):
                flag("oms", img, "ann=" + ";".join(str(p["id"]) for p in ps), "trung_ghe", "cao", "Bài 1", f"ghế {s}: {tuoi}")

# =====================================================================
# TODO — BẮT BUỘC
# =====================================================================
def todo1_hoso_phieu(L):
    """TODO-1 (Ô 2). Kiểm phiếu đồng ý cho clip source=real."""
    CAN_TICK = ["muc_dich", "du_lieu", "thoi_han", "rut_lai", "lien_he", "don_vi"]
    for r in L["manifest"]:
        if r["source"] != "real":
            continue
        cid = r["consent_id"]
        if not cid:
            flag("hoso", r["file"], "consent_id", "thieu_phieu", "cao", "Ô 2", "THIEU PHIEU")
            continue
        if cid not in L["phieu"]:
            flag("hoso", r["file"], "consent_id", "phieu_khong_ton_tai", "cao", "Ô 2", f"mã {cid} không có trong phieu_dong_y")
            continue
        p = L["phieu"][cid]
        if p["person_id"] != r["person_id"]:
            flag("hoso", r["file"], "consent_id", "phieu_sai_nguoi", "cao", "Ô 2", f"phiếu {cid} cho {p['person_id']} != {r['person_id']}")
            continue
        thieu_tick = [k for k in CAN_TICK if p.get(k) != "1"]
        if thieu_tick:
            flag("hoso", r["file"], "consent_id", "phieu_khong_hop_le", "cao", "Ô 2", f"thiếu tick: {','.join(thieu_tick)}")
            continue
        if p.get("nguoi_tick") != "nguoi_tham_gia":
            flag("hoso", r["file"], "consent_id", "phieu_khong_hop_le", "cao", "Ô 2", f"nguoi_tick={p.get('nguoi_tick')}")
            continue
        if p.get("trang_thai") == "da_rut":
            flag("hoso", r["file"], "consent_id", "phieu_khong_hop_le", "cao", "Ô 2", "phiếu đã rút")

def todo2_hoso_chia_tap_ma_tran(L):
    """TODO-2 (Ô 1, Ô 3). Chia tập và ma trận phủ."""
    for r in L["manifest"]:
        if r["source"] == "synth" and L["chia_tap"].get(r["file"]) == "test":
            flag("hoso", r["file"], "split", "synth_trong_test", "cao", "Ô 1", "synthetic trong tập test")
    nguoi_tap = defaultdict(set)
    for r in L["manifest"]:
        if r["source"] == "real" and r["file"] in L["chia_tap"]:
            nguoi_tap[r["person_id"]].add(L["chia_tap"][r["file"]])
    for pid, taps in nguoi_tap.items():
        if "train" in taps and "test" in taps:
            flag("hoso", pid, "split", "ro_ri_nguoi", "cao", "Ô 1", f"{pid} có clip ở cả train và test")
    mt = L["muc_tieu"]
    dem = Counter()
    for r in L["manifest"]:
        if r["source"] != "real":
            continue
        pk = L["nguoi"].get(r["person_id"], {}).get("phu_kien", "khong")
        dem[(pk, r["light"])] += 1
    for h in mt["hang"]:
        for c in mt["cot"]:
            if dem[(h, c)] < mt["muc_tieu_moi_o"]:
                flag("hoso", "ma_tran", f"{h}|{c}", "o_thieu", "tb", "Ô 3", f"có {dem[(h, c)]}, cần {mt['muc_tieu_moi_o']}")

def todo3_dms_su_kien_vs_frame(L):
    """TODO-3 (DMS). Đối chiếu hai chiều events ↔ nhãn frame."""
    MAP_EV = {"eyes_closed": ("eye", "closed"), "yawn": ("mouth", "yawn"), "phone": ("gaze", "phone")}
    for clip, frs in L["frames"].items():
        idx = {int(r["frame"]): r for r in frs}
        for nhom, vals in GIA_TRI.items():
            for r in frs:
                if r[nhom] not in vals:
                    flag("dms", clip, r["frame"], "gia_tri_khong_hop_le", "cao", "DMS", f"{nhom}={r[nhom]}")
        evs = L["events"].get(clip, [])
        ev_sorted = []
        for e in evs:
            s, t = int(e["start"]), int(e["end"])
            if t < s:
                continue
            ev_sorted.append((e["event"], s, t))
        for ten, s, t in ev_sorted:
            if ten not in MAP_EV:
                continue
            nhom, val = MAP_EV[ten]
            frame_range = [idx[f] for f in range(s, t + 1) if f in idx]
            if not frame_range:
                continue
            if ten == "eyes_closed":
                bad = [r for r in frame_range if r["eye"] == "open"]
                if bad:
                    fs = [int(r["frame"]) for r in bad]
                    for a, b in gop_frame(fs):
                        flag("dms", clip, f"{a}-{b}", "su_kien_vs_frame", "cao", "DMS", f"eyes_closed nhưng eye=open")
            else:
                cnt = sum(1 for r in frame_range if r[nhom] == val)
                if cnt < len(frame_range) / 2:
                    flag("dms", clip, f"{s}-{t}", "su_kien_vs_frame", "tb", "DMS", f"{ten}: chỉ {cnt}/{len(frame_range)} frame {nhom}={val}")
        for i, (ten1, s1, t1) in enumerate(ev_sorted):
            for ten2, s2, t2 in ev_sorted[i+1:]:
                if ten1 == ten2 and s2 <= t1:
                    flag("dms", clip, f"{s1}-{t2}", "chong_lan", "cao", "DMS", f"{ten1} chồng: {s1}-{t1} vs {s2}-{t2}")
        frame_nums = sorted(idx.keys())
        if not frame_nums:
            continue
        for ten, (nhom, val) in MAP_EV.items():
            nguong = SO_FRAME_TOI_THIEU.get(ten, 16)
            bools = [idx.get(f, {}).get(nhom) == val if f in idx else False for f in range(frame_nums[0], frame_nums[-1] + 1)]
            start0 = frame_nums[0]
            for rs, re_ in runs(bools):
                doan_len = re_ - rs + 1
                if doan_len < nguong:
                    continue
                abs_s, abs_e = rs + start0, re_ + start0
                covered = 0
                for ev_ten, es, et in ev_sorted:
                    if ev_ten != ten:
                        continue
                    ov_s = max(abs_s, es)
                    ov_e = min(abs_e, et)
                    if ov_e >= ov_s:
                        covered += ov_e - ov_s + 1
                if covered < doan_len / 2:
                    flag("dms", clip, f"{abs_s}-{abs_e}", "frame_thieu_su_kien", "cao", "DMS", f"{nhom}={val} {doan_len}f không có {ten}")

def todo4_dms_ear(L):
    """TODO-4 (DMS × Bài 3). EAR đối chiếu nhãn eye — ngưỡng theo từng clip."""
    for clip, frs in L["frames"].items():
        for mat in ("mattrai", "matphai"):
            ears_open = []
            for r in frs:
                if r["eye"] != "open":
                    continue
                d = diem_dung_duoc(L, clip, int(r["frame"]))
                val = ear_mat(d, mat)
                if val is not None:
                    ears_open.append(val)
            if not ears_open:
                continue
            median_open = statistics.median(ears_open)
            if median_open <= 0:
                continue
            thresh = 0.45 * median_open
            bad_frames = []
            for r in frs:
                if r["eye"] != "open":
                    continue
                d = diem_dung_duoc(L, clip, int(r["frame"]))
                val = ear_mat(d, mat)
                if val is not None and val < thresh:
                    bad_frames.append(int(r["frame"]))
            for seg in gop_frame(bad_frames):
                if seg[1] - seg[0] + 1 >= 5:
                    flag("dms", clip, f"{seg[0]}-{seg[1]}", "ear_vs_nhan", "tb", "Bài 3", f"eye=open nhưng EAR {mat} thấp")

def todo5_bai3_cau_truc(L):
    """TODO-5 (Bài 3, Facial Landmark 50). Cấu trúc điểm mặt."""
    from cabin_chuan import SKELETON_CUA_DIEM
    err_trung = defaultdict(list)
    err_thieu = defaultdict(list)
    err_occ_out = defaultdict(list)
    err_dao = defaultdict(list)
    for (clip, frame), points in L["diem"].items():
        seen_ids = Counter()
        sk_has = defaultdict(set)
        for p in points:
            pid = int(p["point_id"])
            seen_ids[pid] += 1
            sk = SKELETON_CUA_DIEM.get(pid)
            if sk:
                sk_has[sk].add(pid)
            if p["occluded"] == "1" and p["outside"] == "1":
                err_occ_out[clip].append(frame)
        for pid, cnt in seen_ids.items():
            if cnt > 1:
                err_trung[clip].append(frame)
                break
        for sk_name, sk_pts in SKELETON.items():
            if not sk_has[sk_name]:
                err_thieu[clip].append(frame)
                break
        x_mt = [float(p["x"]) for p in points if int(p["point_id"]) in range(14, 22) and p["x"] != "" and p["outside"] == "0"]
        x_mp = [float(p["x"]) for p in points if int(p["point_id"]) in range(22, 30) and p["x"] != "" and p["outside"] == "0"]
        if x_mt and x_mp and statistics.mean(x_mt) >= statistics.mean(x_mp):
            err_dao[clip].append(frame)
        x_lmt = [float(p["x"]) for p in points if int(p["point_id"]) in range(0, 5) and p["x"] != "" and p["outside"] == "0"]
        x_lmp = [float(p["x"]) for p in points if int(p["point_id"]) in range(5, 10) and p["x"] != "" and p["outside"] == "0"]
        if x_lmt and x_lmp and statistics.mean(x_lmt) >= statistics.mean(x_lmp):
            err_dao[clip].append(frame)
    for clip, fs in err_trung.items():
        for s, e in gop_frame(fs):
            flag("dms", clip, f"{s}-{e}", "trung_point_id", "cao", "Bài 3", "point_id lặp")
    for clip, fs in err_thieu.items():
        for s, e in gop_frame(fs):
            flag("dms", clip, f"{s}-{e}", "thieu_skeleton", "cao", "Bài 3", "thiếu skeleton")
    for clip, fs in err_occ_out.items():
        for s, e in gop_frame(fs):
            flag("dms", clip, f"{s}-{e}", "occ_va_out", "cao", "Bài 3", "occluded=1 và outside=1")
    for clip, fs in err_dao.items():
        for s, e in gop_frame(fs):
            flag("dms", clip, f"{s}-{e}", "dao_trai_phai", "cao", "Bài 3", "trái/phải đảo")

def todo6_bai2_mat_na(L):
    """TODO-6 (Bài 2, mặt nạ dây an toàn)."""
    ten = L["ten_lop"]
    try:
        from PIL import Image, ImageDraw
        import numpy as np
        HAS_PIL = True
    except ImportError:
        HAS_PIL = False
    for img, anns in L["anh"].items():
        belts_by_seat = defaultdict(list)
        persons_by_seat = defaultdict(list)
        for a in anns:
            cat = ten[a["category_id"]]
            at = a.get("attributes", {})
            if cat == "seatbelt":
                belts_by_seat[at.get("seat", "")].append(a)
            if cat == "person":
                persons_by_seat[at.get("seat", "")].append(a)
        for seat, persons in persons_by_seat.items():
            for p in persons:
                if p.get("attributes", {}).get("belt") == "fastened":
                    diag = [b for b in belts_by_seat.get(seat, []) if b.get("attributes", {}).get("part") == "diagonal"]
                    if not diag:
                        flag("oms", img, f"ann={p['id']}", "thieu_mat_na", "cao", "Bài 2", f"belt=fastened nhưng không có mặt nạ diagonal ở {seat}")
        if HAS_PIL:
            all_belts = [a for a in anns if ten[a["category_id"]] == "seatbelt" and a.get("segmentation")]
            for a in all_belts:
                if a.get("attributes", {}).get("part") != "diagonal":
                    continue
                seg = a["segmentation"]
                if not seg or not seg[0]:
                    continue
                poly = list(zip(seg[0][0::2], seg[0][1::2]))
                for p in anns:
                    if ten[p["category_id"]] != "person":
                        continue
                    pose = L["pose"].get(p["id"], {})
                    for wrist_pt in (10, 11):
                        pr = pose.get(wrist_pt)
                        if not pr or pr["x"] == "" or pr["occluded"] == "1" or pr["outside"] == "1":
                            continue
                        wx, wy = float(pr["x"]), float(pr["y"])
                        mask_img = Image.new("L", (1280, 960), 0)
                        ImageDraw.Draw(mask_img).polygon(poly, fill=255)
                        if mask_img.getpixel((min(int(wx), 1279), min(int(wy), 959))) > 0:
                            flag("oms", img, f"ann={a['id']};{p['id']}", "mat_na_phu_tay", "tb", "Bài 2", f"mặt nạ diagonal phủ cổ tay pt{wrist_pt}")
                            break
            for i, a1 in enumerate(all_belts):
                for a2 in all_belts[i+1:]:
                    if not a1.get("segmentation") or not a1["segmentation"][0]:
                        continue
                    if not a2.get("segmentation") or not a2["segmentation"][0]:
                        continue
                    p1 = list(zip(a1["segmentation"][0][0::2], a1["segmentation"][0][1::2]))
                    p2 = list(zip(a2["segmentation"][0][0::2], a2["segmentation"][0][1::2]))
                    im1 = Image.new("L", (1280, 960), 0)
                    ImageDraw.Draw(im1).polygon(p1, fill=255)
                    im2 = Image.new("L", (1280, 960), 0)
                    ImageDraw.Draw(im2).polygon(p2, fill=255)
                    arr1 = np.array(im1) > 0
                    arr2 = np.array(im2) > 0
                    inter = np.sum(arr1 & arr2)
                    s1, s2 = np.sum(arr1), np.sum(arr2)
                    smaller = min(s1, s2)
                    if smaller > 0 and inter / smaller > 0.3:
                        flag("oms", img, f"ann={a1['id']};{a2['id']}", "mat_na_trung", "tb", "Bài 2", f"trùng {inter}/{smaller}={inter/smaller:.0%}")

def todo7_bai4_pose(L):
    """TODO-7 (Bài 4, pose 17 điểm)."""
    ten = L["ten_lop"]
    for img, anns in L["anh"].items():
        for a in anns:
            if ten[a["category_id"]] != "person":
                continue
            pose = L["pose"].get(a["id"], {})
            if not pose:
                flag("oms", img, f"ann={a['id']}", "thieu_pose", "cao", "Bài 4", "person không có pose")
                continue
            for pt, pr in pose.items():
                if pr.get("occluded") == "1" and pr.get("outside") == "1":
                    flag("oms", img, f"ann={a['id']}", "pose_occ_out", "cao", "Bài 4", f"pt{pt} occluded+outside")
            visible = [pt for pt, pr in pose.items() if pr["x"] != "" and pr["occluded"] != "1" and pr["outside"] != "1"]
            has_moc = any(pt in visible for pt in MOC_DAU)
            scope_val = next((pr.get("scope", "") for pr in pose.values()), "")
            if len(visible) < NGUONG_POSE_VISIBLE and has_moc and scope_val != "UNCERTAIN_SCOPE":
                flag("oms", img, f"ann={a['id']}", "pose_thieu_scope", "tb", "Bài 4", f"chỉ {len(visible)} điểm Visible, cần scope")
            pts_xy = {}
            for pt, pr in pose.items():
                if pr["x"] != "" and pr["occluded"] != "1" and pr["outside"] != "1":
                    pts_xy[pt] = float(pr["x"])
            if 6 in pts_xy and 7 in pts_xy and pts_xy[7] >= pts_xy[6]:
                flag("oms", img, f"ann={a['id']}", "pose_dao_lr", "cao", "Bài 4", f"vai: x(7)={pts_xy[7]:.0f} >= x(6)={pts_xy[6]:.0f}")
            if 12 in pts_xy and 13 in pts_xy and pts_xy[13] >= pts_xy[12]:
                flag("oms", img, f"ann={a['id']}", "pose_dao_lr", "cao", "Bài 4", f"hông: x(13)={pts_xy[13]:.0f} >= x(12)={pts_xy[12]:.0f}")

# =====================================================================
# TUỲ CHỌN (+)
# =====================================================================
def tuychon_danh_tinh_nang_cao(L):
    """(+) Danh tính nâng cao: tên chữ thường, tọa độ, biển số."""
    HO = r"(?:nguyen|tran|le|pham|hoang|huynh|phan|vu|vo|dang|bui|do|ho|ngo|duong|ly|truong|doan)"
    bt_ten = re.compile(HO + r"[._]", re.IGNORECASE)
    bt_toa_do = re.compile(r"\d{1,3}\.\d{3,}")
    bt_bien = re.compile(r"\d{2}[A-Z]-\d{3}\.\d{2}")
    for r in L["manifest"]:
        txt = r["file"] + " " + r["ghi_chu"]
        if bt_ten.search(r["file"]):
            flag("hoso", r["file"], "file", "danh_tinh_ten_nang_cao", "cao", "Ô 2", f"tên trong file: {r['file']}")
        if bt_toa_do.search(r["ghi_chu"]) and "GPS tắt" not in r["ghi_chu"] and "gps tắt" not in r["ghi_chu"].lower():
            flag("hoso", r["file"], "ghi_chu", "danh_tinh_gps_nang_cao", "cao", "Ô 2", f"tọa độ: {r['ghi_chu']}")
        if bt_bien.search(txt):
            flag("hoso", r["file"], "ghi_chu", "danh_tinh_bien_so", "cao", "Ô 2", f"biển số: {r['ghi_chu']}")

def tuychon_dms_mar_kich_ban(L):
    """(+) MAR cao và số sự kiện theo kịch bản."""
    for clip, frs in L["frames"].items():
        bad_frames = []
        for r in frs:
            if r["mouth"] == "yawn":
                continue
            d = diem_dung_duoc(L, clip, int(r["frame"]))
            m = mar(d)
            if m is not None and m > 0.5:
                bad_frames.append(int(r["frame"]))
        for seg in gop_frame(bad_frames):
            if seg[1] - seg[0] + 1 >= 10:
                flag("dms", clip, f"{seg[0]}-{seg[1]}", "mar_vs_nhan", "tb", "DMS+", f"MAR cao nhưng mouth!=yawn")
    file_to_scenario = {r["file"]: r["scenario"] for r in L["manifest"]}
    clip_to_scenario = {}
    for r in L["manifest"]:
        base = r["file"].replace(".mp4", "")
        if base in L["events"] or base in L["frames"]:
            clip_to_scenario[base] = r["scenario"]
    for clip_name, scenario in clip_to_scenario.items():
        kb = L["kich_ban"].get(scenario)
        if not kb or kb.get("su_kien_ky_vong", "-") == "-":
            continue
        expected = {}
        for part in kb["su_kien_ky_vong"].split(";"):
            k, v = part.split("=")
            expected[k.strip()] = int(v.strip())
        actual = Counter()
        for e in L["events"].get(clip_name, []):
            s, t = int(e["start"]), int(e["end"])
            if t >= s:
                actual[e["event"]] += 1
        for ev_type, exp_count in expected.items():
            if actual.get(ev_type, 0) != exp_count:
                flag("dms", clip_name, "", "lech_kich_ban", "tb", "DMS+", f"kịch bản {scenario}: {ev_type} kỳ vọng {exp_count}, thực {actual.get(ev_type, 0)}")

def tuychon_oms_nang_cao(L):
    """(+) seat theo hông (trung điểm pose 12–13 nằm trong vùng ghế nào, so_do_ghe.json);
    belt=fastened mà hai vai không Visible; person nằm trong box child_seat nhưng khác seat;
    child_seat không có trẻ -> ứng viên 'ghế trống hay thiếu nhãn trẻ' (mức thấp, phải mở ảnh)."""
    pass

def tuychon_bai3_vi_tri(L):
    """(+) điểm ngoài hộp mặt; skeleton nhảy > 10% bề rộng mặt giữa hai frame;
    thứ tự dọc mắt < mũi < miệng (mức thấp: mặt ngửa với camera táp-lô là hợp lệ)."""
    pass

# =====================================================================
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lo"); ap.add_argument("--out", default="report.csv")
    a = ap.parse_args()
    L = nap_lo(a.lo)
    for fn in (hoso_danh_tinh_co_ban, dms_bang_su_kien, oms_bai1_co_ban,
               todo1_hoso_phieu, todo2_hoso_chia_tap_ma_tran, todo3_dms_su_kien_vs_frame, todo4_dms_ear,
               todo5_bai3_cau_truc, todo6_bai2_mat_na, todo7_bai4_pose,
               tuychon_danh_tinh_nang_cao, tuychon_dms_mar_kich_ban, tuychon_oms_nang_cao, tuychon_bai3_vi_tri):
        fn(L)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["phan", "doi_tuong", "vi_tri", "quy_tac", "muc", "bai", "chi_tiet"])
        w.writeheader(); w.writerows(FLAGS)
    c = Counter((x["phan"], x["quy_tac"]) for x in FLAGS)
    print(f"{len(FLAGS)} cờ -> {a.out}")
    for (p, q), n in sorted(c.items()):
        print(f"  {p:5s} {q:22s} {n}")

if __name__ == "__main__":
    main()
