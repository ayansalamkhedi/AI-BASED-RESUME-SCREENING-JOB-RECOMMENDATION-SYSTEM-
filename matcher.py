"""Resume/job matching with explainable skill overlap and portal job searches."""
import csv
import re
from pathlib import Path
from urllib.parse import quote_plus

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

BASE_DIR = Path(__file__).resolve().parent
SKILLS = [
    "python", "java", "c++", "c", "c#", "javascript", "typescript", "html", "css",
    "react", "angular", "vue", "node.js", "express", "flask", "django", "fastapi",
    "php", "sql", "mysql", "postgresql", "mongodb", "sqlite", "git", "github",
    "docker", "kubernetes", "aws", "azure", "gcp", "linux", "rest api", "api",
    "machine learning", "deep learning", "natural language processing", "nlp", "tensorflow",
    "pytorch", "scikit-learn", "pandas", "numpy", "data analysis", "excel", "power bi",
    "tableau", "statistics", "data visualization", "communication", "problem solving",
    "oop", "data structures", "algorithms", "testing", "selenium", "agile", "scrum",
    "spring boot", ".net", "redis", "kafka", "spark", "hadoop", "computer vision",
    "transformers", "llm", "prompt engineering", "cybersecurity", "networking", "salesforce",
    "restful api", "object oriented programming", "core java", "jdbc", "hibernate",
    "microservices", "wordpress", "bootstrap", "jquery", "figma", "manual testing"
]

DISPLAY = {"c": "C", "c++": "C++", "c#": "C#", "nlp": "NLP", "oop": "OOP", "api": "API",
           "aws": "AWS", "gcp": "GCP", "sql": "SQL", "html": "HTML", "css": "CSS", "llm": "LLM", "rest api": "REST API"}


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def detect_skills(text: str) -> list[str]:
    normalized = _normalise(text)
    found = []
    for skill in SKILLS:
        term = skill.lower()
        # Match phrases and short skill names without matching inside unrelated words.
        pattern = r"(?<![a-z0-9+#.])" + re.escape(term) + r"(?![a-z0-9+#.])"
        if re.search(pattern, normalized):
            label = DISPLAY.get(term, term.title())
            if label not in found:
                found.append(label)
    # Common equivalent phrases are treated as the same skill.
    aliases = {"Object Oriented Programming": "OOP", "Core Java": "Java", "RESTful API": "API", "REST API": "API"}
    found = [aliases.get(x, x) for x in found]
    return list(dict.fromkeys(found))


def _text_similarity(text_a: str, text_b: str) -> float:
    try:
        matrix = TfidfVectorizer(stop_words="english", ngram_range=(1, 2)).fit_transform([text_a, text_b])
        return float(cosine_similarity(matrix[0:1], matrix[1:2])[0][0]) * 100
    except ValueError:
        return 0.0


def _score_pair(text_a: str, text_b: str) -> dict:
    a_skills, b_skills = set(detect_skills(text_a)), set(detect_skills(text_b))
    matched = sorted(a_skills & b_skills)
    missing = sorted(b_skills - a_skills)
    skill_score = (len(matched) / len(b_skills) * 100) if b_skills else None
    text_score = _text_similarity(text_a, text_b)
    # When requirements contain detectable skills, prioritize transparent skill coverage.
    # If none are detected, fall back to text similarity instead of fabricating a skill score.
    score = round((0.80 * skill_score + 0.20 * text_score) if skill_score is not None else text_score)
    if score >= 80:
        category = "Great Match"
    elif score >= 60:
        category = "Good Match"
    elif score >= 35:
        category = "Average Match"
    else:
        category = "Low Match"
    return {"score": score, "category": category, "matched_skills": matched,
            "missing_skills": missing, "resume_skills": sorted(a_skills),
            "skill_score": round(skill_score) if skill_score is not None else None,
            "text_score": round(text_score)}


def calculate_match(resume_text: str, job_description: str) -> dict:
    resume_text = (resume_text or "").strip()
    job_description = (job_description or "").strip()
    if not resume_text or not job_description:
        raise ValueError("Resume text and job description are both required.")
    return _score_pair(resume_text, job_description)


def _job_search_links(title: str, location: str, experience: str) -> dict:
    """Build external job-portal searches using the user's selected city and experience."""
    exp_label = "fresher entry level" if experience == "Fresher" else ("5+ years experience" if experience == "5+" else f"{experience} years experience")
    search_terms = f"{title} {exp_label} jobs"
    query = quote_plus(search_terms)
    location_query = quote_plus(location)
    title_slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    location_slug = re.sub(r"[^a-z0-9]+", "-", location.lower()).strip("-")
    return {
        "linkedin": f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(search_terms)}&location={location_query}",
        "naukri": f"https://www.naukri.com/{title_slug}-jobs-in-{location_slug}?experience={quote_plus(experience)}",
        "indeed": f"https://in.indeed.com/jobs?q={query}&l={location_query}",
        "foundit": f"https://www.foundit.in/srp/results?query={query}&locations={location_query}"
    }


def recommend_jobs(resume_text: str, location: str, experience: str, limit: int = 6) -> list[dict]:
    """Rank sample job roles against resume skills; links open live portal searches."""
    csv_path = BASE_DIR / "jobs.csv"
    jobs = []
    if not csv_path.exists():
        return jobs
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            title = row.get("title", "General role").strip()
            description = row.get("description", "").strip()
            requirements = (row.get("skills", "") + " " + description).strip()
            result = _score_pair(resume_text, requirements)
            jobs.append({"title": title, "description": description, "score": result["score"],
                         "matched_skills": result["matched_skills"][:8],
                         "missing_skills": result["missing_skills"][:10],
                         "skill_score": result["skill_score"], "text_score": result["text_score"],
                         "apply_links": _job_search_links(title, location, experience), "location": location, "experience": experience})
    return sorted(jobs, key=lambda job: job["score"], reverse=True)[:limit]
