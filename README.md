# VERIJOB AI — AI-Powered Fake Job Detection & Recruitment Intelligence Platform

**Tagline:** *Verify Before You Apply.*

VERIJOB AI is a full-stack cybersecurity and recruitment intelligence SaaS platform built with Python, Flask, SQLAlchemy, MySQL, Scikit-learn, EasyOCR, and Chart.js. It protects students, fresh graduates, and job seekers against registration fee traps, refundable laptop deposit scams, fake offer letters, messaging-only HR impersonation, and phishing recruitment links.

---

## 1. Key Capabilities

- **Multi-Modal AI Job Scanner** (`/scanner`):
  - **Text Analysis (`/analyze-job`)**: Evaluates title, company, compensation, recruiter contact, optional link, and complete description via a trained **TF-IDF (1-2 gram) + Logistic Regression** classifier paired with 12 domain-expert red-flag detectors (including a transparent rule-based baseline fallback if the ML artifact is absent).
  - **Image OCR Analysis (`/analyze-image`)**: Extracts advertisement text from PNG/JPG/WEBP screenshots securely using **EasyOCR** + **OpenCV/Pillow** preprocessing, populating editable fields before AI scoring.
  - **SSRF-Safe URL Inspection (`/analyze-url`)**: Validates URL format, resolves public DNS records to reject loopback/private/link-local IPs (`127.0.0.1`, `169.254.169.254`, `192.168.x.x`), checks redirect hops manually, inspects structural indicators (shorteners, HTTP, high-risk TLDs, email domain mismatches), and safely reads plain text without running scripts.
- **Explainable 0&ndash;100 Risk Result Dashboard** (`/results/<scan_id>`):
  - Animated circular risk gauge with transparent risk bands (`0–30 Lower`, `31–60 Moderate`, `61–100 Higher`).
  - Evidence-highlighted triggers, payment/PII warnings, company directory findings, recommended safety steps, and clear statistical estimate notice.
- **Company Intelligence Module** (`/company-search`):
  - Differentiates strictly between **Verified Information**, **Unverified Information**, **Suspicious Indicators**, and **Insufficient Information**.
- **Moderated Community Reporting** (`/community-reports`, `/submit-report`):
  - Users report suspicious recruitment offers with screenshots into a `pending` moderation queue. Personal contacts are masked (`re***@domain`, `***-***-3210`) before public display.
- **Role-Based Dashboards** (`/dashboard`, `/scan-history`, `/admin/dashboard`):
  - Interactive **Chart.js** risk visualizations, personal scan history audit log, profile & password management, and full administrator console.

---

## 2. Project Structure

```text
verijob_ai/
├── app.py                   # Flask app factory, security headers, CSRF gate, error handlers
├── config.py                # MySQL / SQLAlchemy configuration, security & limits
├── requirements.txt         # Python dependencies
├── database.sql             # Complete MySQL 8.0+ DDL across 8 relational tables
├── .env.example             # Sample MySQL & secret environment variables
├── models/                  # SQLAlchemy ORM models (users, companies, job_listings, etc.)
├── routes/                  # Modular Flask blueprints (auth, analysis, dashboard, company, reports, admin)
├── ai_engine/               # NLP preprocessing, TF-IDF trainer, predictor, EasyOCR, SSRF URL analyzer, scoring
├── dataset/                 # Labeled benchmark CSV, DATASET_PROVENANCE.md, model_metrics.json
├── templates/               # Luxury midnight-navy/champagne-gold Jinja2 pages
├── static/                  # Custom SaaS CSS, Vanilla JS modules, Chart.js vendor bundle, vector graphics
├── uploads/                 # Validated UUID-renamed scan/report uploads
└── tests/                   # Automated pytest verification suite
```

---

## 3. MySQL Database Setup Instructions

1. Ensure **MySQL Server 8.0+** is running locally (`127.0.0.1:3306`).
2. Run the interactive setup wizard from `verijob_ai/`:
   ```powershell
   python setup_mysql.py
   ```
   It prompts cleanly for your MySQL credentials, saves them into `.env`, executes `database.sql` to create the `verijob_ai` schema & all 8 relational tables, and seeds initial demo data into MySQL.

   *Or configure manually:*
   - Run `mysql -u root -p < database.sql` (or execute `database.sql` inside MySQL Workbench).
   - Copy `.env.example` to `.env` inside `verijob_ai/` and fill in your `MYSQL_USER` and `MYSQL_PASSWORD`:
     ```env
     SECRET_KEY=replace-with-a-long-random-secret-key
     MYSQL_HOST=127.0.0.1
     MYSQL_PORT=3306
     MYSQL_USER=root
     MYSQL_PASSWORD=YOUR_MYSQL_PASSWORD
     MYSQL_DATABASE=verijob_ai
     VERIJOB_STRICT_MYSQL=1
     ```

> **Note:** On startup, `app.py` connects cleanly to your configured PostgreSQL/MySQL database, ensures ORM metadata aligns, and populates baseline reference Company Intelligence records without creating hardcoded user or admin login credentials. Use `/register` for student/job-seeker accounts and `python create_admin.py` (or `VERIJOB_ADMIN_EMAIL` / `VERIJOB_ADMIN_PASSWORD` env vars) to provision administrators securely.

---

## 4. Installation & Running in VS Code

1. Open the `verijob_ai` folder in **VS Code**.
2. Create and activate a Python 3.12+ virtual environment (or select the configured Python interpreter in VS Code via `Ctrl+Shift+P` -> **Python: Select Interpreter**):
   ```powershell
   cd verijob_ai
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Install Python dependencies:
   - **Core Web + ML + MySQL (matches Vercel deployment):**
     ```powershell
     pip install -r requirements.txt
     ```
   - **Full Local OCR Support (EasyOCR + PyTorch + OpenCV):**
     ```powershell
     pip install torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cpu
     pip install -r requirements-ocr.txt
     ```
     *(If `opencv-python` is already installed globally and `easyocr` conflicts on `opencv-python-headless`, run `pip install easyocr --no-deps` followed by `pip install scikit-image python-bidi Shapely pyclipper ninja imageio tifffile lazy-loader`.)*
4. Generate/refresh the ML dataset & train the classifier artifact:
   ```powershell
   python -m dataset.build_dataset
   python -m ai_engine.train_model
   ```
5. Start the application from the VS Code integrated terminal (or double-click `run_verijob_ai.bat`):
   ```powershell
   python app.py
   ```
   > **Important:** Always view the website through the running Flask server URL (`http://127.0.0.1:5000/`). Do **not** open `templates/index.html` directly via `file://` or VS Code Live Server (`:5500`), because Jinja2 templates and `/static/css/style.css` require Flask to render dynamically.
6. Open your browser to:
   - **Landing Page:** `http://127.0.0.1:5000/`
   - **AI Scanner:** `http://127.0.0.1:5000/scanner`
   - **Create Account:** `http://127.0.0.1:5000/register`
   - **Provision Administrator (Optional CLI):** `python create_admin.py`

---

## 5. Deploying to Vercel (Advanced Serverless + Supabase Setup)

- `vercel.json` routes all dynamic pages and `/static/*` (with CDN edge caching headers) cleanly through `app.py` (`@vercel/python`), while `api/index.py` also exposes `app` for WSGI compatibility and `app.py` applies `ProxyFix` reverse-proxy handling.
- `requirements.txt` excludes `torch`, `torchvision`, `easyocr`, and `opencv-python` so the serverless function bundle stays well under Vercel's 500 MB ceiling while retaining the full **Scikit-learn TF-IDF ML fraud detector**.
- `.python-version` pins Python `3.12`, and `vercel.json` + `.vercelignore` omit local caches (`uploads/`, `tests/`, `instance/`, `easyocr_models/`).
- Set the following in Vercel **Project Settings &rarr; Environment Variables** (or install the official **Supabase Marketplace Integration**, whose `POSTGRES_URL` / `POSTGRES_PRISMA_URL` / `SUPABASE_SERVICE_ROLE_KEY` variables are detected and sanitized automatically):
  - `SECRET_KEY`: strong random 64-char hex secret
  - `DATABASE_URL` (or `POSTGRES_URL`): Supabase **Transaction Pooler (`:6543`)** or **Session Pooler (`:5432`)** URI (e.g. `postgresql://postgres.<project-ref>:<DB_PASSWORD>@aws-0-eu-west-1.pooler.supabase.com:6543/postgres?sslmode=require`) — avoid IPv6-only direct `db.<ref>.supabase.co` hosts on Vercel
  - `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`
  - `VERIJOB_HTTPS=1` (auto-enabled on Vercel for secure session cookies)
- Verify the live deployment with `/health` (runtime, `db_mode`, `pooler_mode`, `ml_model_loaded`) and `/health?deep=1` (live SQL + Supabase PostgREST connectivity probe).
- If Vercel shows **"Protected Deployment"**, go to Vercel **Project Settings &rarr; Deployment Protection** to allow public access or share a bypass URL.

---

## 6. Running Automated Tests

```powershell
cd verijob_ai
pytest tests/ -v
```
