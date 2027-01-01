# ContractorFlow — Brevo SMTP + Email OTP release

This release updates the existing FastAPI/Jinja ContractorFlow application to use configurable SMTP transport, with Brevo as the recommended provider. It preserves the existing PostgreSQL schema and application features. OTP columns are added with non-destructive `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` statements.

## Railway deployment

Upload the contents of this folder to the repository root and deploy with the included Dockerfile. Keep Railway Root Directory blank. Attach your existing PostgreSQL service and configure the following variables on the **ContractorFlow application service** (not on the PostgreSQL service):

```env
DATABASE_URL=${{Postgres.DATABASE_URL}}
APP_NAME=ContractorFlow
APP_ENV=production
PUBLIC_BASE_URL=https://YOUR-RAILWAY-PUBLIC-DOMAIN
SECRET_KEY=GENERATE_A_NEW_LONG_RANDOM_SECRET

EMAIL_PROVIDER=brevo
SMTP_HOST=smtp-relay.brevo.com
SMTP_PORT=587
SMTP_USER=YOUR_BREVO_SMTP_LOGIN
SMTP_PASSWORD=YOUR_NEW_BREVO_SMTP_KEY
SMTP_FROM=roy.jamshaid@gmail.com
SMTP_FROM_NAME=ContractorFlow
EMAIL_FROM=ContractorFlow <roy.jamshaid@gmail.com>
SMTP_USE_SSL=false
SMTP_USE_TLS=true

EMAIL_VERIFICATION_ENABLED=true
OTP_LENGTH=6
OTP_EXPIRE_MINUTES=10
OTP_RESEND_COOLDOWN_SECONDS=60
OTP_MAX_ATTEMPTS=5
OTP_MAX_RESENDS_PER_HOUR=5
```

Replace `Postgres` in the Railway variable reference if your PostgreSQL service has a different name. Replace the SMTP login with the exact login shown in your Brevo SMTP settings. Enter a newly generated, active Brevo SMTP key in Railway Variables; never commit it to Git or put it in this ZIP. The sender address must be added and verified in Brevo. If you use `roy.jamshaid@gmail.com`, verify that exact address as a sender in Brevo first.

`SMTP_USE_SSL=false` and `SMTP_USE_TLS=true` are the correct combination for port 587 with STARTTLS. Do not use Gmail's old App Password as `SMTP_PASSWORD`. Remove obsolete Gmail-specific variables such as `GMAIL_USER` and `GMAIL_APP_PASSWORD`.

## Email verification behavior

- Registration creates a pending, unverified user.
- A six-digit code is emailed using the configured SMTP provider.
- Codes are stored as Argon2 hashes, expire after the configured period, and are limited by the attempt and resend controls.
- Only a successfully verified user can log in.
- The app does not return OTP codes in API responses or log OTPs/SMTP passwords.

The OTP routes are `POST /register`, `GET/POST /verify-email`, `POST /resend-verification`, plus JSON routes under `/api/v1/auth/`.

## Important security actions

Any SMTP key, Gmail App Password, or application secret pasted into a chat or source repository should be considered exposed and revoked/rotated. Store replacement credentials only in Railway Variables. The application cannot verify sender ownership itself; Brevo must show the sender as verified.

## Health checks

- `/health` — application health
- `/ready` — database readiness

Railway injects `PORT`; the Dockerfile binds to it. Uploaded files in the container are ephemeral unless a Railway Volume is mounted and `UPLOAD_DIR` points to it.

## Optional: start with a completely empty ContractorFlow database

**Destructive operation:** this deletes all rows and recreates the ContractorFlow tables (companies, users, projects, tasks, daily_reports, change_orders, invoices, payments, and expenses). It permanently removes existing users, companies, projects, invoices, payments, and all other app data. Back up the Railway PostgreSQL database first. This reset is never run automatically at startup or during deployment.

1. Deploy the application normally and confirm `DATABASE_URL` points to the intended Railway PostgreSQL service.
2. Open a Railway shell for the ContractorFlow application service (not the PostgreSQL service).
3. Run:

   ```bash
   CONFIRM_DATABASE_RESET=DELETE_ALL_CONTRACTORFLOW_DATA python reset_database.py
   ```

4. When prompted, type exactly `DELETE ALL CONTRACTORFLOW DATA`.
5. Register the first company owner again through the app.

The script only drops tables declared in the app's SQLAlchemy metadata. It does not drop unrelated tables in the PostgreSQL database. Do not run this command against a database containing data you need.
