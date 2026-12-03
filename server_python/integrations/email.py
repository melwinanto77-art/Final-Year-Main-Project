"""Email service — sends report DOCX to users after admin approval.
Degrades gracefully: without SMTP config, logs instead of sending.
"""
import html as html_lib
import io
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication


def _slug(name: str) -> str:
    s = (name or "venture").lower()
    return "".join(c if c.isalnum() or c == "-" else "-" for c in s).strip("-") or "venture"


def build_report_docx(report_data: dict, client_data: dict | None = None) -> io.BytesIO:
    """Render the admin-approved report as a real Office Open XML .docx.

    Returns a BytesIO positioned at 0 so callers can .read() or attach it
    directly. Never mutates the inputs.
    """
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()

    # Page margins — a bit tighter than default for a denser report look.
    for section in doc.sections:
        section.left_margin = Inches(0.9)
        section.right_margin = Inches(0.9)
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)

    # Title
    title = doc.add_heading(report_data.get("name", "Strategy Report"), level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run(
        f'{(report_data.get("vertical") or "startups").upper()}  ·  PUBLISHED'
    )
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(0x8C, 0x6D, 0x58)

    # Divider
    doc.add_paragraph("_" * 60).alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Score panel
    score = report_data.get("adminScore") if report_data.get("adminScore") is not None else report_data.get("score", 0)
    verdict = report_data.get("adminVerdict") or (
        "GO" if (report_data.get("decision") == 1) else "PIVOT" if report_data.get("decision") == 0 else "PENDING"
    )

    score_p = doc.add_paragraph()
    score_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = score_p.add_run(f"Venture Orbital Score: {score}/100")
    r.bold = True
    r.font.size = Pt(18)
    r.font.color.rgb = RGBColor(0xD4, 0xAF, 0x37)

    verdict_p = doc.add_paragraph()
    verdict_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    vr = verdict_p.add_run(f"Verdict: {verdict}")
    vr.bold = True
    vr.font.size = Pt(12)

    # Company & contact table
    doc.add_heading("Company", level=1)
    client = client_data or {}
    if isinstance(client_data, dict):
        table = doc.add_table(rows=0, cols=2)
        table.style = "Light Grid Accent 1"
        for label, value in [
            ("Company", client.get("company") or report_data.get("name", "—")),
            ("Industry", client.get("industry") or report_data.get("vertical") or "—"),
            ("Stage", client.get("stage") or "—"),
            ("Geography", client.get("geography") or "—"),
            ("Business Model", client.get("businessModel") or "—"),
            ("Contact", client.get("contact") or "—"),
            ("Email", client.get("email") or "—"),
        ]:
            row = table.add_row().cells
            row[0].text = label
            row[1].text = str(value)
            for para in row[0].paragraphs:
                for rr in para.runs:
                    rr.bold = True

    # Admin analysis
    analysis = (report_data.get("adminAnalysis") or "").strip()
    if analysis:
        doc.add_heading("Our Analysis", level=1)
        doc.add_paragraph(analysis)

    # Strengths
    strengths = (report_data.get("adminStrengths") or "").strip()
    if strengths:
        doc.add_heading("Strengths", level=1)
        for line in [ln.strip() for ln in strengths.splitlines() if ln.strip()]:
            doc.add_paragraph(line, style="List Bullet")

    # Risks
    risks = (report_data.get("adminRisks") or "").strip()
    if risks:
        doc.add_heading("Risks & Concerns", level=1)
        for line in [ln.strip() for ln in risks.splitlines() if ln.strip()]:
            doc.add_paragraph(line, style="List Bullet")

    # Admin note
    note = (report_data.get("approvalNote") or "").strip()
    if note:
        doc.add_heading("Note from Our Team", level=1)
        doc.add_paragraph(note)

    # Footer
    doc.add_paragraph()
    footer = doc.add_paragraph()
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr = footer.add_run("The Venture Orbital")
    fr.italic = True
    fr.font.size = Pt(9)
    fr.font.color.rgb = RGBColor(0x9A, 0x9A, 0x9A)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


def _build_report_html(report_data: dict) -> str:
    """Generate the report HTML with admin's manual analysis."""
    score = report_data.get("score") or report_data.get("adminScore") or 0
    verdict = report_data.get("adminVerdict") or report_data.get("decision") or "PENDING"
    verdict_map = {"GO": "GO", "CONDITIONAL": "CONDITIONAL", "PIVOT": "PIVOT", "REJECT": "REJECT"}
    verdict_label = verdict_map.get(verdict, verdict)
    verdict_color = (
        "#16a34a" if verdict == "GO"
        else "#dc2626" if verdict == "REJECT"
        else "#ea580c" if verdict == "PIVOT"
        else "#ca8a04"
    )

    analysis = report_data.get("adminAnalysis", "")
    analysis_section = ""
    if analysis:
        analysis_section = f'''
        <div style="background: #f0fdf4; border: 2px solid #16a34a; border-radius: 12px; padding: 20px; margin: 20px 0;">
            <h3 style="margin: 0 0 12px 0; color: #16a34a;">Our Analysis</h3>
            <p style="color: #166534; line-height: 1.6; white-space: pre-wrap;">{analysis}</p>
        </div>'''

    strengths = report_data.get("adminStrengths", "")
    strengths_section = ""
    if strengths:
        items = "".join(f"<li style='margin-bottom:4px;'>{s.strip()}</li>" for s in strengths.split("\n") if s.strip())
        strengths_section = f'''
        <div style="background: #ecfdf5; border-radius: 12px; padding: 20px; margin: 20px 0;">
            <h3 style="margin: 0 0 8px 0; color: #059669;">Strengths</h3>
            <ul style="color: #065f46; margin: 0; padding-left: 20px;">{items}</ul>
        </div>'''

    risks = report_data.get("adminRisks", "")
    risks_section = ""
    if risks:
        items = "".join(f"<li style='margin-bottom:4px;'>{r.strip()}</li>" for r in risks.split("\n") if r.strip())
        risks_section = f'''
        <div style="background: #fef2f2; border-radius: 12px; padding: 20px; margin: 20px 0;">
            <h3 style="margin: 0 0 8px 0; color: #dc2626;">Risks & Concerns</h3>
            <ul style="color: #991b1b; margin: 0; padding-left: 20px;">{items}</ul>
        </div>'''

    note = report_data.get("approvalNote", "")
    note_section = ""
    if note:
        note_section = f'''
        <div style="background: #eff6ff; border-radius: 12px; padding: 20px; margin: 20px 0;">
            <h3 style="margin: 0 0 8px 0; color: #2563eb;">Note from Our Team</h3>
            <p style="color: #1e40af; line-height: 1.6;">{note}</p>
        </div>'''

    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>{report_data.get("name", "Report")} — Strategy Report</title></head>
<body style="font-family: Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px;">
  <h1 style="color: #1a1a1a;">{report_data.get("name", "Report")}</h1>
  <p style="color: #666;">{(report_data.get("vertical", "startups")).upper()} · PUBLISHED</p>
  <div style="background: #f8f9fa; border: 2px solid #D4AF37; border-radius: 12px; padding: 20px; margin: 20px 0;">
    <h2 style="margin: 0; color: #D4AF37;">Venture Orbital Score: {score}/100</h2>
    <span style="display: inline-block; padding: 4px 12px; border-radius: 20px; background: {verdict_color}; color: white; font-weight: bold; margin-top: 8px;">{verdict_label}</span>
  </div>
  {analysis_section}
  {strengths_section}
  {risks_section}
  {note_section}
  <p style="color: #999; font-size: 12px; margin-top: 40px;">The Venture Orbital</p>
</body>
</html>"""


def _resolve_recipient(client_data) -> str | None:
    if isinstance(client_data, str):
        return None
    if isinstance(client_data, dict):
        return (client_data.get("email") or "").strip() or None
    return (getattr(client_data, "email", None) or "").strip() or None


def _send_smtp_message(msg: MIMEMultipart, recipient_email: str, success_msg: str) -> dict:
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    if not smtp_host:
        print(f"[EMAIL] SMTP not configured. Would send \"{msg['Subject']}\" to {recipient_email}")
        return {"sent": False, "message": "SMTP not configured — email logged but not sent."}

    try:
        port = int(os.getenv("SMTP_PORT", "587"))
        secure = os.getenv("SMTP_SECURE", "false").lower() == "true"
        smtp_user = os.getenv("SMTP_USER", "").strip()
        smtp_pass = os.getenv("SMTP_PASS", "").strip()
        if port == 465:
            with smtplib.SMTP_SSL(smtp_host, port, timeout=20) as server:
                if smtp_user:
                    server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host, port, timeout=20) as server:
                if secure or port == 587:
                    server.ehlo()
                    server.starttls()
                    server.ehlo()
                if smtp_user:
                    server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        return {"sent": True, "message": success_msg}
    except Exception as e:
        print(f"[EMAIL] Failed to send to {recipient_email}: {e}")
        return {"sent": False, "message": f"Email failed: {e}"}


def send_report_email(report_data: dict, client_data: dict) -> dict:
    """Send the report as a .docx email attachment to the user.

    Returns {"sent": bool, "message": str}.
    """
    recipient_email = _resolve_recipient(client_data)
    if not recipient_email:
        return {"sent": False, "message": "No email address on file for this client."}

    html = _build_report_html(report_data)
    slug = _slug(report_data.get("name"))

    msg = MIMEMultipart()
    msg["From"] = os.getenv("SMTP_FROM", '"The Venture Orbital" <reports@ventureorbital.com>')
    msg["To"] = recipient_email
    msg["Subject"] = f"Your Venture Strategy Report: {report_data.get('name', 'Report')}"

    msg.attach(MIMEText(html, "html"))

    # Real Office Open XML .docx — python-docx renders a proper Word document
    # that any Office/Google Docs/LibreOffice client can open cleanly.
    try:
        docx_buf = build_report_docx(report_data, client_data if isinstance(client_data, dict) else None)
        docx_attachment = MIMEApplication(
            docx_buf.read(),
            _subtype="vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        docx_attachment.add_header(
            "Content-Disposition", "attachment", filename=f"{slug}-strategy-report.docx"
        )
        msg.attach(docx_attachment)
    except Exception as e:
        # If python-docx isn't installed or rendering fails, fall back to the
        # HTML-as-.doc attachment so the email still ships with something.
        print(f"[EMAIL] .docx render failed ({e}); attaching HTML .doc fallback.")
        doc_attachment = MIMEApplication(("\ufeff" + html).encode("utf-8"), _subtype="msword")
        doc_attachment.add_header("Content-Disposition", "attachment", filename=f"{slug}-strategy-report.doc")
        msg.attach(doc_attachment)

    return _send_smtp_message(msg, recipient_email, f"Report emailed to {recipient_email}")


def _build_intake_plan_docx(report_data: dict, client_data: dict | None, intake_scoring: dict) -> io.BytesIO:
    """Build a preliminary .docx containing intake module scores and strategic plan."""
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()
    for section in doc.sections:
        section.left_margin = Inches(0.85)
        section.right_margin = Inches(0.85)
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)

    venture_name = report_data.get("name", "Venture Submission")
    title = doc.add_heading(f"{venture_name} — Intake Scoring & Strategic Plan", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rsub = sub.add_run("Regarding your venture submission from The Venture Orbital")
    rsub.italic = True
    rsub.font.size = Pt(10.5)
    rsub.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    score_p = doc.add_paragraph()
    score_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rs = score_p.add_run(
        f"Preliminary Orbital Score: {intake_scoring.get('overallScore', 0)}/100  "
        f"({intake_scoring.get('readinessBand', 'EVALUATED')} · {intake_scoring.get('preliminaryVerdict', 'REVIEWING')})"
    )
    rs.bold = True
    rs.font.size = Pt(14)
    rs.font.color.rgb = RGBColor(0xB8, 0x86, 0x0B)

    doc.add_heading("Module-by-Module Output Scoring", level=1)
    modules_list = intake_scoring.get("modules") or []
    if modules_list:
        table = doc.add_table(rows=1, cols=3)
        table.style = "Light Grid Accent 1"
        hdr = table.rows[0].cells
        hdr[0].text = "Module"
        hdr[1].text = "Score"
        hdr[2].text = "Key Insight"
        for item in modules_list:
            row = table.add_row().cells
            row[0].text = str(item.get("title", item.get("key", "")))
            row[1].text = f"{item.get('score', 0)}/100"
            row[2].text = str(item.get("summary", ""))

    plan_items = intake_scoring.get("plan") or []
    if plan_items:
        doc.add_heading("Recommended Strategic Plan & Next Steps", level=1)
        for step in plan_items:
            doc.add_paragraph(str(step), style="List Bullet")

    doc.add_paragraph()
    regards = doc.add_paragraph()
    regards.add_run("Regards,\nThe Venture Orbital Team").italic = True

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


def _build_intake_scoring_html(report_data: dict, client_data: dict | None, intake_scoring: dict) -> str:
    esc = html_lib.escape
    venture_name = esc(str(report_data.get("name", "Your Venture")))
    founder_name = esc(str((client_data or {}).get("contact") or (client_data or {}).get("company") or "Founder"))
    overall = intake_scoring.get("overallScore", 0)
    band = esc(str(intake_scoring.get("readinessBand", "EVALUATED")))
    verdict = esc(str(intake_scoring.get("preliminaryVerdict", "PENDING ADMIN REVIEW")))

    rows_html = ""
    for m in intake_scoring.get("modules") or []:
        m_title = esc(str(m.get("title", m.get("key", ""))))
        m_score = int(m.get("score", 0))
        m_summary = esc(str(m.get("summary", "")))
        badge_color = "#16a34a" if m_score >= 75 else "#b8860b" if m_score >= 55 else "#dc2626"
        rows_html += (
            f"<tr>"
            f"<td style='padding:10px 12px;border-bottom:1px solid #e2e8f0;font-weight:bold;color:#0B1B36;'>{m_title}</td>"
            f"<td style='padding:10px 12px;border-bottom:1px solid #e2e8f0;text-align:center;font-weight:bold;color:{badge_color};'>{m_score}/100</td>"
            f"<td style='padding:10px 12px;border-bottom:1px solid #e2e8f0;color:#334155;'>{m_summary}</td>"
            f"</tr>"
        )

    plan_html = "".join(
        f"<li style='margin-bottom:8px;color:#1e293b;'>{esc(str(p))}</li>"
        for p in (intake_scoring.get("plan") or [])
    )

    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>The Venture Orbital — Intake Scoring &amp; Plan</title></head>
<body style="font-family: Arial, sans-serif; max-width: 760px; margin: 0 auto; padding: 24px; color: #0B1B36; background: #FBFCFE;">
  <div style="background: #0B1B36; color: #FBFCFE; padding: 24px; border-radius: 14px; border-bottom: 4px solid #D4AF37;">
    <p style="margin: 0 0 6px 0; font-size: 11px; letter-spacing: 2px; color: #F5D77F; text-transform: uppercase;">Regarding Your Submission · The Venture Orbital</p>
    <h1 style="margin: 0; font-size: 24px; color: #FBFCFE;">{venture_name}</h1>
  </div>

  <p style="margin-top: 20px; font-size: 15px; line-height: 1.6;">
    Hello <strong>{founder_name}</strong>,<br><br>
    Greetings from <strong>The Venture Orbital</strong>! Regarding the venture intake you submitted, our analytical engines have generated your preliminary output scoring and strategic plan below. Your submission is now queued for final administrator review and verdict publication.
  </p>

  <div style="background: #FAF5E6; border: 2px solid #D4AF37; border-radius: 12px; padding: 18px 22px; margin: 20px 0;">
    <div style="font-size: 12px; text-transform: uppercase; letter-spacing: 1px; color: #B8860B; font-weight: bold;">Venture Orbital Preliminary Score</div>
    <div style="font-size: 32px; font-weight: bold; color: #0B1B36; margin: 4px 0;">{overall}/100</div>
    <div style="font-size: 13px; color: #3D5A80; font-weight: bold;">Readiness Band: {band} &nbsp;|&nbsp; Preliminary Signal: {verdict}</div>
  </div>

  <h2 style="font-size: 17px; color: #0B1B36; border-bottom: 2px solid #D4AF37; padding-bottom: 6px;">Output Scoring Breakdown</h2>
  <table style="width: 100%; border-collapse: collapse; font-size: 13.5px; margin-bottom: 22px;">
    <thead>
      <tr style="background: #0B1B36; color: #F5D77F;">
        <th style="padding: 10px 12px; text-align: left;">Engine</th>
        <th style="padding: 10px 12px; text-align: center;">Score</th>
        <th style="padding: 10px 12px; text-align: left;">Output Summary</th>
      </tr>
    </thead>
    <tbody>{rows_html}</tbody>
  </table>

  <h2 style="font-size: 17px; color: #0B1B36; border-bottom: 2px solid #D4AF37; padding-bottom: 6px;">Recommended Strategic Plan</h2>
  <ul style="padding-left: 20px; line-height: 1.6; font-size: 14px;">{plan_html}</ul>

  <div style="margin-top: 28px; padding-top: 16px; border-top: 1px solid #cbd5e1; font-size: 14px; color: #334155;">
    <p style="margin: 0;">Regards,</p>
    <p style="margin: 4px 0 0 0; font-weight: bold; color: #0B1B36;">The Venture Orbital</p>
    <p style="margin: 2px 0 0 0; font-size: 12px; color: #64748b;">Every great idea deserves a verdict backed by evidence.</p>
  </div>
</body>
</html>"""


def send_intake_scoring_email(report_data: dict, client_data: dict | None, intake_scoring: dict) -> dict:
    """Automatically email the client their intake scoring & strategic plan right after submission."""
    recipient_email = _resolve_recipient(client_data)
    if not recipient_email:
        return {"sent": False, "message": "No client email address on file."}

    html = _build_intake_scoring_html(report_data, client_data, intake_scoring)
    slug = _slug(report_data.get("name"))

    msg = MIMEMultipart()
    msg["From"] = os.getenv("SMTP_FROM", '"The Venture Orbital" <reports@ventureorbital.com>')
    msg["To"] = recipient_email
    msg["Subject"] = f"Regarding Your Venture Orbital Intake Scoring & Plan: {report_data.get('name', 'Venture')}"
    msg.attach(MIMEText(html, "html"))

    try:
        docx_buf = _build_intake_plan_docx(report_data, client_data, intake_scoring)
        docx_attachment = MIMEApplication(
            docx_buf.read(),
            _subtype="vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        docx_attachment.add_header(
            "Content-Disposition", "attachment", filename=f"{slug}-intake-scoring-plan.docx"
        )
        msg.attach(docx_attachment)
    except Exception as e:
        print(f"[EMAIL] Intake .docx render failed ({e}); sending HTML email only.")

    return _send_smtp_message(
        msg,
        recipient_email,
        f"Intake scoring & plan emailed to {recipient_email}",
    )


def send_contact_email(payload: dict) -> dict:
    """Deliver a public Contact Us inquiry to the Venture Orbital / DYWEBIX team inbox."""
    esc = html_lib.escape
    target_email = (
        os.getenv("CONTACT_EMAIL", "").strip()
        or os.getenv("SMTP_USER", "").strip()
        or "dywebixtechnologies@gmail.com"
    )
    sender_name = esc(str(payload.get("fullName") or "Visitor"))
    sender_email = str(payload.get("email") or "").strip()
    company = esc(str(payload.get("company") or "—"))
    subject_topic = esc(str(payload.get("subject") or "General Inquiry"))
    message_body = esc(str(payload.get("message") or ""))

    html = f"""<!DOCTYPE html>
<html>
<body style="font-family: Arial, sans-serif; max-width: 680px; margin: 0 auto; padding: 20px; color: #0B1B36;">
  <div style="background: #0B1B36; color: #FBFCFE; padding: 20px; border-radius: 12px; border-bottom: 3px solid #D4AF37;">
    <h2 style="margin: 0; font-size: 20px;">New Contact Inquiry — The Venture Orbital</h2>
  </div>
  <div style="padding: 18px 0; font-size: 14px; line-height: 1.6;">
    <p><strong>Name:</strong> {sender_name}</p>
    <p><strong>Email:</strong> {esc(sender_email)}</p>
    <p><strong>Company:</strong> {company}</p>
    <p><strong>Topic:</strong> {subject_topic}</p>
    <p><strong>Message:</strong></p>
    <div style="background: #F5F7FA; border-left: 4px solid #D4AF37; padding: 12px 16px; white-space: pre-wrap;">{message_body}</div>
  </div>
  <p style="font-size: 12px; color: #64748b;">Regards,<br>The Venture Orbital Contact Desk</p>
</body>
</html>"""

    msg = MIMEMultipart()
    msg["From"] = os.getenv("SMTP_FROM", '"The Venture Orbital" <reports@ventureorbital.com>')
    msg["To"] = target_email
    if sender_email:
        msg["Reply-To"] = sender_email
    msg["Subject"] = f"[Venture Orbital Contact] {payload.get('subject') or 'Inquiry'} — {payload.get('fullName') or 'Visitor'}"
    msg.attach(MIMEText(html, "html"))

    return _send_smtp_message(msg, target_email, f"Contact message emailed to {target_email}")


def send_password_reset_email(recipient_email: str, full_name: str, temp_password: str) -> dict:
    """Send a temporary password for client account recovery."""
    esc = html_lib.escape
    html = f"""<!DOCTYPE html>
<html>
<body style="font-family: Arial, sans-serif; max-width: 640px; margin: 0 auto; padding: 20px; color: #0B1B36;">
  <h2 style="color: #0B1B36;">The Venture Orbital — Account Recovery</h2>
  <p>Hello <strong>{esc(full_name or 'Founder')}</strong>,</p>
  <p>Regarding your password recovery request for <strong>The Venture Orbital</strong>, a temporary password has been generated for your client account:</p>
  <div style="background: #FAF5E6; border: 2px solid #D4AF37; border-radius: 10px; padding: 14px 18px; margin: 16px 0; font-family: monospace; font-size: 16px; font-weight: bold;">
    {esc(temp_password)}
  </div>
  <p>You can sign in using this temporary password or continue anytime via <strong>Continue with Google</strong>.</p>
  <p>Regards,<br><strong>The Venture Orbital</strong></p>
</body>
</html>"""

    msg = MIMEMultipart()
    msg["From"] = os.getenv("SMTP_FROM", '"The Venture Orbital" <reports@ventureorbital.com>')
    msg["To"] = recipient_email
    msg["Subject"] = "The Venture Orbital — Temporary Password Recovery"
    msg.attach(MIMEText(html, "html"))

    return _send_smtp_message(msg, recipient_email, f"Recovery email sent to {recipient_email}")
