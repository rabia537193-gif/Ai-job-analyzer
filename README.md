# AI Job Description (JD) Analyzer

A full-stack web application built with **Python**, **FastAPI**, the **Groq LLM API**, `python-dotenv`, and a clean **HTML/CSS/JavaScript** frontend. It transforms pasted job descriptions into structured, recruiter-grade insights without fabricating facts not present in the input.

---

## Features

- **Structured JD Breakdown**:
  - Role summary, inferred/stated role title, seniority level, and employment details (remote/location/compensation if stated)
  - Required technical skills & soft skills
  - Nice-to-have / preferred qualifications
  - Key responsibilities & deliverables
  - Potential red flags & vague requirements (with `low` / `medium` / `high` severity tags)
  - ATS keyword optimization tips
- **Optional Candidate Match Analysis**:
  - Paste a resume or skills summary (plus optional target role & experience level) to receive a `0–100` match score, matching skills, skill gaps, and truthful tailoring recommendations.
- **Session Analysis History**:
  - Automatically stores analyses per browser session so you can click to reload any prior result or clear the session history.
- **Quick-Test Sample JDs & Export**:
  - One-click sample job descriptions (plus matching sample resumes), copyable Markdown summary, and `.md` / `.json` export.
- **Robust Validation & Error Handling**:
  - Returns clean HTTP `400` responses for empty/too-short JDs, `503` when `GROQ_API_KEY` is missing, and safe `429` / `502` / `504` responses for upstream rate limits, auth failures, or timeouts without exposing secrets or stack traces.

---

## Project Structure

```text
job description analyzer/
├── app/
│   ├── __init__.py
│   ├── config.py                # python-dotenv environment configuration
│   ├── main.py                  # FastAPI entry point, exception handlers, static serving
│   ├── prompts.py               # Technical recruiter system prompt & prompt builder
│   ├── schemas.py               # Pydantic request/response & history schemas
│   ├── routes/
│   │   ├── __init__.py
│   │   └── analyzer.py          # /api/analyze, /api/history, /api/samples, /api/health
│   └── services/
│       ├── __init__.py
│       ├── groq_service.py      # Groq API client, JSON extraction, error mapping
│       └── history_service.py   # Thread-safe session-scoped history store
├── static/
│   ├── index.html               # Web UI
│   ├── styles.css               # Responsive styling
│   └── app.js                   # Frontend state, API calls, export, history UI
├── tests/
│   ├── __init__.py
│   └── test_analyzer.py         # Pytest unit & API integration tests (mocked Groq)
├── .env.example                 # Environment variable template
├── .gitignore                   # Excludes .env, __pycache__, .venv, etc.
├── requirements.txt             # Python dependencies
└── README.md
```

---

## Local Setup & Running

### 1. Create and Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` and add your Groq API key (get one from [console.groq.com/keys](https://console.groq.com/keys)):

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Edit `.env`:
```env
GROQ_API_KEY=gsk_your_actual_key_here
GROQ_MODEL=llama-3.3-70b-versatile
```

### 4. Start the Application

```bash
uvicorn app.main:app --reload
```

Open your browser at: **http://127.0.0.1:8000**

Interactive API docs are also available at **http://127.0.0.1:8000/docs**.

---

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/` | Serves the frontend web application |
| `GET` | `/api/health` | Returns server status and whether `GROQ_API_KEY` is configured |
| `GET` | `/api/samples` | Returns built-in sample job descriptions and sample resumes |
| `POST` | `/api/analyze` | Analyzes a JD (and optional resume/target role/experience level) |
| `GET` | `/api/history` | Lists analyses saved in the current session |
| `GET` | `/api/history/{analysis_id}` | Fetches a specific saved analysis in the current session |
| `DELETE` | `/api/history` | Clears all saved analyses for the current session |

---

## Running Automated Tests

Run the pytest suite (uses FastAPI `TestClient` and mocked Groq responses, so it works even without a live API key):

```bash
pytest -v
```

---

## Testing Each Feature Manually

1. **Service Health Indicator**:
   - Start the server without a real `GROQ_API_KEY` in `.env` — the header badge displays `API Key Not Set (.env)`.
   - Add a valid `GROQ_API_KEY` and reload — the badge turns green (`Ready (llama-3.3-70b-versatile)`).
2. **Validation & Error Handling**:
   - Click **Analyze Job Description** with an empty box or < 50 characters — an inline error banner explains the validation requirement (HTTP `400`).
   - Submitting without a configured `GROQ_API_KEY` returns a friendly `503` banner without exposing secrets.
3. **JD Analysis (No Resume)**:
   - Click **Sample: Senior Backend Engineer (Python/FastAPI)** and submit.
   - Verify structured cards appear for Role Overview, Required Technical & Soft Skills, Nice-to-Have Qualifications, Key Responsibilities, ATS Keyword Tips, and Red Flags.
4. **Resume Match Score & Skill Gaps**:
   - Click **Fill matching sample resume** (or paste your own resume/skills) and click **Analyze Job Description**.
   - Verify the **Resume Match & Gap Analysis** card displays a `0–100` score bar, matching skills, skill gaps, and tailoring tips.
5. **Red Flag Detection**:
   - Click **Sample: Full-Stack Generalist (Spot the Red Flags)** and analyze to inspect severity-tagged red flags (`high`/`medium`/`low`).
6. **Copy, Export & Reset**:
   - Use **Copy Summary**, **Export .md**, and **Export .json** in the results toolbar.
   - Click **Reset Form** to clear the inputs and active results.
7. **Session History**:
   - Run 2+ analyses, click an earlier item in the **Session History** panel to restore its inputs and breakdown, and click **Clear** to reset session history.
