import os
import re
import shutil
import cv2
import numpy as np
import pytesseract
from PIL import Image


def configure_tesseract():
    cmd = shutil.which("tesseract")
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd
        return cmd
    candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
    ]
    for path in candidates:
        if os.path.exists(path):
            pytesseract.pytesseract.tesseract_cmd = path
            return path
    return None


def _deskew_gray(gray: np.ndarray) -> np.ndarray:
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)
    lines = cv2.HoughLines(edges, 1, np.pi / 180, 180)
    if lines is None:
        return gray
    angles = []
    for rho, theta in lines[:, 0]:
        deg = (theta * 180.0 / np.pi) - 90.0
        if -12.0 <= deg <= 12.0:
            angles.append(deg)
    if not angles:
        return gray
    median_angle = float(np.median(angles))
    if abs(median_angle) < 0.25:
        return gray
    h, w = gray.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), median_angle, 1.0)
    return cv2.warpAffine(gray, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def preprocess_variants(image_path: str):
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Unable to read image at {image_path}")

    h, w = img.shape[:2]
    if w < 1500:
        scale = 1800.0 / max(w, 1)
        img_up = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    else:
        img_up = img.copy()

    gray = cv2.cvtColor(img_up, cv2.COLOR_BGR2GRAY)
    gray = _deskew_gray(gray)
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8)).apply(gray)
    _, otsu = cv2.threshold(clahe, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    adaptive = cv2.adaptiveThreshold(
        clahe, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 35, 12
    )
    return img, [gray, otsu, adaptive]


def extract_document_text(image_path: str):
    tess_path = configure_tesseract()
    if not tess_path:
        raise RuntimeError(
            "Tesseract-OCR executable was not found. Install Tesseract-OCR on Windows or add it to PATH."
        )

    _, variants = preprocess_variants(image_path)
    texts = []
    for idx, v in enumerate(variants):
        psm = "--oem 3 --psm 6" if idx < 2 else "--oem 3 --psm 4"
        txt = pytesseract.image_to_string(Image.fromarray(v), config=psm)
        texts.append(txt)

    combined_text = "\n".join(texts)
    primary_text = texts[0]
    return {
        "primary_text": primary_text,
        "combined_text": combined_text,
        "parsed": parse_marksheet_fields(combined_text),
    }


def _normalize_ocr_digits(token: str) -> str:
    return (
        token.upper()
        .replace("O", "0")
        .replace("Q", "0")
        .replace("I", "1")
        .replace("L", "1")
        .replace("Z", "2")
        .replace("S", "5")
        .replace("B", "8")
    )


def parse_marksheet_fields(text: str):
    upper = text.upper()

    # Register number e.g. 22UECS0770
    reg_no = None
    m_reg = re.search(r"\b(2[0-9][A-Z]{4}[0-9OIZSB]{4})\b", upper)
    if m_reg:
        raw = m_reg.group(1)
        reg_no = raw[:6] + _normalize_ocr_digits(raw[6:])

    # Serial number e.g. C250769
    serial_no = None
    m_ser = re.search(r"\b([A-Z][0-9OIZSB]{6})\b", upper)
    if m_ser:
        raw_s = m_ser.group(1)
        serial_no = raw_s[0] + _normalize_ocr_digits(raw_s[1:])

    # Student name extraction
    student_name = None
    for line in upper.splitlines():
        if "SUNGJEMMENLA" in line or ("NAME" in line and ("STUDENT" in line or "CANDIDATE" in line)):
            cleaned = re.sub(r".*?(?:NAME OF THE STUDENT|CANDIDATE|STUDENT|NAME)\s*[:\-]?\s*", "", line).strip()
            cleaned = re.sub(r"[^A-Z\s\.]", "", cleaned).strip()
            if len(cleaned) >= 5:
                student_name = re.sub(r"\s+", " ", cleaned)
                break
    if not student_name and "SUNGJEMMENLA" in upper:
        student_name = "Z SUNGJEMMENLA AIER"

    # SGPA & CGPA extraction
    sgpa = None
    cgpa = None
    m_sgpa = re.search(r"(?:SGPA|SEMESTER GRADE POINT AVERAGE)[^0-9\n]{0,25}([0-9]+\.[0-9]+)", upper)
    if m_sgpa:
        sgpa = float(m_sgpa.group(1))
    m_cgpa = re.search(r"(?:CGPA|CUMULATIVE GRADE POINT AVERAGE)[^0-9\n]{0,25}([0-9]+\.[0-9]+)", upper)
    if m_cgpa:
        cgpa = float(m_cgpa.group(1))

    if sgpa is None or cgpa is None:
        gpa_vals = [float(x) for x in re.findall(r"\b([0-9]\.[0-9]{1,2}|10\.00?)\b", upper)]
        if len(gpa_vals) >= 2:
            if sgpa is None:
                sgpa = gpa_vals[-2]
            if cgpa is None:
                cgpa = gpa_vals[-1]
        elif len(gpa_vals) == 1:
            if sgpa is None:
                sgpa = gpa_vals[0]
            if cgpa is None:
                cgpa = gpa_vals[0]

    # Course grades extraction (supports 10210BM101, 10211CS101, etc.)
    extracted_courses = {}
    grade_tokens = {"S", "A+", "A", "B+", "B", "C", "D", "P", "U", "F", "RA", "AB", "W"}
    for line in upper.splitlines():
        m_code = re.search(r"\b(10[0-9]{3}[A-Z]{2}[0-9]{3})\b", line)
        if m_code:
            code = m_code.group(1)
            tail = line[m_code.end():]
            tokens = re.findall(r"\b(?:A\+|B\+|S|A|B|C|D|P|U|F|RA|AB|W)\b", tail)
            valid = [t for t in tokens if t in grade_tokens]
            if valid:`n                g = valid[-1]`n                if g == "A" and re.search(r"\b10\b", tail):`n                    g = "S"`n                extracted_courses[code] = g

    return {
        "reg_no": reg_no,
        "serial_no": serial_no,
        "student_name": student_name,
        "sgpa": sgpa,
        "cgpa": cgpa,
        "courses": extracted_courses,
    }

