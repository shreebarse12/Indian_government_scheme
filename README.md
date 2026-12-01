# Government Scheme Finder

Flask + MySQL starter project using the existing `schemesdb` schema.

## Features
- Dashboard with total schemes, categories and ministries; clicking a metric opens scheme discovery.
- Scheme search by name/description and filters for age, annual income, gender, state and category.
- Scheme detail pages.
- User registration and login.
- Admin-only scheme list, create, edit and delete pages.

## Windows setup (VS Code + MySQL Workbench)
1. Install Python 3.10+ and MySQL Server/MySQL Workbench.
2. In VS Code terminal, from this folder:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and enter the MySQL host, user, password and database name.
4. Import `government_schemedb.sql` into MySQL Workbench if `schemesdb` is not already present. Do not re-import over an existing populated database unless you intend to replace it.
5. Run `database/add_admin_and_scheme_fields.sql` after reviewing the comments. If `application_process` or `application_url` were added earlier, omit the corresponding `ALTER TABLE schemes` statement. If `is_admin` already exists, omit that ALTER statement.
6. Register your own account in the app, then promote it in Workbench:
   ```sql
   USE schemesdb;
   UPDATE users SET is_admin = 1 WHERE email = 'your-admin-email@example.com';
   ```
   Log out and log back in so the admin role is refreshed in your session.
7. Start the app:
   ```powershell
   python app.py
   ```
8. Open http://127.0.0.1:5000 . Admin pages are available at `/admin/schemes` after admin login.

## Database notes
The original database contains `category`, `eligibility`, `ministry`, `scheme_type`, `schemes` and `state`. The app adds `users`. Scheme create/edit currently manages the scheme's main descriptive fields, ministry/category and application information. Existing eligibility records and state mappings are preserved on edit; new schemes do not automatically receive eligibility or state mapping rows.

## Important before deployment
This is an educational starter, not production-hardened software. Before public deployment add CSRF protection to every POST form, rate limiting, secure session-cookie settings, HTTPS, stronger input validation, audit logging and robust error handling. Use a non-root MySQL account with only the required permissions. Do not expose `.env` or database credentials. The eligibility filter is informational and must not be treated as an official eligibility determination.
