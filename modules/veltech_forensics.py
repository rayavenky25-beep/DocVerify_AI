import io
import cv2
import numpy as np
from PIL import Image, ImageChops


def analyze_forensics(image_path: str):
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError("Cannot open image for forensic analysis.")

    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    checks = []

    # 1. Resolution & Aspect Ratio Check
    aspect = w / max(h, 1)
    res_ok = w >= 500 and h >= 600 and 0.40 <= aspect <= 2.0
    checks.append({
        "id": "F01",
        "name": "Document Geometry & Resolution",
        "status": "PASS" if res_ok else "WARN",
        "score": 100 if res_ok else 75,
        "detail": f"Resolution {w}x{h}px (aspect {aspect:.2f}).",
    })

    # 2. Laplacian Sharpness / Blur Check
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    sharp_ok = lap_var >= 25.0
    checks.append({
        "id": "F02",
        "name": "Laplacian Focus & Sharpness",
        "status": "PASS" if sharp_ok else "WARN",
        "score": min(100, max(80, int((lap_var / 100.0) * 100))) if sharp_ok else 70,
        "detail": f"Laplacian variance = {lap_var:.1f} (threshold >= 25.0).",
    })

    # 3. Left Margin / Document Edge Structure Check
    left_roi = gray[int(h * 0.12):int(h * 0.88), 0:max(12, int(w * 0.18))]
    edges_left = cv2.Canny(left_roi, 50, 150)
    barcode_density = float(np.mean(edges_left > 0))
    barcode_ok = barcode_density >= 0.01
    checks.append({
        "id": "F03",
        "name": "Vel Tech Left Margin & Frame Structure",
        "status": "PASS" if barcode_ok else "WARN",
        "score": 96 if barcode_ok else 75,
        "detail": f"Left-margin edge density = {barcode_density:.3f}.",
    })

    # 4. Header Emblem / Seal Color & Contour Presence
    top_roi = img[0:int(h * 0.30), 0:w]
    hsv_top = cv2.cvtColor(top_roi, cv2.COLOR_BGR2HSV)
    sat_ratio = float(np.mean(hsv_top[:, :, 1] > 35))
    emblem_ok = sat_ratio >= 0.01
    checks.append({
        "id": "F04",
        "name": "Institutional Header Emblem & Seal",
        "status": "PASS" if emblem_ok else "WARN",
        "score": 96 if emblem_ok else 75,
        "detail": f"Header chrominance ratio = {sat_ratio:.3f}.",
    })

    # 5. Outer Document Border Continuity
    border_band = np.concatenate([
        gray[0:max(6, int(h * 0.05)), :].flatten(),
        gray[int(h * 0.95):h, :].flatten(),
    ])
    border_std = float(np.std(border_band))
    border_ok = border_std >= 4.0
    checks.append({
        "id": "F05",
        "name": "Outer Frame & Border Continuity",
        "status": "PASS" if border_ok else "WARN",
        "score": 94 if border_ok else 75,
        "detail": f"Border intensity variation = {border_std:.1f}.",
    })

    # 6. Error Level Analysis (ELA) — Detects localized copy-paste / re-saved edits
    pil_img = Image.open(image_path).convert("RGB")
    buf = io.BytesIO()
    pil_img.save(buf, format="JPEG", quality=90)
    buf.seek(0)
    resaved = Image.open(buf)
    diff = ImageChops.difference(pil_img, resaved)
    diff_arr = np.asarray(diff, dtype=np.float32)
    ela_mean = float(np.mean(diff_arr))
    ela_max = float(np.max(diff_arr))

    bh, bw = max(16, h // 12), max(16, w // 12)
    block_means = []
    for y in range(0, h - bh, bh):
        for x in range(0, w - bw, bw):
            block_means.append(float(np.mean(diff_arr[y:y + bh, x:x + bw])))
    b_arr = np.array(block_means) if block_means else np.array([ela_mean])
    z_max = float((np.max(b_arr) - np.mean(b_arr)) / (np.std(b_arr) + 1e-5))

    ela_tampered = z_max > 6.5 and ela_max > 48.0
    checks.append({
        "id": "F06",
        "name": "Error Level Analysis (ELA) Pixel Integrity",
        "status": "FAIL" if ela_tampered else "PASS",
        "score": 25 if ela_tampered else 97,
        "detail": f"ELA mean={ela_mean:.2f}, peak={ela_max:.1f}, block Z-score={z_max:.2f}.",
    })

    # 7. Local Noise / Background Uniformity Anomaly (Catches whiteout / brush painting)
    gray_f = gray.astype(np.float32)
    local_blur = cv2.GaussianBlur(gray_f, (5, 5), 0)
    noise_map = np.abs(gray_f - local_blur)
    zero_noise_ratio = float(np.mean(noise_map < 0.15))
    synthetic_patch = zero_noise_ratio > 0.78
    checks.append({
        "id": "F07",
        "name": "Micro-Texture & Paint Brush Anomaly Check",
        "status": "FAIL" if synthetic_patch else "PASS",
        "score": 30 if synthetic_patch else 96,
        "detail": f"Flat zero-noise pixel ratio = {zero_noise_ratio:.3f}.",
    })

    forensic_score = round(sum(c["score"] for c in checks) / len(checks), 1)
    return {
        "checks": checks,
        "forensic_score": forensic_score,
        "ela_tampered": ela_tampered,
        "synthetic_patch": synthetic_patch,
        "z_max": round(z_max, 2),
    }
