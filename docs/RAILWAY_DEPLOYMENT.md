# Railway deployment checklist

1. Push the **contents** of this archive's `contractorflow_full_web` folder to a GitHub repository.
2. Connect that repository to a Railway service. Keep the service root directory at `/` because the root Dockerfile is used.
3. Add a PostgreSQL service and use Railway's variable-reference picker to set the backend service's `DATABASE_URL` to the Postgres service's `DATABASE_URL`.
4. Add `APP_ENV=production`.
5. Add `SECRET_KEY` as a newly generated random secret. Never commit it.
6. Configure `SMTP_HOST`, `SMTP_PORT=587`, `SMTP_USER`, `SMTP_PASSWORD`, and `SMTP_FROM` with a real SMTP provider and verified sender. Registration and invitations are blocked when SMTP is not configured.
7. Deploy and confirm `/health` returns HTTP 200.
8. Confirm `/static/style.css?v=11` returns HTTP 200.
9. Test registration using a real mailbox, click the email verification link, then sign in.
10. Create test customer/project/work record/change order and test customer decision, invoice and payment flows.

Do not delete the existing Postgres service or its volume. `DATABASE_URL` is a secret; do not paste it into chat or commit it to GitHub.

## Storage warning

The current MVP writes evidence to the application `backend/uploads` directory. Railway container filesystems are not a durable shared file store. Attach a persistent volume for a pilot or implement private object storage before relying on uploaded evidence in production or across replicas.
