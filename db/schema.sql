-- ============================================================
-- Health Monitoring System - PostgreSQL Schema
-- Run this in pgAdmin Query Tool
-- ============================================================

CREATE DATABASE health_monitor;
\c health_monitor;

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================
-- USERS (admin, doctors)
-- ============================================================
CREATE TABLE users (
    id          SERIAL PRIMARY KEY,
    username    VARCHAR(50)  UNIQUE NOT NULL,
    email       VARCHAR(100) UNIQUE NOT NULL,
    password    VARCHAR(255) NOT NULL,          -- bcrypt hash
    role        VARCHAR(20)  NOT NULL DEFAULT 'doctor'  CHECK (role IN ('admin','doctor')),
    full_name   VARCHAR(100),
    created_at  TIMESTAMP DEFAULT NOW(),
    is_active   BOOLEAN DEFAULT TRUE
);

-- ============================================================
-- PATIENTS
-- ============================================================
CREATE TABLE patients (
    id              SERIAL PRIMARY KEY,
    patient_code    VARCHAR(20) UNIQUE NOT NULL,
    full_name       VARCHAR(100) NOT NULL,
    age             INT,
    gender          VARCHAR(10) CHECK (gender IN ('Male','Female','Other')),
    contact         VARCHAR(20),
    address         TEXT,
    medical_history TEXT,
    assigned_doctor INT REFERENCES users(id),
    created_at      TIMESTAMP DEFAULT NOW(),
    is_active       BOOLEAN DEFAULT TRUE
);

-- ============================================================
-- VITALS
-- ============================================================
CREATE TABLE vitals (
    id                  SERIAL PRIMARY KEY,
    patient_id          INT NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    heart_rate          NUMERIC(5,1),       -- BPM
    systolic_bp         NUMERIC(5,1),       -- mmHg
    diastolic_bp        NUMERIC(5,1),       -- mmHg
    blood_sugar         NUMERIC(6,1),       -- mg/dL
    oxygen_saturation   NUMERIC(5,2),       -- %
    temperature         NUMERIC(5,2),       -- °C
    recorded_at         TIMESTAMP DEFAULT NOW(),
    source              VARCHAR(20) DEFAULT 'manual' CHECK (source IN ('manual','sensor','api'))
);

CREATE INDEX idx_vitals_patient ON vitals(patient_id);
CREATE INDEX idx_vitals_time    ON vitals(recorded_at DESC);

-- ============================================================
-- ALERTS
-- ============================================================
CREATE TABLE alerts (
    id          SERIAL PRIMARY KEY,
    patient_id  INT NOT NULL REFERENCES patients(id),
    vital_id    INT REFERENCES vitals(id),
    alert_type  VARCHAR(50),    -- e.g. 'HIGH_HEART_RATE'
    message     TEXT,
    severity    VARCHAR(10) DEFAULT 'warning' CHECK (severity IN ('info','warning','critical')),
    is_read     BOOLEAN DEFAULT FALSE,
    created_at  TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_alerts_patient ON alerts(patient_id);
CREATE INDEX idx_alerts_unread  ON alerts(is_read) WHERE is_read = FALSE;

-- ============================================================
-- SEED DATA
-- ============================================================

-- Default admin (password: admin123)
INSERT INTO users (username, email, password, role, full_name)
VALUES (
    'admin',
    'admin@healthmonitor.com',
    '$2b$12$ZeCkYCmiCKlxfvllJ3dMPekM6RKa3sehuvB.4Yi03dWI.xAAECHc2',
    'admin',
    'System Administrator'
);

-- Default doctor (password: doctor123)
INSERT INTO users (username, email, password, role, full_name)
VALUES (
    'dr_sharma',
    'dr.sharma@healthmonitor.com',
    '$2b$12$CdHnFN0LApdajeb3RtAmS.xR6RnmgS8w9qrTjlAMXkFMGSqDZr4Vy',
    'doctor',
    'Dr. Priya Sharma'
);

-- Sample patients
INSERT INTO patients (patient_code, full_name, age, gender, contact, assigned_doctor)
VALUES
  ('PAT-001', 'Ramesh Kumar',    65, 'Male',   '9876543210', 2),
  ('PAT-002', 'Sunita Devi',     52, 'Female', '9123456789', 2),
  ('PAT-003', 'Arjun Reddy',     45, 'Male',   '9988776655', 2),
  ('PAT-004', 'Lakshmi Naidu',   70, 'Female', '9765432100', 2),
  ('PAT-005', 'Venkat Rao',      58, 'Male',   '9812345678', 2);

-- Sample vitals for PAT-001 (last 24 hours, every 30 min)
INSERT INTO vitals (patient_id, heart_rate, systolic_bp, diastolic_bp, blood_sugar, oxygen_saturation, temperature, recorded_at)
SELECT
    1,
    72 + (random()*20 - 10),
    118 + (random()*30 - 5),
    78  + (random()*15 - 5),
    105 + (random()*40 - 10),
    97  + (random()*3  - 1),
    36.5 + (random()*1 - 0.5),
    NOW() - (n || ' minutes')::INTERVAL
FROM generate_series(0, 1440, 30) AS s(n);

-- Sample vitals for PAT-002
INSERT INTO vitals (patient_id, heart_rate, systolic_bp, diastolic_bp, blood_sugar, oxygen_saturation, temperature, recorded_at)
SELECT
    2,
    80 + (random()*20 - 10),
    130 + (random()*20 - 5),
    85  + (random()*10 - 5),
    140 + (random()*50 - 10),
    96  + (random()*2  - 0.5),
    36.8 + (random()*1 - 0.5),
    NOW() - (n || ' minutes')::INTERVAL
FROM generate_series(0, 1440, 30) AS s(n);

-- Sample critical alerts
INSERT INTO alerts (patient_id, alert_type, message, severity)
VALUES
  (1, 'HIGH_HEART_RATE',   'Heart rate exceeded 120 BPM', 'warning'),
  (2, 'HIGH_BLOOD_SUGAR',  'Blood sugar above 180 mg/dL — possible hyperglycemia', 'critical'),
  (3, 'LOW_OXYGEN',        'SpO₂ dropped below 94%', 'critical');

-- ============================================================
-- USEFUL VIEWS
-- ============================================================

CREATE OR REPLACE VIEW latest_vitals AS
SELECT DISTINCT ON (v.patient_id)
    p.id AS patient_id,
    p.patient_code,
    p.full_name,
    v.heart_rate,
    v.systolic_bp,
    v.diastolic_bp,
    v.blood_sugar,
    v.oxygen_saturation,
    v.temperature,
    v.recorded_at
FROM vitals v
JOIN patients p ON p.id = v.patient_id
ORDER BY v.patient_id, v.recorded_at DESC;

CREATE OR REPLACE VIEW patient_summary AS
SELECT
    p.id,
    p.patient_code,
    p.full_name,
    p.age,
    p.gender,
    lv.heart_rate,
    lv.systolic_bp,
    lv.diastolic_bp,
    lv.blood_sugar,
    lv.oxygen_saturation,
    lv.recorded_at AS last_reading,
    (SELECT COUNT(*) FROM alerts a WHERE a.patient_id = p.id AND a.is_read = FALSE) AS unread_alerts
FROM patients p
LEFT JOIN latest_vitals lv ON lv.patient_id = p.id
WHERE p.is_active = TRUE;
