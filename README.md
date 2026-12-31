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
