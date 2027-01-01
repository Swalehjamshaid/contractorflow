# Railway variables setup

Add the following variables to the ContractorFlow service in Railway. Enter values without surrounding quotation marks.

| Variable | Value |
|---|---|
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` |
| `EMAIL_PROVIDER` | `brevo_api` |
| `BREVO_API_KEY` | New private Brevo API key (do not commit) |
| `BREVO_API_URL` | `https://api.brevo.com/v3/smtp/email` |
| `EMAIL_FROM` | `ContractorFlow <roy.jamshaid@gmail.com>` |
| `EMAIL_VERIFICATION_ENABLED` | `true` |
| `OTP_LENGTH` | `6` |
| `OTP_EXPIRE_MINUTES` | `10` |
| `OTP_RESEND_COOLDOWN_SECONDS` | `60` |
| `OTP_MAX_ATTEMPTS` | `5` |
| `GROQ_MODEL` | `openai/gpt-oss-120b` |
| `GROQ_API_KEY` | New private Groq API key (do not commit) |

Recommended: set `APP_ENV=production`, `PUBLIC_BASE_URL` to the public Railway HTTPS domain, and `SECRET_KEY` to a newly generated long random value.

QuickBooks is optional. To connect it, configure `QBO_CLIENT_ID`, `QBO_CLIENT_SECRET`, `QBO_REDIRECT_URI`, `QBO_DEFAULT_CUSTOMER_ID`, and `QBO_DEFAULT_ITEM_ID` from the user's Intuit/QuickBooks setup. Do not invent these values.

Security: API keys pasted into chats or source control should be treated as compromised. Revoke them and create replacements directly in the provider dashboards, then enter replacements only in Railway Variables. Never put real secrets in `.env.example`, source code, or Git.

Deployment: replace the app files and redeploy. Do not run `reset_database.py`; this upgrade is intended to preserve existing data. Back up PostgreSQL before deployment and verify the new routes against the live database.
