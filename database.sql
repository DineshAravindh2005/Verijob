-- ============================================================================
-- VERIJOB AI — Relational MySQL 8.0+ Schema
-- Tagline: Verify Before You Apply.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS verijob_ai
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE verijob_ai;

-- ----------------------------------------------------------------------------
-- 1. USERS TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(180) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('student', 'job_seeker', 'admin') NOT NULL DEFAULT 'job_seeker',
    organization_or_college VARCHAR(160) NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    reset_token_hash VARCHAR(128) NULL,
    reset_token_expires_at DATETIME NULL,
    last_login_at DATETIME NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_users_email (email),
    KEY idx_users_role (role),
    KEY idx_users_active (is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 2. COMPANIES TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS companies (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    name VARCHAR(180) NOT NULL,
    normalized_name VARCHAR(180) NOT NULL,
    official_website VARCHAR(255) NULL,
    official_domain VARCHAR(150) NULL,
    hr_contact_email VARCHAR(180) NULL,
    industry VARCHAR(120) NULL,
    headquarters VARCHAR(150) NULL,
    verification_status ENUM('verified', 'unverified', 'suspicious', 'insufficient_info')
        NOT NULL DEFAULT 'insufficient_info',
    verification_evidence TEXT NULL,
    is_demo TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_companies_normalized_name (normalized_name),
    KEY idx_companies_name (name),
    KEY idx_companies_domain (official_domain),
    KEY idx_companies_status (verification_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 3. JOB LISTINGS TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS job_listings (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NULL,
    company_id BIGINT UNSIGNED NULL,
    input_mode ENUM('text', 'image', 'url') NOT NULL DEFAULT 'text',
    job_title VARCHAR(200) NOT NULL,
    company_name_input VARCHAR(180) NULL,
    salary_text VARCHAR(150) NULL,
    recruiter_contact VARCHAR(200) NULL,
    source_url VARCHAR(500) NULL,
    image_filename VARCHAR(255) NULL,
    extracted_text LONGTEXT NULL,
    description_text LONGTEXT NOT NULL,
    is_demo TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_job_listings_user (user_id),
    KEY idx_job_listings_company (company_id),
    KEY idx_job_listings_mode (input_mode),
    KEY idx_job_listings_created (created_at),
    CONSTRAINT fk_job_listings_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_job_listings_company
        FOREIGN KEY (company_id) REFERENCES companies(id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 4. SCAN RESULTS TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS scan_results (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    job_listing_id BIGINT UNSIGNED NOT NULL,
    user_id BIGINT UNSIGNED NULL,
    company_id BIGINT UNSIGNED NULL,
    overall_risk_score TINYINT UNSIGNED NOT NULL,
    risk_level ENUM('Low', 'Medium', 'High') NOT NULL,
    ai_prediction VARCHAR(80) NOT NULL,
    ml_probability DECIMAL(5,4) NOT NULL DEFAULT 0.0000,
    model_mode VARCHAR(64) NOT NULL DEFAULT 'ml_tfidf_logreg',
    company_finding_status VARCHAR(40) NOT NULL DEFAULT 'insufficient_info',
    summary_explanation TEXT NOT NULL,
    recommended_actions_json JSON NOT NULL,
    url_analysis_json JSON NULL,
    ocr_confidence DECIMAL(5,2) NULL,
    is_demo TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_scan_results_job_listing (job_listing_id),
    KEY idx_scan_results_user (user_id),
    KEY idx_scan_results_company (company_id),
    KEY idx_scan_results_risk (risk_level, overall_risk_score),
    KEY idx_scan_results_created (created_at),
    CONSTRAINT chk_scan_risk_range CHECK (overall_risk_score <= 100),
    CONSTRAINT fk_scan_results_job
        FOREIGN KEY (job_listing_id) REFERENCES job_listings(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_scan_results_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_scan_results_company
        FOREIGN KEY (company_id) REFERENCES companies(id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 5. RISK INDICATORS TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS risk_indicators (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    scan_result_id BIGINT UNSIGNED NOT NULL,
    indicator_code VARCHAR(80) NOT NULL,
    category VARCHAR(80) NOT NULL,
    severity ENUM('low', 'medium', 'high', 'critical') NOT NULL,
    weight INT NOT NULL DEFAULT 0,
    matched_phrase VARCHAR(255) NULL,
    explanation TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_risk_indicators_scan (scan_result_id),
    KEY idx_risk_indicators_code (indicator_code),
    KEY idx_risk_indicators_severity (severity),
    CONSTRAINT fk_risk_indicators_scan
        FOREIGN KEY (scan_result_id) REFERENCES scan_results(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 6. COMMUNITY REPORTS TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS community_reports (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    reporter_user_id BIGINT UNSIGNED NULL,
    company_id BIGINT UNSIGNED NULL,
    scan_result_id BIGINT UNSIGNED NULL,
    company_name VARCHAR(180) NOT NULL,
    job_title VARCHAR(200) NOT NULL,
    recruiter_contact VARCHAR(200) NULL,
    job_url VARCHAR(500) NULL,
    description TEXT NOT NULL,
    evidence_image VARCHAR(255) NULL,
    incident_date DATE NOT NULL,
    status ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
    moderator_id BIGINT UNSIGNED NULL,
    moderator_notes TEXT NULL,
    reviewed_at DATETIME NULL,
    is_demo TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_community_reports_status (status),
    KEY idx_community_reports_company (company_id),
    KEY idx_community_reports_reporter (reporter_user_id),
    KEY idx_community_reports_created (created_at),
    CONSTRAINT fk_community_reports_reporter
        FOREIGN KEY (reporter_user_id) REFERENCES users(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_community_reports_company
        FOREIGN KEY (company_id) REFERENCES companies(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_community_reports_scan
        FOREIGN KEY (scan_result_id) REFERENCES scan_results(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_community_reports_moderator
        FOREIGN KEY (moderator_id) REFERENCES users(id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 7. SCAN HISTORY TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS scan_history (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NULL,
    scan_result_id BIGINT UNSIGNED NOT NULL,
    job_title VARCHAR(200) NOT NULL,
    company_name VARCHAR(180) NULL,
    input_mode ENUM('text', 'image', 'url') NOT NULL DEFAULT 'text',
    risk_score TINYINT UNSIGNED NOT NULL,
    risk_level ENUM('Low', 'Medium', 'High') NOT NULL,
    viewed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_scan_history_user (user_id),
    KEY idx_scan_history_scan (scan_result_id),
    KEY idx_scan_history_viewed (viewed_at),
    CONSTRAINT fk_scan_history_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_scan_history_scan_result
        FOREIGN KEY (scan_result_id) REFERENCES scan_results(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 8. ADMIN TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS admin (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    admin_level ENUM('moderator', 'super_admin') NOT NULL DEFAULT 'moderator',
    department VARCHAR(120) NOT NULL DEFAULT 'Trust & Safety',
    last_action VARCHAR(255) NULL,
    last_action_at DATETIME NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_admin_user (user_id),
    CONSTRAINT fk_admin_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
