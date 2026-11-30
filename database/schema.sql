CREATE DATABASE IF NOT EXISTS student_performance CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE student_performance;
CREATE TABLE IF NOT EXISTS students (
 id INT AUTO_INCREMENT PRIMARY KEY, roll_no VARCHAR(50) NOT NULL UNIQUE,
 name VARCHAR(120) NOT NULL, class_name VARCHAR(50) NOT NULL,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS users (
 id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(120) NOT NULL,
 email VARCHAR(160) NOT NULL UNIQUE, password_hash VARCHAR(255) NOT NULL,
 role ENUM('admin','teacher','student') NOT NULL,
 student_id INT NULL UNIQUE, FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS tokens (
 token_hash CHAR(64) PRIMARY KEY, user_id INT NOT NULL,
 expires_at DATETIME NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS login_attempts (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, identity_hash CHAR(64) NOT NULL,
 attempted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, INDEX(identity_hash,attempted_at)
);
CREATE TABLE IF NOT EXISTS subjects (
 id INT AUTO_INCREMENT PRIMARY KEY, code VARCHAR(30) NOT NULL UNIQUE, name VARCHAR(100) NOT NULL
);
CREATE TABLE IF NOT EXISTS assessments (
 id INT AUTO_INCREMENT PRIMARY KEY, student_id INT NOT NULL, subject_id INT NOT NULL,
 term VARCHAR(50) NOT NULL, assessment_type VARCHAR(50) NOT NULL,
 marks DECIMAL(8,2) NOT NULL, max_marks DECIMAL(8,2) NOT NULL, assessment_date DATE NOT NULL,
 UNIQUE KEY assessment_key(student_id,subject_id,term,assessment_type,assessment_date),
 FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE,
 FOREIGN KEY(subject_id) REFERENCES subjects(id) ON DELETE RESTRICT,
 CHECK(max_marks>0), CHECK(marks>=0 AND marks<=max_marks)
);
CREATE TABLE IF NOT EXISTS attendance (
 id INT AUTO_INCREMENT PRIMARY KEY, student_id INT NOT NULL, term VARCHAR(50) NOT NULL,
 attended INT NOT NULL, total INT NOT NULL, UNIQUE KEY attendance_key(student_id,term),
 FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE,
 CHECK(total>0), CHECK(attended>=0 AND attended<=total)
);
