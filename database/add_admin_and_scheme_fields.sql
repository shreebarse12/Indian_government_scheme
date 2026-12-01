USE schemesdb;

-- Run once. If the is_admin column already exists, skip this ALTER statement.
ALTER TABLE users ADD COLUMN is_admin TINYINT(1) NOT NULL DEFAULT 0;

-- The application form below also uses these optional columns.
-- Run only if they do not already exist in your schemes table.
ALTER TABLE schemes
    ADD COLUMN application_process TEXT NULL,
    ADD COLUMN application_url VARCHAR(1000) NULL;

-- Promote an existing account to administrator after registering in the app.
-- Replace the email with the account you want to administer.
-- UPDATE users SET is_admin = 1 WHERE email = 'your-admin-email@example.com';
