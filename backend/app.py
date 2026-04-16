"""
Health Monitoring System — Flask Backend
Run: python app.py
"""
import os, random, bcrypt
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, render_template, session, redirect, url_for
from flask_cors import CORS
import psycopg
from psycopg.rows import dict_row

app = Flask(__name__, template_folder="../frontend/templates",
            static_folder="../frontend/static")
app.secret_key = "HMS_SECRET_2025_CHANGE_IN_PROD"
CORS(app)

# ── DB config ─────────────────────────────────────────────────
DB = dict(
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "5432")),
    dbname=os.getenv("DB_NAME", "health_monitor"),
    user=os.getenv("DB_USER", "postgres"),
    password=os.getenv("DB_PASS", "postgres"),
)

def get_db():
    return psycopg.connect(**DB, row_factory=dict_row)

# ── Thresholds ────────────────────────────────────────────────
THRESHOLDS = {
    "heart_rate":         {"low": 50,  "high": 120},
    "systolic_bp":        {"low": 90,  "high": 140},
    "diastolic_bp":       {"low": 60,  "high": 90},
    "blood_sugar":        {"low": 70,  "high": 180},
    "oxygen_saturation":  {"low": 94,  "high": 100},
    "temperature":        {"low": 35.0, "high": 38.0},
}

def check_alerts(patient_id, vital_id, data):
    alerts = []
    mapping = {
        "heart_rate":        ("HIGH_HEART_RATE",   "LOW_HEART_RATE"),
        "systolic_bp":       ("HIGH_SYSTOLIC_BP",  "LOW_SYSTOLIC_BP"),
        "diastolic_bp":      ("HIGH_DIASTOLIC_BP", "LOW_DIASTOLIC_BP"),
        "blood_sugar":       ("HIGH_BLOOD_SUGAR",  "LOW_BLOOD_SUGAR"),
        "oxygen_saturation": ("HIGH_SPO2",         "LOW_SPO2"),
        "temperature":       ("HIGH_TEMP",         "LOW_TEMP"),
    }
    for field, (hi_type, lo_type) in mapping.items():
        val = data.get(field)
        if val is None:
            continue
        t = THRESHOLDS[field]
        if float(val) > t["high"]:
            alerts.append((patient_id, vital_id, hi_type,
                           f"{field.replace('_',' ').title()} is {val} — above safe limit ({t['high']})",
                           "critical" if float(val) > t["high"] * 1.15 else "warning"))
        elif float(val) < t["low"]:
            alerts.append((patient_id, vital_id, lo_type,
                           f"{field.replace('_',' ').title()} is {val} — below safe limit ({t['low']})",
                           "critical" if float(val) < t["low"] * 0.85 else "warning"))
    return alerts

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            is_api_request = request.path.startswith("/api/")
            if is_api_request:
                return jsonify({"error": "Unauthorized"}), 401
            return redirect(url_for("login_page"))
        return f(*args, **kwargs)
    return decorated

# ═══════════════════════════════════════════════════════════════
# PAGES
# ═══════════════════════════════════════════════════════════════

@app.route("/")
def index():
    if "user_id" not in session:
        return redirect(url_for("login_page"))
    return redirect(url_for("dashboard_page"))

@app.route("/login")
def login_page():
    return render_template("login.html")

@app.route("/dashboard")
@login_required
def dashboard_page():
    return render_template("dashboard.html", user=session)

@app.route("/patients")
@login_required
def patients_page():
    return render_template("patients.html", user=session)

@app.route("/patient/<int:pid>")
@login_required
def patient_detail_page(pid):
    return render_template("patient_detail.html", patient_id=pid, user=session)

@app.route("/alerts")
@login_required
def alerts_page():
    return render_template("alerts.html", user=session)

# ═══════════════════════════════════════════════════════════════
# AUTH API
# ═══════════════════════════════════════════════════════════════

@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip().lower()
    password = data.get("password", "").strip().encode()
    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE LOWER(username)=%s AND is_active=TRUE", (username,))
        user = cur.fetchone()
        conn.close()
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    if not user or not bcrypt.checkpw(password, user["password"].encode()):
        return jsonify({"error": "Invalid credentials"}), 401
    session["user_id"]   = user["id"]
    session["username"]  = user["username"]
    session["role"]      = user["role"]
    session["full_name"] = user["full_name"]
    return jsonify({"message": "Login successful", "role": user["role"]})

@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"message": "Logged out"})

# ═══════════════════════════════════════════════════════════════
# DASHBOARD API
# ═══════════════════════════════════════════════════════════════

@app.route("/api/dashboard/stats")
@login_required
def dashboard_stats():
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("SELECT COUNT(*) AS cnt FROM patients WHERE is_active=TRUE")
        total_patients = cur.fetchone()["cnt"]
        cur.execute("SELECT COUNT(*) AS cnt FROM alerts WHERE is_read=FALSE")
        unread_alerts = cur.fetchone()["cnt"]
        cur.execute("SELECT COUNT(*) AS cnt FROM alerts WHERE severity='critical' AND is_read=FALSE")
        critical_alerts = cur.fetchone()["cnt"]
        cur.execute("SELECT COUNT(*) AS cnt FROM vitals WHERE recorded_at > NOW() - INTERVAL '1 hour'")
        readings_1h = cur.fetchone()["cnt"]
        conn.close()
        return jsonify({
            "total_patients": total_patients,
            "unread_alerts": unread_alerts,
            "critical_alerts": critical_alerts,
            "readings_last_hour": readings_1h
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/dashboard/latest_vitals")
@login_required
def api_latest_vitals():
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("SELECT * FROM latest_vitals ORDER BY full_name")
        rows = cur.fetchall()
        conn.close()
        return jsonify([dict(r) for r in rows])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ═══════════════════════════════════════════════════════════════
# PATIENTS API
# ═══════════════════════════════════════════════════════════════

@app.route("/api/patients", methods=["GET"])
@login_required
def get_patients():
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("SELECT * FROM patient_summary ORDER BY full_name")
        rows = cur.fetchall()
        conn.close()
        return jsonify([dict(r) for r in rows])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/patients", methods=["POST"])
@login_required
def add_patient():
    d = request.json
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("""
            INSERT INTO patients (patient_code,full_name,age,gender,contact,address,medical_history,assigned_doctor)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id
        """, (d["patient_code"], d["full_name"], d.get("age"), d.get("gender"),
              d.get("contact"), d.get("address"), d.get("medical_history"),
              session["user_id"]))
        pid = cur.fetchone()["id"]
        conn.commit(); conn.close()
        return jsonify({"id": pid, "message": "Patient added"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/patients/<int:pid>", methods=["GET"])
@login_required
def get_patient(pid):
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("SELECT p.*, u.full_name AS doctor_name FROM patients p LEFT JOIN users u ON u.id=p.assigned_doctor WHERE p.id=%s", (pid,))
        row = cur.fetchone()
        conn.close()
        if not row: return jsonify({"error": "Not found"}), 404
        return jsonify(dict(row))
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/patients/<int:pid>", methods=["PUT"])
@login_required
def update_patient(pid):
    d = request.json
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("""
            UPDATE patients SET full_name=%s, age=%s, gender=%s, contact=%s,
            address=%s, medical_history=%s WHERE id=%s
        """, (d["full_name"], d.get("age"), d.get("gender"), d.get("contact"),
              d.get("address"), d.get("medical_history"), pid))
        conn.commit(); conn.close()
        return jsonify({"message": "Updated"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/patients/<int:pid>", methods=["DELETE"])
@login_required
def delete_patient(pid):
    if session.get("role") != "admin":
        return jsonify({"error": "Admin only"}), 403
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("UPDATE patients SET is_active=FALSE WHERE id=%s", (pid,))
        conn.commit(); conn.close()
        return jsonify({"message": "Deactivated"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ═══════════════════════════════════════════════════════════════
# VITALS API
# ═══════════════════════════════════════════════════════════════

@app.route("/api/vitals/<int:pid>", methods=["GET"])
@login_required
def get_vitals(pid):
    hours  = int(request.args.get("hours", 24))
    limit  = int(request.args.get("limit", 100))
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("""
            SELECT * FROM vitals
            WHERE patient_id=%s AND recorded_at > NOW() - (%s || ' hours')::INTERVAL
            ORDER BY recorded_at DESC LIMIT %s
        """, (pid, hours, limit))
        rows = cur.fetchall()
        conn.close()
        return jsonify([dict(r) for r in rows])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/vitals/<int:pid>", methods=["POST"])
@login_required
def add_vital(pid):
    d = request.json
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("""
            INSERT INTO vitals (patient_id,heart_rate,systolic_bp,diastolic_bp,
                                blood_sugar,oxygen_saturation,temperature,source)
            VALUES (%s,%s,%s,%s,%s,%s,%s,'manual') RETURNING id
        """, (pid, d.get("heart_rate"), d.get("systolic_bp"), d.get("diastolic_bp"),
              d.get("blood_sugar"), d.get("oxygen_saturation"), d.get("temperature")))
        vid = cur.fetchone()["id"]
        # Check and insert alerts
        alert_rows = check_alerts(pid, vid, d)
        for row in alert_rows:
            cur.execute("""
                INSERT INTO alerts (patient_id,vital_id,alert_type,message,severity)
                VALUES (%s,%s,%s,%s,%s)
            """, row)
        conn.commit(); conn.close()
        return jsonify({"id": vid, "alerts_generated": len(alert_rows), "message": "Vital recorded"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Simulate live data endpoint
@app.route("/api/vitals/<int:pid>/simulate", methods=["POST"])
@login_required
def simulate_vital(pid):
    """Generate a random realistic vital record (for demo)."""
    data = {
        "heart_rate":        round(random.gauss(75, 12), 1),
        "systolic_bp":       round(random.gauss(120, 15), 1),
        "diastolic_bp":      round(random.gauss(80,  10), 1),
        "blood_sugar":       round(random.gauss(110, 30), 1),
        "oxygen_saturation": round(random.gauss(97.5, 1.5), 2),
        "temperature":       round(random.gauss(36.6, 0.5), 2),
    }
    request._cached_json = (data, data)
    return add_vital(pid)

# ═══════════════════════════════════════════════════════════════
# ALERTS API
# ═══════════════════════════════════════════════════════════════

@app.route("/api/alerts", methods=["GET"])
@login_required
def get_alerts():
    unread_only = request.args.get("unread", "false").lower() == "true"
    pid = request.args.get("patient_id")
    try:
        conn = get_db(); cur = conn.cursor()
        query = """
            SELECT a.*, p.full_name AS patient_name, p.patient_code
            FROM alerts a
            JOIN patients p ON p.id = a.patient_id
            WHERE 1=1
        """
        params = []
        if unread_only: query += " AND a.is_read=FALSE"; 
        if pid: query += " AND a.patient_id=%s"; params.append(pid)
        query += " ORDER BY a.created_at DESC LIMIT 100"
        cur.execute(query, params)
        rows = cur.fetchall()
        conn.close()
        return jsonify([dict(r) for r in rows])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/alerts/<int:aid>/read", methods=["PATCH"])
@login_required
def mark_alert_read(aid):
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("UPDATE alerts SET is_read=TRUE WHERE id=%s", (aid,))
        conn.commit(); conn.close()
        return jsonify({"message": "Marked read"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/alerts/read_all", methods=["PATCH"])
@login_required
def mark_all_alerts_read():
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("UPDATE alerts SET is_read=TRUE WHERE is_read=FALSE")
        conn.commit(); conn.close()
        return jsonify({"message": "All marked read"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ═══════════════════════════════════════════════════════════════
# USERS API (admin only)
# ═══════════════════════════════════════════════════════════════

@app.route("/api/users", methods=["GET"])
@login_required
def get_users():
    if session.get("role") != "admin":
        return jsonify({"error": "Admin only"}), 403
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("SELECT id,username,email,role,full_name,created_at,is_active FROM users")
        rows = cur.fetchall()
        conn.close()
        return jsonify([dict(r) for r in rows])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/users", methods=["POST"])
@login_required
def add_user():
    if session.get("role") != "admin":
        return jsonify({"error": "Admin only"}), 403
    d = request.json
    hashed = bcrypt.hashpw(d["password"].encode(), bcrypt.gensalt()).decode()
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("""
            INSERT INTO users (username,email,password,role,full_name)
            VALUES (%s,%s,%s,%s,%s) RETURNING id
        """, (d["username"], d["email"], hashed, d.get("role","doctor"), d.get("full_name")))
        uid = cur.fetchone()["id"]
        conn.commit(); conn.close()
        return jsonify({"id": uid, "message": "User created"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True, port=5000)
