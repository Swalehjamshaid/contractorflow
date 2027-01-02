# ContractorFlow — Brevo API email verification

This release uses the **Brevo HTTPS transactional email API**, not Gmail SMTP. The app generates a cryptographically random six-digit OTP, stores only its password hash, sends it through Brevo, expires it after the configured interval, limits incorrect attempts, and activates the account only after successful verification.

## Railway Variables

Set these on the **ContractorFlow application service** (not the Postgres service). Keep credentials private; never put real API keys in this ZIP or GitHub.

```env
DATABASE_URL=${{Postgres.DATABASE_URL}}
EMAIL_PROVIDER=brevo_api
BREVO_API_KEY=PASTE_A_NEW_BREVO_API_KEY_IN_RAILWAY
BREVO_API_URL=https://api.brevo.com/v3/smtp/email
EMAIL_FROM=ContractorFlow <roy.jamshaid@gmail.com>
EMAIL_VERIFICATION_ENABLED=true
OTP_LENGTH=6
OTP_EXPIRE_MINUTES=10
OTP_RESEND_COOLDOWN_SECONDS=60
OTP_MAX_ATTEMPTS=5
GROQ_MODEL=openai/gpt-oss-120b
GROQ_API_KEY=PASTE_A_NEW_GROQ_KEY_IN_RAILWAY
```

If the PostgreSQL service is not named `Postgres`, change the Railway variable reference to its exact service name. The sender address must be verified/authorized in the Brevo account. The Brevo account must also be enabled for transactional email and the recipient must be permitted by its account/suppression settings.

## Test actual Brevo delivery

After deployment, open a Railway shell for the app service and run:

```bash
python test_brevo_email.py recipient@example.com
```

The script uses the app service's environment variables and sends a harmless test email. It never prints the API key. `PASS` means Brevo accepted the message; still check the inbox, spam folder and Brevo transactional logs for final delivery.

## Registration flow

1. User submits full name, company, email and password.
2. App creates a pending unverified account and generates a six-digit OTP.
3. App sends the OTP using Brevo API over HTTPS.
4. User enters the code on `/verify-email`.
5. App validates the hash, expiry and attempt limit, then activates the account.
6. `/resend-verification` enforces cooldown and hourly limits.

The OTP is never returned by the JSON API or logged. If email delivery fails, the account remains unverified and the user can retry after the cooldown. Do not manually activate users to bypass verification.

## Common causes of failed delivery

- `BREVO_API_KEY` is missing, revoked, copied with quotes/whitespace, or is not an API key.
- `EMAIL_FROM` is not verified/authorized in Brevo (verify the exact sender address).
- Transactional email is not enabled for the Brevo account.
- Recipient is on a Brevo blocklist/suppression list.
- Railway Variables were changed but the app was not redeployed/restarted.

Check Railway deployment logs and Brevo transactional email logs. The app logs the HTTP status without exposing the API key or OTP.

## Other settings

`GROQ_MODEL` and `GROQ_API_KEY` remain the AI configuration. This email fix does not change the Groq integration. `DATABASE_URL` remains Railway PostgreSQL. Never commit production secrets. Any credentials pasted into chat should be revoked and replaced.
