# ContractorFlow Gmail OTP integration

## Files
- `app.py`: ContractorFlow FastAPI application. OTP creation, hashing, expiry, resend limits and verification remain in the application.
- `gmail_smtp.py`: separate Gmail SMTP transport module used by `app.py`.
- `colab_gmail_test.py`: optional Google Colab smoke test using the same `gmail_smtp.py` transport.

## Railway variables

```env
DATABASE_URL=${{Postgres.DATABASE_URL}}
EMAIL_PROVIDER=smtp
SMTP_HOST=smtp.gmail.com
SMTP_PORT=465
SMTP_USER=your-sender@gmail.com
SMTP_PASSWORD=YOUR_NEW_GOOGLE_APP_PASSWORD
SMTP_FROM=your-sender@gmail.com
SMTP_USE_SSL=true
```

Use a newly generated Google App Password, without spaces. Do not commit credentials to GitHub or place them in Python source. Set the variables in Railway's Variables page and redeploy.

## How it works
A new registration calls `send_otp_email()` in `app.py`. That function creates the six-digit OTP email and delegates delivery to `gmail_smtp.send_message()`. The OTP hash and expiry remain stored in the database. The Colab script is only a separate diagnostic test; Railway does not depend on Colab running.

## Colab test
Upload `gmail_smtp.py` and `colab_gmail_test.py` to a Colab notebook session, then run:

```python
!python colab_gmail_test.py
```

Enter the sender, App Password (hidden input), and recipient when prompted. The script checks that Gmail accepts the message and that the received code matches. Gmail SMTP acceptance confirms provider acceptance, not guaranteed inbox delivery; check Spam/Junk if needed.
