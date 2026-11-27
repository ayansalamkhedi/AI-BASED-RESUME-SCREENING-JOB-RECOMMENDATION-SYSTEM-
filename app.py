"""Flask web app for AI-assisted resume screening and job recommendations."""
from flask import Flask, render_template, request, session, abort, send_file
from werkzeug.utils import secure_filename
from io import BytesIO
from uuid import uuid4
from datetime import datetime
from xml.sax.saxutils import escape
from reportlab.lib.enums import TA_CENTER

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether

from matcher import recommend_jobs
from resume_parser import extract_resume_text
from live_jobs import search_live_jobs

app = Flask(__name__)
app.secret_key = __import__("os").environ.get("FLASK_SECRET_KEY", "local-development-key-change-before-deployment")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB upload limit
ALLOWED_EXTENSIONS = {".pdf", ".docx"}
# In-memory result cache: extracted resume text is never retained. Only summary data is kept.
RESULT_CACHE = {}


@app.get("/")
def home():
    result = RESULT_CACHE.get(session.get("result_id"))
    if not result:
        return render_template("index.html", error=None)
    analysis = result["analysis"]
    return render_template("index.html", error=None, score=analysis["score"], category=analysis["category"],
                           matched_skills=analysis["matched_skills"], missing_skills=analysis["missing_skills"],
                           skill_score=analysis["skill_score"], text_score=analysis["text_score"],
                           recommended_jobs=result["recommended_jobs"], live_jobs=result["live_jobs"],
                           live_jobs_message="Your previous analysis is ready.", filename=result["filename"],
                           location=result["location"], experience=result["experience"], result_id=session.get("result_id"))


@app.post("/match")
def match_resume():
    upload = request.files.get("resume")
    location = request.form.get("location", "").strip()
    experience = request.form.get("experience", "Fresher").strip()

    if not upload or not upload.filename:
        return render_template("index.html", error="Please choose a PDF or DOCX resume."), 400
    if not location:
        return render_template("index.html", error="Please enter your preferred job location."), 400
    if experience not in {"Fresher", "1", "2", "3", "4", "5+"}:
        return render_template("index.html", error="Please select a valid experience level."), 400

    filename = secure_filename(upload.filename)
    if not filename or "." not in filename or "." + filename.rsplit(".", 1)[-1].lower() not in ALLOWED_EXTENSIONS:
        return render_template("index.html", error="Unsupported file type. Upload a PDF or DOCX file."), 400

    try:
        resume_text = extract_resume_text(upload)
        recommended_jobs = recommend_jobs(resume_text, location, experience)
        if not recommended_jobs:
            raise ValueError("No job roles are available. Please check that jobs.csv exists in the project folder.")
        # Search live vacancies using the best-matching role titles (one API call).
        live_jobs, live_jobs_message = search_live_jobs(
            [job["title"] for job in recommended_jobs[:4]], location, experience, limit=20
        )
        analysis = {
            "score": recommended_jobs[0]["score"],
            "category": "Great Match" if recommended_jobs[0]["score"] >= 80 else "Good Match" if recommended_jobs[0]["score"] >= 60 else "Average Match" if recommended_jobs[0]["score"] >= 35 else "Low Match",
            "matched_skills": recommended_jobs[0]["matched_skills"],
            "missing_skills": recommended_jobs[0]["missing_skills"],
            "skill_score": recommended_jobs[0]["skill_score"],
            "text_score": recommended_jobs[0]["text_score"]
        }
    except ValueError as exc:
        return render_template("index.html", error=str(exc)), 400
    except Exception:
        app.logger.exception("Unexpected error while analysing resume")
        return render_template("index.html", error="Something went wrong while analysing the resume. Check the terminal for details and try again."), 500

    result_id = uuid4().hex
    RESULT_CACHE[result_id] = {
        "analysis": analysis,
        "recommended_jobs": recommended_jobs,
        "live_jobs": live_jobs,
        "filename": filename,
        "location": location,
        "experience": experience,
        "created_at": datetime.now().strftime("%d %b %Y, %I:%M %p"),
    }
    # Keep this small local-demo cache bounded.
    while len(RESULT_CACHE) > 25:
        RESULT_CACHE.pop(next(iter(RESULT_CACHE)))
    session["result_id"] = result_id

    return render_template("index.html", error=None, score=analysis["score"], category=analysis["category"],
                           matched_skills=analysis["matched_skills"], missing_skills=analysis["missing_skills"],
                           skill_score=analysis["skill_score"], text_score=analysis["text_score"],
                           recommended_jobs=recommended_jobs, live_jobs=live_jobs, live_jobs_message=live_jobs_message,
                           filename=filename, location=location, experience=experience, result_id=result_id)


def _current_result():
    result_id = session.get("result_id")
    return RESULT_CACHE.get(result_id) if result_id else None


@app.get("/jobs/<int:job_index>")
def job_details(job_index):
    result = _current_result()
    if not result or job_index < 0 or job_index >= len(result["live_jobs"]):
        abort(404)
    job = result["live_jobs"][job_index]
    return render_template("job_detail.html", job=job, location=result["location"],
                           experience=result["experience"], job_index=job_index)


@app.get("/report.pdf")
def download_report():
    result = _current_result()
    if not result:
        return render_template("index.html", error="Please analyse a resume before downloading its report."), 400

    analysis = result["analysis"]
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm,
                            topMargin=17*mm, bottomMargin=17*mm, title="AI Career Match Resume Analysis")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportTitle", parent=styles["Title"], fontName="Helvetica-Bold",
                              fontSize=21, leading=26, textColor=colors.HexColor("#28245c"), alignment=TA_CENTER, spaceAfter=5))
    styles.add(ParagraphStyle(name="SectionHead", parent=styles["Heading2"], fontSize=12, leading=16,
                              textColor=colors.HexColor("#5143a5"), spaceBefore=13, spaceAfter=6))
    styles.add(ParagraphStyle(name="SmallBody", parent=styles["BodyText"], fontSize=8.5, leading=12, textColor=colors.HexColor("#344054")))
    styles.add(ParagraphStyle(name="Muted", parent=styles["BodyText"], fontSize=8, leading=11, textColor=colors.HexColor("#667085")))
    story = [Paragraph("AI CAREER MATCH", styles["ReportTitle"]),
             Paragraph("Resume Analysis & Job Recommendation Report", styles["Heading2"]),
             Paragraph("Designed & developed by Ayan Sheikh and Ankit Singh", styles["Muted"]), Spacer(1, 10)]

    meta = [
        ["Resume file", escape(result["filename"])],
        ["Preferred location", escape(result["location"])],
        ["Target experience", escape(result["experience"])],
        ["Report generated", escape(result["created_at"])],
        ["Top role match", f"{analysis['score']}% — {escape(analysis['category'])}"],
        ["Skill coverage score", f"{analysis['skill_score']}%"],
        ["Text similarity score", f"{analysis['text_score']}%"],
    ]
    table = Table(meta, colWidths=[42*mm, 130*mm])
    table.setStyle(TableStyle([("BACKGROUND", (0,0), (0,-1), colors.HexColor("#eef0ff")),
                               ("TEXTCOLOR", (0,0), (-1,-1), colors.HexColor("#26324b")),
                               ("FONTNAME", (0,0), (0,-1), "Helvetica-Bold"),
                               ("FONTSIZE", (0,0), (-1,-1), 8.5), ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#d8dced")),
                               ("VALIGN", (0,0), (-1,-1), "TOP"), ("LEFTPADDING", (0,0), (-1,-1), 8),
                               ("RIGHTPADDING", (0,0), (-1,-1), 8), ("TOPPADDING", (0,0), (-1,-1), 7),
                               ("BOTTOMPADDING", (0,0), (-1,-1), 7)]))
    story += [table, Paragraph("Skills detected", styles["SectionHead"]),
              Paragraph("<b>Matched:</b> " + (", ".join(escape(str(x)) for x in analysis["matched_skills"]) or "None detected"), styles["SmallBody"]),
              Spacer(1, 4), Paragraph("<b>Skills to build:</b> " + (", ".join(escape(str(x)) for x in analysis["missing_skills"]) or "No major gaps detected for the top role"), styles["SmallBody"]),
              Paragraph("Recommended job roles", styles["SectionHead"])]
    role_rows = [["Role", "Match", "Matched skills"]]
    for item in result["recommended_jobs"][:8]:
        role_rows.append([escape(str(item.get("title", "Job role"))), f"{item.get('score', 0)}%",
                          escape(", ".join(item.get("matched_skills", [])[:5]) or "Not specified")])
    role_table = Table(role_rows, colWidths=[55*mm, 20*mm, 97*mm], repeatRows=1)
    role_table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#28245c")),
                                    ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
                                    ("FONTSIZE", (0,0), (-1,-1), 8), ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#d8dced")),
                                    ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f7f8fc")]),
                                    ("VALIGN", (0,0), (-1,-1), "TOP"), ("LEFTPADDING", (0,0), (-1,-1), 6),
                                    ("RIGHTPADDING", (0,0), (-1,-1), 6), ("TOPPADDING", (0,0), (-1,-1), 6),
                                    ("BOTTOMPADDING", (0,0), (-1,-1), 6)]))
    story.append(role_table)
    if result["live_jobs"]:
        story.append(Paragraph("Live opportunities retrieved", styles["SectionHead"]))
        for item in result["live_jobs"][:10]:
            title = escape(str(item.get("title", "Job opportunity")))
            company = escape(str(item.get("company", "Company not specified")))
            loc = escape(str(item.get("location", "Location not specified")))
            source = escape(str(item.get("source", "Jooble")))
            link = item.get("link", "")
            link_line = f'<link href="{escape(link, {chr(34): "&quot;"})}" color="#5143a5">Open original listing</link>' if link.startswith("https://") else "Link unavailable"
            story.append(KeepTogether([Paragraph(f"<b>{title}</b> — {company}", styles["SmallBody"]),
                                       Paragraph(f"{loc} · {source} · {link_line}", styles["Muted"]), Spacer(1, 5)]))
    story += [Spacer(1, 12), Paragraph("Note: The match score is an estimate based on detected skills and text similarity. It is not a hiring decision. Live vacancy status, eligibility and application details should be verified on the original listing.", styles["Muted"])]
    doc.build(story)
    buffer.seek(0)
    return send_file(buffer, mimetype="application/pdf", as_attachment=True,
                     download_name="AI_Career_Match_Resume_Analysis.pdf")


@app.errorhandler(413)
def file_too_large(_error):
    return render_template("index.html", error="File is too large. Please upload a resume smaller than 5 MB."), 413


if __name__ == "__main__":
    # Local development server only. Do not expose this debug server to the public internet.
    app.run(host="127.0.0.1", port=5000, debug=False)
