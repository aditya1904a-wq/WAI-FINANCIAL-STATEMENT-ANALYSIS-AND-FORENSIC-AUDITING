-- ============================================================================
-- FININTEL AI - SQLite Schema
-- Financial Integrity, Credit Risk & Forensic Intelligence Platform
-- ============================================================================
-- Design notes:
--  * raw reported figures are kept separate from derived/normalised figures
--    (financial_statements.value_type) per Part 3 "accounting consistency".
--  * every numeric fact carries a source_register_id so any dashboard number
--    can be traced back to a document + page (Part 3 "data verification").
--  * audit_trail logs every write so the pipeline is reproducible and
--    AI-inserted rows are distinguishable from Python-calculated ones
--    (Part 7 "AI integrity": AI must not invent financial figures).
-- ============================================================================

PRAGMA foreign_keys = ON;

-- ----------------------------------------------------------------------------
-- 1. company_master
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS company_master (
    company_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker              TEXT NOT NULL UNIQUE,
    legal_name          TEXT NOT NULL,
    sector              TEXT,
    listed_status       TEXT CHECK (listed_status IN ('Listed','Not Listed','Unverified')) DEFAULT 'Unverified',
    validation_status   TEXT CHECK (validation_status IN ('Candidate','Validated','Rejected')) DEFAULT 'Candidate',
    validation_notes    TEXT,          -- reasons for acceptance/rejection (Part 1)
    consolidation_notes TEXT,          -- M&A, overseas ops, scope changes (Part 1)
    created_at          TEXT DEFAULT (datetime('now')),
    updated_at          TEXT DEFAULT (datetime('now'))
);

-- ----------------------------------------------------------------------------
-- 2. financial_statements  (raw + normalised line items, one row per fact)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS financial_statements (
    statement_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id           INTEGER NOT NULL REFERENCES company_master(company_id),
    financial_year       TEXT NOT NULL,                  -- e.g. 'FY2024-25'
    statement_type        TEXT NOT NULL CHECK (statement_type IN ('Income Statement','Balance Sheet','Cash Flow Statement','Forensic Disclosure')),
    metric_name           TEXT NOT NULL,                  -- e.g. 'Revenue from operations'
    reported_value         REAL,
    unit                  TEXT DEFAULT 'INR Crore',
    basis                 TEXT CHECK (basis IN ('Consolidated','Standalone')) DEFAULT 'Consolidated',
    value_type            TEXT CHECK (value_type IN ('Raw Reported','Restated','Normalised','Provisional')) DEFAULT 'Raw Reported',
    is_restated           INTEGER DEFAULT 0,               -- 1 = restated vs originally reported
    source_register_id    INTEGER REFERENCES source_register(source_id),
    verification_status   TEXT CHECK (verification_status IN ('Verified','Unverified','Unavailable')) DEFAULT 'Unverified',
    notes                 TEXT,
    created_at             TEXT DEFAULT (datetime('now')),
    UNIQUE(company_id, financial_year, statement_type, metric_name, value_type)
);

-- ----------------------------------------------------------------------------
-- 3. financial_ratios  (all computed programmatically - never hand-entered)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS financial_ratios (
    ratio_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id          INTEGER NOT NULL REFERENCES company_master(company_id),
    financial_year      TEXT NOT NULL,
    ratio_category      TEXT NOT NULL CHECK (ratio_category IN ('Liquidity','Solvency','Profitability','Efficiency','CashFlow','DuPont')),
    ratio_name          TEXT NOT NULL,
    ratio_value         REAL,
    formula_used        TEXT NOT NULL,     -- human-readable formula, e.g. 'EBIT / Average Capital Employed * 100'
    numerator_source    TEXT,              -- which financial_statements rows fed in
    denominator_source  TEXT,
    calculation_engine_version TEXT DEFAULT 'v1.0',
    computed_at         TEXT DEFAULT (datetime('now')),
    UNIQUE(company_id, financial_year, ratio_name)
);

-- ----------------------------------------------------------------------------
-- 4. forensic_indicators  (Beneish, Altman, Piotroski, Sloan, Benford, etc.)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS forensic_indicators (
    indicator_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id           INTEGER NOT NULL REFERENCES company_master(company_id),
    financial_year       TEXT NOT NULL,
    model_name            TEXT NOT NULL CHECK (model_name IN ('Beneish M-Score','Altman Z-Score','Piotroski F-Score','Sloan Accruals','Benford Law','Anomaly Detection')),
    component_name        TEXT NOT NULL,     -- e.g. 'DSRI', or 'Overall Score'
    component_value       REAL,
    interpretation         TEXT,              -- e.g. 'Strong', 'Flagged for review'
    data_completeness_pct  REAL,               -- % of required inputs that were available
    methodology_notes      TEXT,
    computed_at            TEXT DEFAULT (datetime('now')),
    UNIQUE(company_id, financial_year, model_name, component_name)
);

-- ----------------------------------------------------------------------------
-- 5. fiss_scores  (proprietary Financial Integrity & Sustainability Score)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fiss_scores (
    fiss_id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id                  INTEGER NOT NULL REFERENCES company_master(company_id),
    financial_year               TEXT NOT NULL,
    financial_resilience_score   REAL,
    cashflow_sustainability_score REAL,
    earnings_integrity_score      REAL,
    operating_quality_score       REAL,
    governance_disclosure_score   REAL,
    fiss_overall_score             REAL,
    fiss_band                      TEXT,       -- Strong / Satisfactory / Watchlist / Weak / Critical
    data_coverage_pct               REAL,       -- % of underlying metrics available
    is_provisional                  INTEGER DEFAULT 0,  -- 1 if coverage below reliability threshold
    methodology_version             TEXT DEFAULT 'v1.0',
    computed_at                      TEXT DEFAULT (datetime('now')),
    UNIQUE(company_id, financial_year)
);

-- ----------------------------------------------------------------------------
-- 6. ai_insights  (LLM / rule-based investigation alerts, Q&A, recommendations)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ai_insights (
    insight_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id              INTEGER REFERENCES company_master(company_id),
    financial_year           TEXT,
    insight_type              TEXT NOT NULL CHECK (insight_type IN ('Investigation Alert','Root Cause Analysis','Credit Recommendation','Q&A Response','Document Extraction')),
    title                      TEXT,
    severity                   TEXT CHECK (severity IN ('Low','Medium','High','Critical')),
    observed_evidence           TEXT,     -- JSON blob: facts actually observed
    related_indicators          TEXT,     -- JSON blob: ratio/model names referenced
    historical_comparison        TEXT,
    possible_explanations         TEXT,     -- JSON array
    alternative_explanations      TEXT,     -- JSON array
    evidence_still_required        TEXT,
    recommended_investigation       TEXT,
    source_references                TEXT,     -- JSON array of source_register_id
    human_verification_status         TEXT CHECK (human_verification_status IN ('Unverified','Verified','Disputed')) DEFAULT 'Unverified',
    generation_method                  TEXT CHECK (generation_method IN ('Rule-Based','LLM','Hybrid')) NOT NULL,
    prompt_log                          TEXT,     -- stores the prompt that produced this (Part 7 "AI prompt and output log")
    created_at                           TEXT DEFAULT (datetime('now'))
);

-- ----------------------------------------------------------------------------
-- 7. source_register  (every figure's provenance)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS source_register (
    source_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id            INTEGER REFERENCES company_master(company_id),
    document_type           TEXT CHECK (document_type IN ('Annual Report','NSE Filing','BSE Filing','Investor Presentation','Quarterly Result','Credit Rating Report','Company Disclosure','Screener','Moneycontrol','Other')),
    financial_year           TEXT,
    document_title             TEXT,
    document_url                 TEXT,
    pdf_page_number                INTEGER,          -- NULL if unverifiable -> must stay NULL, never fabricated
    page_number_verified            INTEGER DEFAULT 0,
    extraction_method                 TEXT CHECK (extraction_method IN ('Manual','pdfplumber','OCR','API')) DEFAULT 'Manual',
    retrieved_at                        TEXT DEFAULT (datetime('now')),
    notes                                 TEXT
);

-- ----------------------------------------------------------------------------
-- 8. audit_trail  (every write to the above tables, for reproducibility)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_trail (
    log_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    table_name      TEXT NOT NULL,
    record_id        INTEGER,
    action              TEXT CHECK (action IN ('INSERT','UPDATE','DELETE','RECALCULATE')),
    actor                TEXT CHECK (actor IN ('Python-Engine','AI-Engine','Manual-Analyst')) NOT NULL,
    details               TEXT,
    logged_at              TEXT DEFAULT (datetime('now'))
);

-- ----------------------------------------------------------------------------
-- Helpful indexes
-- ----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_fs_company_year ON financial_statements(company_id, financial_year);
CREATE INDEX IF NOT EXISTS idx_fr_company_year ON financial_ratios(company_id, financial_year);
CREATE INDEX IF NOT EXISTS idx_forensic_company_year ON forensic_indicators(company_id, financial_year);
CREATE INDEX IF NOT EXISTS idx_fiss_company_year ON fiss_scores(company_id, financial_year);
CREATE INDEX IF NOT EXISTS idx_insights_company ON ai_insights(company_id, financial_year);
