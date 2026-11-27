# AI Career Match — Windows Setup

**Project team:** Ayan Sheikh & Ankit Singh

This Flask application reads a PDF/DOCX resume, detects skills, ranks suitable roles from the included `jobs.csv` sample dataset, and creates job-search links for LinkedIn, Naukri, Indeed, and Foundit.

## What's included in this version

- Resume upload (PDF/DOCX; maximum 5 MB)
- No manual job-description box: roles are recommended by comparing the resume with the role profiles in `jobs.csv`
- Preferred city input with browser autocomplete suggestions (for example, type `Ind` and choose Indore)
- Experience preference: Fresher, 1, 2, 3, 4, or 5+ years
- Responsive multi-column job cards with match scores and portal buttons
- Animated visual interface and resume skill insights
- Optional Jooble India live-job results, sorted by latest update
- Individual live-job details page with original application link
- Downloadable PDF resume analysis report with skills, role matches, and live opportunities

**Important:** Recommendations are ranked from the local sample `jobs.csv` dataset. Apply buttons open external portal search pages using the role, location, and experience keywords. They do not guarantee live vacancies or verify individual job listings. The match score is an estimate based on detected skill overlap and TF-IDF text similarity, not a hiring decision. Scanned/image-only PDFs may require OCR.

## Easiest way (recommended)

1. Extract this ZIP completely (right-click the ZIP → **Extract All**).
2. Open the extracted folder. You should see `app.py`, `matcher.py`, `resume_parser.py`, `requirements.txt`, `templates`, and `static`.
3. Double-click `run_windows.bat`.
4. Wait while it creates `.venv` and installs packages. Keep the terminal window open.
5. Open **http://127.0.0.1:5000** in Chrome or Edge.
6. Upload your resume, type/select a city, choose the experience level, and click **Analyse resume & find jobs**.
7. Use the LinkedIn, Naukri, Indeed, or Foundit buttons on each recommended role card.
8. Open **View Details** on a live job to see its detail page and original apply link.
9. Use **Download PDF Analysis Report** below the resume insights to save a report.
10. To stop the app, return to the terminal and press **Ctrl+C**.

The first setup requires an internet connection to download Python packages. Later runs should be faster because dependencies are already installed.

## Enable live job listings (Jooble India)

1. In the project folder, copy `.env.example` and rename the copy to `.env`.
2. Open `.env` in Notepad and set `JOOBLE_API_KEY=your_key_here` using the key you received from the India Jooble API registration page. Do not add quotes and do not share or upload this file.
3. Run `run_windows.bat` again. The script installs `requests`, `python-dotenv`, `reportlab`, and `tzdata` automatically.
4. Upload a resume, choose a city and experience level. The app makes one Jooble API request using the four highest-ranked role titles and displays returned listings sorted by their `updated` timestamp.
5. If `.env` is absent or the key is invalid, resume matching and external job-search buttons continue to work; the live-jobs section displays a helpful status message.

Jooble API keys are country-specific. This integration uses `https://in.jooble.org/api/{key}` and expects an India-region key. The free API quota and returned vacancy availability are controlled by Jooble.

## Manual setup in Windows CMD

```bat
py --version
py -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
```

Then open http://127.0.0.1:5000.

## Files

- `app.py` — Flask routes, form validation, and orchestration
- `resume_parser.py` — PDF and DOCX text extraction
- `matcher.py` — skill detection, TF-IDF similarity, role ranking, and job portal search URLs
- `live_jobs.py` — Jooble India API integration and newest-update sorting
- `.env.example` — safe template for local API key configuration
- `jobs.csv` — sample job-role profiles used for recommendations
- `requirements.txt` — Python dependencies
- `templates/index.html` — responsive interface, analysis results, and job cards
- `templates/job_detail.html` — individual live-job detail page
- `static/style.css` — visual styling, responsive job grid, and 3D-style animations
- `run_windows.bat` — automated Windows setup and run helper
