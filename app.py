import os
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory
from werkzeug.utils import secure_filename

from modules.veltech_db import init_db, lookup_student, log_verification, get_recent_logs
from modules.verification_engine import run_full_verification
from modules.evidence_graph import build_evidence_graph_base64
from modules.report_generation import generate_pdf_report

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
REPORT_DIR = os.path.join(BASE_DIR, "reports")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff"}

app = Flask(__name__)
app.secret_key = "docverify-ai-forensic-secret-key"
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)
init_db()


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/", methods=["GET"])
def index():
    student = lookup_student("22UECS0770")
    logs = get_recent_logs(8)
    return render_template("index.html", student=student, logs=logs)


@app.route("/verify", methods=["POST"])
def verify_document():
    if "marksheet" not in request.files:
        flash("Please choose a marksheet image file first.", "danger")
        return redirect(url_for("index"))

    file = request.files["marksheet"]
    if not file or file.filename == "":
        flash("No file selected. Please upload a PNG/JPG marksheet image.", "danger")
        return redirect(url_for("index"))

    if not allowed_file(file.filename):
        flash("Unsupported format. Upload PNG, JPG, JPEG, WEBP, or TIFF.", "danger")
        return redirect(url_for("index"))

    filename = secure_filename(file.filename)
    saved_path = os.path.join(UPLOAD_DIR, filename)
    file.save(saved_path)

    try:
        result = run_full_verification(saved_path)
        graph_b64 = build_evidence_graph_base64(result)
        pdf_name = generate_pdf_report(result, filename, REPORT_DIR)

        db_rec = result.get("db_record") or {}
        summary = (
            "All forensic and registry checks passed."
            if not result["discrepancies"]
            else "; ".join(result["discrepancies"])
        )
        log_verification(
            filename=filename,
            reg_no=db_rec.get("reg_no") or result["parsed"].get("reg_no") or "UNKNOWN",
            student_name=db_rec.get("student_name") or result["parsed"].get("student_name") or "UNKNOWN",
            verdict=result["verdict"],
            trust_score=result["trust_score"],
            summary=summary,
        )

        return render_template(
            "result.html",
            filename=filename,
            result=result,
            graph_b64=graph_b64,
            pdf_name=pdf_name,
        )
    except Exception as exc:
        flash(f"Verification Error: {exc}", "danger")
        return redirect(url_for("index"))


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_DIR, filename)


@app.route("/reports/<path:filename>")
def download_report(filename):
    return send_from_directory(REPORT_DIR, filename, as_attachment=True)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
