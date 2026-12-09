import os
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def generate_pdf_report(result: dict, filename: str, output_dir: str) -> str:
    os.makedirs(output_dir, exist_ok=True)
    pdf_name = f"Forensic_Dossier_{os.path.splitext(filename)[0]}.pdf"
    pdf_path = os.path.join(output_dir, pdf_name)

    c = canvas.Canvas(pdf_path, pagesize=A4)
    width, height = A4
    y = height - 50

    c.setFont("Helvetica-Bold", 16)
    c.drawString(45, y, "DocVerify AI — Forensic Verification Dossier")
    y -= 22

    c.setFont("Helvetica", 10)
    c.drawString(45, y, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Source File: {filename}")
    y -= 24

    c.setFont("Helvetica-Bold", 12)
    c.drawString(45, y, f"Final Verdict: {result['verdict']} (Trust Score: {result['trust_score']}%)")
    y -= 24

    db_rec = result.get("db_record") or {}
    c.setFont("Helvetica-Bold", 11)
    c.drawString(45, y, "Candidate & Registry Summary")
    y -= 16
    c.setFont("Helvetica", 10)
    c.drawString(45, y, f"Register No: {db_rec.get('reg_no', 'N/A')} | Name: {db_rec.get('student_name', 'N/A')} | Serial: {db_rec.get('serial_no', 'N/A')}")
    y -= 15
    c.drawString(45, y, f"Official SGPA / CGPA: {db_rec.get('sgpa', 'N/A')} / {db_rec.get('cgpa', 'N/A')}")
    y -= 24

    c.setFont("Helvetica-Bold", 11)
    c.drawString(45, y, "Forensic & Database Checks")
    y -= 18
    c.setFont("Helvetica", 9.5)
    for chk in result["checks"]:
        line = f"[{chk['status']}] {chk['id']} - {chk['name']}: {chk['detail']}"
        c.drawString(45, y, line[:105])
        y -= 14
        if y < 70:
            c.showPage()
            y = height - 50
            c.setFont("Helvetica", 9.5)

    if result["discrepancies"]:
        y -= 10
        c.setFont("Helvetica-Bold", 11)
        c.drawString(45, y, "Detected Discrepancies / Tampering Flags")
        y -= 16
        c.setFont("Helvetica", 9.5)
        for d in result["discrepancies"]:
            c.drawString(45, y, f"- {d[:102]}")
            y -= 14

    c.save()
    return pdf_name
