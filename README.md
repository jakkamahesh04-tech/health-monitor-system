# Health Monitoring System
**Data Analytics on Patient Vitals | Flask + PostgreSQL + pgAdmin**

---

## Project Structure
```
health_monitor/
├── backend/
│   ├── app.py              ← Flask backend (all API routes)
│   └── requirements.txt
├── frontend/
│   ├── templates/
│   │   ├── login.html
│   │   ├── dashboard.html
│   │   ├── patients.html
│   │   ├── patient_detail.html
│   │   └── alerts.html
│   └── static/
│       └── css/main.css
└── db/
    └── schema.sql          ← Run this in pgAdmin first
```

---

## Step 1 — Setup PostgreSQL

### Option A: Automatic setup (recommended)

```bash
cd backend
python -m pip install -r requirements.txt
python init_db.py
```

This creates database `health_monitor` (if missing) and runs `db/schema.sql`.

### Option B: Setup in pgAdmin

1. Open **pgAdmin** → right-click **Databases** → **Create Database** → name it `health_monitor`
2. Right-click `health_monitor` → **Query Tool**
3. Open `db/schema.sql`, paste entire contents → click **▶ Run**
4. This creates all tables, indexes, views, and sample data

---

## Step 2 — Configure Database

Edit `backend/app.py` line ~15:
```python
DB = dict(
    host="localhost",
    port=5432,
    dbname="health_monitor",
    user="postgres",       # your pgAdmin username
    password="postgres",   # your pgAdmin password
)
```

Or set environment variables:
```bash
set DB_USER=postgres
set DB_PASS=yourpassword
```

---

## Step 3 — Run Backend

```bash
cd backend
pip install -r requirements.txt
python app.py
```

App runs at: **http://localhost:5000**

---

## One-Command Health Check

```bash
cd backend
python check_all.py
```

This validates:
- PostgreSQL connectivity and core tables
- Backend route/API health
- Frontend page-route integration via Flask render routes

---

## Default Login Credentials

| Role   | Username   | Password  |
|--------|------------|-----------|
| Admin  | admin      | admin123  |
| Doctor | dr_sharma  | doctor123 |

---

## Features

### Dashboard
- Live stats: total patients, unread/critical alerts, readings per hour
- Live vitals table with color-coded status (green/yellow/red)
- Recent alerts panel
- Multi-patient vitals trend chart

### Patients
- Full patient list with live vitals inline
- Search by name or code
- Add new patients via modal form
- Click any row → patient detail page

### Patient Detail
- Patient info card
- Latest vitals with color indicators
- **Chart tab** — 6/12/24hr trend chart (HR, BP, Sugar, SpO₂)
- **Log tab** — paginated readings history
- **Add Reading tab** — manual entry + Simulate button
- **Alerts tab** — patient-specific alerts, mark as read

### Alerts
- Filter by severity (critical/warning/info)
- Filter unread only
- Mark individual or all as read
- Auto-refreshes every 15 seconds

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/login | Login |
| POST | /api/logout | Logout |
| GET | /api/dashboard/stats | Summary counts |
| GET | /api/dashboard/latest_vitals | Latest reading per patient |
| GET | /api/patients | All patients with latest vitals |
| POST | /api/patients | Add patient |
| GET | /api/patients/:id | Patient detail |
| PUT | /api/patients/:id | Update patient |
| GET | /api/vitals/:pid | Patient vitals history |
| POST | /api/vitals/:pid | Add manual reading |
| POST | /api/vitals/:pid/simulate | Generate random reading |
| GET | /api/alerts | All alerts (filterable) |
| PATCH | /api/alerts/:id/read | Mark alert read |
| PATCH | /api/alerts/read_all | Mark all read |
| GET | /api/users | List users (admin only) |
| POST | /api/users | Create user (admin only) |

---

## Alert Thresholds

| Vital | Low | High |
|-------|-----|------|
| Heart Rate | 50 BPM | 120 BPM |
| Systolic BP | 90 mmHg | 140 mmHg |
| Diastolic BP | 60 mmHg | 90 mmHg |
| Blood Sugar | 70 mg/dL | 180 mg/dL |
| SpO₂ | 94% | 100% |
| Temperature | 35°C | 38°C |

Readings 15% beyond thresholds are marked **critical**; within threshold = **warning**.

---

## Tech Stack
- **Backend:** Python 3, Flask 3, psycopg2
- **Database:** PostgreSQL (via pgAdmin)
- **Frontend:** HTML5, CSS3, Vanilla JS, Chart.js
- **Auth:** bcrypt password hashing, Flask sessions
