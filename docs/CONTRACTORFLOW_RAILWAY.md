# ContractorFlow on Railway

## What this package is
This is a ContractorFlow-branded adaptation of the uploaded ContractorFlow MIT-licensed construction-management source. It reuses ContractorFlow's existing React/Vite web client, Fastify API, PostgreSQL/PGlite database layer, migration system and construction modules. It is not a ground-up rewrite of the original ContractorFlow specification.

## Deploy
1. Push the contents of this folder to a GitHub repository.
2. Create/select a Railway project and add a PostgreSQL service.
3. Add a service from the GitHub repository. Keep the root directory at `/` so Railway uses the root `Dockerfile`.
4. Set the following variables on the application service:
   - `HOST=0.0.0.0`
   - `NODE_ENV=production`
   - `DATABASE_URL` as a Railway reference to the PostgreSQL service's `DATABASE_URL`
   - `OPENBUILD_ALLOW_SIGNUP=true` for initial company setup; change to `false` after creating the first company and use invitations.
   - `OPENBUILD_SECURE_COOKIES=true`
   - `OPENBUILD_BASE_URL=https://YOUR-APP-DOMAIN`
   - `OPENBUILD_SMTP_URL` with the SMTP connection URL from your email provider
   - `OPENBUILD_MAIL_FROM` with your verified sender name/address
5. Generate a Railway public domain. Set `OPENBUILD_BASE_URL` to that exact HTTPS URL and redeploy.
6. Open `/api/health` and confirm HTTP 200. Then create the first organization and configure email.
7. Attach a Railway persistent volume mounted at `/data` if using local file storage. For multi-instance or higher-reliability production, configure private S3-compatible storage using the `OPENBUILD_S3_*` variables described in `docs/DEPLOYMENT.md`.
8. After initial organization setup, set `OPENBUILD_ALLOW_SIGNUP=false`.

## Database
The app automatically applies its built-in versioned SQL migrations at startup. With `DATABASE_URL` set, it uses PostgreSQL. If it is not set, it falls back to local PGlite; do not use that fallback for shared production hosting. Do not delete your Railway PostgreSQL service or volume.

## Email verification / invitations
SMTP is required for reliable emailed invitations and password-reset links. Configure a real provider and verified sender. The original upstream app's auth model should be reviewed against the ContractorFlow requirement for mandatory verified email before broad signup; verify the actual signup/invitation flow in staging before onboarding customers.

## Important limitations
- This package is a branded adaptation, not yet a complete implementation of every ContractorFlow-specific workflow in the supplied 823-line specification.
- ContractorFlow's documented limitations remain; review `docs/KNOWN_LIMITATIONS.md`, `docs/FEATURE_PARITY.md` and `docs/SECURITY.md`.
- US state-specific taxes, lien/holdback rules, payment deadlines and contract terms need jurisdiction-specific professional review and configurable implementation.
- Do not claim SOC 2, legal compliance, or production security certification.
- Run staging tests for tenant isolation, permissions, financial calculations, email delivery, backups and restore before using real customer data.
