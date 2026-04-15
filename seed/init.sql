-- =============================================================
-- Seed script: Creates a separate "client_data" database
-- with a sample table to simulate daily uploads.
--
-- This runs automatically on first `docker compose up`.
-- =============================================================

-- Create the "client" data warehouse (separate from Metabase's app DB)
CREATE DATABASE client_data;

-- Connect to it
\c client_data

-- Create a sample table that mimics daily data uploads
CREATE TABLE daily_uploads (
    id          SERIAL PRIMARY KEY,
    report_name VARCHAR(100) NOT NULL,
    uploaded_by VARCHAR(100) NOT NULL,
    upload_date DATE         NOT NULL DEFAULT CURRENT_DATE,
    row_count   INTEGER      NOT NULL,
    created_at  TIMESTAMP    NOT NULL DEFAULT NOW()
);

-- Insert some historical data (past 5 days, excluding today)
-- This way, when you first test the bot, it will correctly detect
-- that TODAY's data is missing and fire the Slack warning.
INSERT INTO daily_uploads (report_name, uploaded_by, upload_date, row_count) VALUES
    ('Sales Report',     'alice@example.com', CURRENT_DATE - INTERVAL '5 days', 1200),
    ('Inventory Report', 'bob@example.com',   CURRENT_DATE - INTERVAL '5 days',  800),
    ('Sales Report',     'alice@example.com', CURRENT_DATE - INTERVAL '4 days', 1150),
    ('Inventory Report', 'bob@example.com',   CURRENT_DATE - INTERVAL '4 days',  820),
    ('Sales Report',     'alice@example.com', CURRENT_DATE - INTERVAL '3 days', 1300),
    ('Inventory Report', 'bob@example.com',   CURRENT_DATE - INTERVAL '3 days',  790),
    ('Sales Report',     'alice@example.com', CURRENT_DATE - INTERVAL '2 days', 1250),
    ('Inventory Report', 'bob@example.com',   CURRENT_DATE - INTERVAL '2 days',  810),
    ('Sales Report',     'alice@example.com', CURRENT_DATE - INTERVAL '1 day',  1180),
    ('Inventory Report', 'bob@example.com',   CURRENT_DATE - INTERVAL '1 day',   830);

-- Verify the seed data
DO $$
BEGIN
    RAISE NOTICE '✅ Seed data loaded. Rows in daily_uploads: %',
        (SELECT COUNT(*) FROM daily_uploads);
    RAISE NOTICE '📅 Date range: % to %',
        (SELECT MIN(upload_date) FROM daily_uploads),
        (SELECT MAX(upload_date) FROM daily_uploads);
    RAISE NOTICE '⚠️  No data for today (%) — bot should detect this!',
        CURRENT_DATE;
END $$;
