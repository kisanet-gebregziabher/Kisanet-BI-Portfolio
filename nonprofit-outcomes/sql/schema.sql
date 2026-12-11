-- Nonprofit program outcomes + fundraising reporting model (SQLite)

CREATE TABLE dim_program (
    program_id      TEXT PRIMARY KEY,
    program_name    TEXT NOT NULL,
    service_area    TEXT NOT NULL,
    target_outcome  TEXT NOT NULL
);

CREATE TABLE dim_participant (
    participant_id   TEXT PRIMARY KEY,
    age_group        TEXT,
    borough          TEXT,
    referral_source  TEXT
);

CREATE TABLE fact_enrollment (
    enrollment_id     TEXT PRIMARY KEY,
    participant_id    TEXT NOT NULL REFERENCES dim_participant(participant_id),
    program_id        TEXT NOT NULL REFERENCES dim_program(program_id),
    enroll_date       TEXT NOT NULL,
    exit_date         TEXT,               -- NULL while active
    exit_status       TEXT NOT NULL,      -- Completed | Dropped | Active
    outcome_achieved  INTEGER             -- 1/0, NULL while active
);

-- monthly attendance roll-up per enrollment
CREATE TABLE fact_session (
    enrollment_id       TEXT NOT NULL REFERENCES fact_enrollment(enrollment_id),
    month               TEXT NOT NULL,
    sessions_scheduled  INTEGER NOT NULL,
    sessions_attended   INTEGER NOT NULL,
    PRIMARY KEY (enrollment_id, month)
);

CREATE TABLE fact_program_cost (
    program_id   TEXT NOT NULL REFERENCES dim_program(program_id),
    fiscal_year  INTEGER NOT NULL,         -- FY runs July-June; FY2025 = Jul 2024 - Jun 2025
    cost         REAL NOT NULL,
    PRIMARY KEY (program_id, fiscal_year)
);

CREATE TABLE dim_donor (
    donor_id    TEXT PRIMARY KEY,
    donor_type  TEXT NOT NULL              -- Individual | Foundation | Corporate
);

CREATE TABLE fact_gift (
    gift_id      TEXT PRIMARY KEY,
    donor_id     TEXT NOT NULL REFERENCES dim_donor(donor_id),
    gift_date    TEXT NOT NULL,
    amount       REAL NOT NULL,
    designation  TEXT NOT NULL             -- General or a program_id
);

-- enrollment with fiscal year of exit and attendance rate
CREATE VIEW v_enrollment AS
SELECT e.*,
       p.program_name,
       pt.referral_source,
       CASE WHEN e.exit_date IS NULL THEN NULL
            WHEN CAST(substr(e.exit_date, 6, 2) AS INTEGER) >= 7
            THEN CAST(substr(e.exit_date, 1, 4) AS INTEGER) + 1
            ELSE CAST(substr(e.exit_date, 1, 4) AS INTEGER) END        AS exit_fy,
       julianday(COALESCE(e.exit_date, '2026-06-30')) - julianday(e.enroll_date) AS days_enrolled,
       (SELECT 1.0 * SUM(sessions_attended) / SUM(sessions_scheduled)
          FROM fact_session s WHERE s.enrollment_id = e.enrollment_id) AS attendance_rate
FROM fact_enrollment e
JOIN dim_program     p  USING (program_id)
JOIN dim_participant pt USING (participant_id);

CREATE VIEW v_gift AS
SELECT g.*, d.donor_type,
       CASE WHEN CAST(substr(gift_date, 6, 2) AS INTEGER) >= 7
            THEN CAST(substr(gift_date, 1, 4) AS INTEGER) + 1
            ELSE CAST(substr(gift_date, 1, 4) AS INTEGER) END AS fiscal_year
FROM fact_gift g JOIN dim_donor d USING (donor_id);
