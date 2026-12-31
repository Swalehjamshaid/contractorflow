# ContractorFlow — Railway deployment fix

This package is flattened so the application files and Dockerfile are at the GitHub repository root. This avoids the common Railway Root Directory mismatch (for example, setting `/backend` when the actual path is nested).

## Deploy on Railway

1. Extract this ZIP.
2. Upload **the contents** of this folder to the root of a new GitHub repository. The repository root must contain `Dockerfile`, `app.py`, `requirements.txt`, `templates/`, and `static/`.
3. In Railway, deploy that GitHub repository. Leave **Root Directory blank** (repository root). Builder: Dockerfile.
4. Add a Railway PostgreSQL service.
5. In the app service Variables, add:

   - `DATABASE_URL` = `${{Postgres.DATABASE_URL}}` (choose your actual PostgreSQL service name in Railway's variable picker)
   - `SECRET_KEY` = a unique long random secret (at least 32 random characters)
   - `APP_ENV` = `production`
   - `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` for real verification email delivery

6. In Railway Settings → Networking, generate a public domain.
7. Redeploy. Open `https://YOUR-DOMAIN/health`; expected JSON: `{"status":"ok","service":"contractorflow"}`.
8. Open `https://YOUR-DOMAIN/ready`; expected JSON includes `"database":"connected"`.

## Important
- Do not set Root Directory to `/backend` for this flattened ZIP. Leave it blank.
- Do not set a static port such as 8080 or 8000 in Railway. The Docker command listens on Railway's injected `$PORT`.
- If Railway says no start command, make sure the Dockerfile builder is selected and the root-level `Dockerfile` is committed.
- `APP_ENV=production` requires SMTP for users to verify their email. SMTP configuration is separate from website startup.
- Uploaded files in the container filesystem are ephemeral. Attach a Railway Volume and set `UPLOAD_DIR` to its mount path if uploads must persist.
- This package addresses deployment layout, startup, port binding and path resolution. It cannot guarantee a successful live deployment without the Railway build/runtime logs and environment variables.


## Email verification and sign-in troubleshooting

Set these variables on the **contractorflow application service** (not the Postgres service):

- `SMTP_HOST=smtp.gmail.com`
- `SMTP_PORT=587`
- `SMTP_USER=your-full-gmail-address`
- `SMTP_PASSWORD=your-16-character-google-app-password` (not your normal Gmail password)
- `SMTP_FROM=your-full-gmail-address`
- `SMTP_USE_SSL=false`
- `PUBLIC_BASE_URL=https://your-public-railway-domain`
- `APP_ENV=production`
- `SECRET_KEY` = a unique random value

For Gmail, enable Google 2-Step Verification and create an App Password. Do not include spaces in the app password. If using a different email provider, use that provider's SMTP host, port and authentication settings.

After deploying, open `/resend-verification` and enter the email used for the existing unverified account. Registration saves the account before attempting email delivery; if SMTP was missing or failed, the account remains unverified and must use the resend page after SMTP is corrected.

Check Railway application logs for `SMTP delivery failed` to see the provider's actual connection/authentication error. Never share `SMTP_PASSWORD` or `SECRET_KEY` in screenshots or chat.

This update adds a resend-verification route and makes SMTP exceptions visible in logs rather than returning an unexplained HTTP 500.


## Flexible configuration (single-file product settings)

Edit `config.py` to adjust the application name, company defaults, currency, labels, Excel report options and feature switches. Core implemented modules include projects, tasks, team, daily site reports, change orders, expenses, invoices, payments and Excel reports. Optional future modules are listed as disabled switches; turning a reserved switch on does not magically implement that module, so its development is still required.

## Excel reporting

Signed-in users can download a company-scoped Excel workbook from the dashboard or `/reports/excel`. It includes an Executive Summary plus separate sheets for Projects, Tasks, Daily Reports, Change Orders, Expenses, Invoices, Payments and Team. The workbook is formatted with headers, filters, frozen panes and readable column widths. Data is restricted to the signed-in user's company.

## Railway deployment

Keep the project root as the Railway Root Directory. Build with the included Dockerfile. Connect the existing Railway PostgreSQL service using `DATABASE_URL`. Configure `SECRET_KEY`, SMTP settings and `PUBLIC_BASE_URL` as documented below. The Excel dependency is installed from requirements.txt.

### One-file customization

For normal product configuration, edit only `config.py`. Do not edit `app.py` to change the app name, currency symbol/code, module switches, report title or standard Excel export options. Database schema changes and new business logic still require code/migrations; configuration flags do not implement future modules by themselves.


## Six-digit email OTP registration (updated)

New registrations now create a pending account and send a six-digit email verification code. The user enters that code at `/verify-email`; only then is `verified` set to true and login permitted. Codes are stored as Argon2 hashes, expire after 10 minutes, allow five failed attempts, and can be resent once per 60 seconds up to five times per hour. These values are controlled in `config.py` under `AUTH`.

### Railway variables
Set these on the **ContractorFlow application service**:
- `DATABASE_URL` = Railway PostgreSQL variable reference, e.g. `${{Postgres.DATABASE_URL}}`
- `SECRET_KEY` = long unique random secret
- `APP_ENV=production`
- `PUBLIC_BASE_URL=https://YOUR-PUBLIC-DOMAIN`
- `SMTP_HOST=smtp.gmail.com`
- `SMTP_PORT=587`
- `SMTP_USER=your-full-gmail-address`
- `SMTP_PASSWORD=your-16-character-Google-App-Password`
- `SMTP_FROM=your-full-gmail-address`
- `SMTP_USE_SSL=false`

For Gmail, enable 2-Step Verification and create a Google App Password. Do not use your normal Gmail password. For port 465, set `SMTP_USE_SSL=true`; for port 587, use `false` (STARTTLS).

### OTP routes
- Web: `POST /register`, `GET/POST /verify-email`, `POST /resend-verification`
- JSON: `POST /api/v1/auth/register`, `POST /api/v1/auth/verify-email`, `POST /api/v1/auth/resend-verification`

Example JSON registration:
```json
{"full_name":"Jane Contractor","email":"jane@example.com","password":"a-long-password","company_name":"ABC Mechanical"}
```
Example verification:
```json
{"email":"jane@example.com","code":"123456"}
```
The API never returns the code. Email delivery errors are logged without logging the OTP itself.

### Database compatibility
The package adds OTP columns to the existing `users` table using additive `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` statements. It does not drop or recreate tables or existing records. Back up the database before deployment. For a multi-replica production rollout, use a controlled Alembic migration release step instead of relying on startup schema changes.

### What this ZIP is (and is not)
This is an upgrade of the uploaded FastAPI/Jinja project, not a completed implementation of every enterprise roadmap item in the larger specification. See `docs/ARCHITECTURE_AND_ROADMAP.md` for the included scope and remaining modules.
