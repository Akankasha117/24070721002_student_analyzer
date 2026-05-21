-- ============================================================
--  Student Performance Analyzer (SPA) — Setup SQL
--  PRN_setup.sql
-- ============================================================

-- ──────────────────────────────────────────────
--  1. DATABASE
-- ──────────────────────────────────────────────

DROP DATABASE IF EXISTS spa_db;
CREATE DATABASE spa_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE spa_db;

-- ──────────────────────────────────────────────
--  2. TABLES
-- ──────────────────────────────────────────────

-- Users table
-- username uses a case-insensitive collation so login matching
-- is handled at the database level, not just in application code.
CREATE TABLE users (
    id               INT            AUTO_INCREMENT PRIMARY KEY,
    username         VARCHAR(50)    NOT NULL UNIQUE
                         COLLATE utf8mb4_unicode_ci,
    password_hash    VARCHAR(64)    NOT NULL,           -- SHA-256 hex digest
    role             ENUM('admin','faculty','student')
                         NOT NULL DEFAULT 'student',
    is_active        TINYINT(1)     NOT NULL DEFAULT 1,
    created_at       DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    security_question      VARCHAR(255) DEFAULT NULL,
    security_answer_hash   VARCHAR(64)  DEFAULT NULL,
    CONSTRAINT chk_role CHECK (role IN ('admin','faculty','student'))
);

-- Students table
-- user_id links a student record back to a login account (nullable
-- so faculty/admin added students don't require a login).
CREATE TABLE students (
    id           INT            AUTO_INCREMENT PRIMARY KEY,
    name         VARCHAR(100)   NOT NULL,
    department   VARCHAR(100)   NOT NULL
                     COLLATE utf8mb4_unicode_ci,
    marks        DECIMAL(5,2)   NOT NULL,
    user_id      INT            DEFAULT NULL,
    enrolled_at  DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_marks   CHECK (marks BETWEEN 0 AND 100),
    CONSTRAINT fk_students_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
);

-- Audit log table
-- Every INSERT / UPDATE / DELETE and login event is recorded here.
CREATE TABLE audit_log (
    id        INT           AUTO_INCREMENT PRIMARY KEY,
    user_id   INT           DEFAULT NULL,
    action    VARCHAR(100)  NOT NULL,
    details   TEXT,
    timestamp DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
);

-- ──────────────────────────────────────────────
--  3. VIEWS
-- ──────────────────────────────────────────────

-- View: active_students
-- Shows only currently enrolled students alongside their login username.
-- Used for quick listing without exposing password hashes.
CREATE OR REPLACE VIEW active_students AS
SELECT
    s.id,
    s.name,
    s.department,
    s.marks,
    u.username,
    s.enrolled_at
FROM students s
LEFT JOIN users u ON s.user_id = u.id;

-- View: department_summary
-- Aggregated per-department statistics.
-- Avoids repeating GROUP BY logic across multiple queries.
CREATE OR REPLACE VIEW department_summary AS
SELECT
    department,
    COUNT(*)               AS total_students,
    ROUND(AVG(marks), 2)   AS avg_marks,
    MAX(marks)             AS highest_marks,
    MIN(marks)             AS lowest_marks
FROM students
GROUP BY department
ORDER BY avg_marks DESC;

-- View: grade_distribution
-- Counts students in each grade band using CASE expressions.
-- Matches the dashboard grade display in the application.
CREATE OR REPLACE VIEW grade_distribution AS
SELECT
    SUM(CASE WHEN marks = 100              THEN 1 ELSE 0 END) AS O_grade,
    SUM(CASE WHEN marks >= 90 AND marks < 100 THEN 1 ELSE 0 END) AS A_plus,
    SUM(CASE WHEN marks >= 75 AND marks < 90  THEN 1 ELSE 0 END) AS A_grade,
    SUM(CASE WHEN marks >= 60 AND marks < 75  THEN 1 ELSE 0 END) AS B_plus,
    SUM(CASE WHEN marks >= 50 AND marks < 60  THEN 1 ELSE 0 END) AS B_grade,
    SUM(CASE WHEN marks >= 40 AND marks < 50  THEN 1 ELSE 0 END) AS C_grade,
    SUM(CASE WHEN marks < 40               THEN 1 ELSE 0 END) AS F_grade
FROM students;

-- View: high_performers
-- Students whose marks exceed the overall average.
-- Mirrors the export_high_performers() function logic.
CREATE OR REPLACE VIEW high_performers AS
SELECT
    s.id,
    s.name,
    s.department,
    s.marks,
    s.enrolled_at
FROM students s
WHERE s.marks > (SELECT AVG(marks) FROM students)
ORDER BY s.marks DESC;

-- View: top_3_performers
-- The three highest-scoring students overall.
CREATE OR REPLACE VIEW top_3_performers AS
SELECT id, name, department, marks
FROM students
ORDER BY marks DESC
LIMIT 3;

-- View: audit_log_view
-- Joins audit_log with users so usernames are shown instead of raw IDs.
CREATE OR REPLACE VIEW audit_log_view AS
SELECT
    al.id,
    COALESCE(u.username, 'system') AS username,
    al.action,
    al.details,
    al.timestamp
FROM audit_log al
LEFT JOIN users u ON al.user_id = u.id
ORDER BY al.timestamp DESC;

-- ──────────────────────────────────────────────
--  4. MYSQL APPLICATION USERS & GRANTS
-- ──────────────────────────────────────────────

-- Drop existing application users if they exist (safe re-run)
DROP USER IF EXISTS 'spa_admin'@'localhost';
DROP USER IF EXISTS 'spa_faculty'@'localhost';
DROP USER IF EXISTS 'spa_student'@'localhost';

-- Create application users (change passwords before production use)
CREATE USER 'spa_admin'@'localhost'   IDENTIFIED BY 'Admin@SPA123';
CREATE USER 'spa_faculty'@'localhost' IDENTIFIED BY 'Faculty@SPA123';
CREATE USER 'spa_student'@'localhost' IDENTIFIED BY 'Student@SPA123';

-- spa_admin: full control over the entire database
GRANT ALL PRIVILEGES ON spa_db.* TO 'spa_admin'@'localhost';

-- spa_faculty: can read/insert/update students; read-only on users and audit log
GRANT SELECT, INSERT, UPDATE ON spa_db.students   TO 'spa_faculty'@'localhost';
GRANT SELECT                  ON spa_db.users      TO 'spa_faculty'@'localhost';
GRANT SELECT                  ON spa_db.audit_log  TO 'spa_faculty'@'localhost';

-- spa_student: read-only on their own table; cannot touch users or audit log
GRANT SELECT ON spa_db.students TO 'spa_student'@'localhost';

FLUSH PRIVILEGES;

-- ──────────────────────────────────────────────
--  5. SAMPLE DATA
-- ──────────────────────────────────────────────

-- Default admin account  (password: Admin@123)
-- SHA-256 of 'Admin@123' = 6ca13d52ca70c883e0f0bb101e425a89e8624de51db2d2392593af6a84118090
INSERT INTO users (username, password_hash, role, is_active, created_at) VALUES
('admin',   '6ca13d52ca70c883e0f0bb101e425a89e8624de51db2d2392593af6a84118090', 'admin',   1, NOW()),
('faculty1','6ca13d52ca70c883e0f0bb101e425a89e8624de51db2d2392593af6a84118090', 'faculty', 1, NOW()),
('student1','6ca13d52ca70c883e0f0bb101e425a89e8624de51db2d2392593af6a84118090', 'student', 1, NOW()),
('student2','6ca13d52ca70c883e0f0bb101e425a89e8624de51db2d2392593af6a84118090', 'student', 1, NOW());

-- Sample students (student1 and student2 linked to user accounts)
INSERT INTO students (name, department, marks, user_id, enrolled_at) VALUES
('Aakash Mehta',    'CSE', 92.0, 3, NOW()),
('Bhavna Rao',      'CSE', 78.5, 4, NOW()),
('Chetan Kumar',    'ECE', 85.0, NULL, NOW()),
('Divya Sharma',    'ECE', 55.0, NULL, NOW()),
('Esha Nair',       'IT',  63.0, NULL, NOW()),
('Farhan Sheikh',   'IT',  91.5, NULL, NOW()),
('Geetha Lakshmi',  'CST', 44.0, NULL, NOW()),
('Harish Pillai',   'CST', 72.0, NULL, NOW()),
('Isha Verma',      'CSE', 38.0, NULL, NOW()),
('Jatin Bansal',    'ECE', 99.0, NULL, NOW());
