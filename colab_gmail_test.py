"""Optional Google Colab smoke test for the same Gmail SMTP module.

Run in Colab after uploading this file and gmail_smtp.py, or paste the cells
into a notebook. The App Password is entered privately and is not printed.
"""
import getpass
import os
import secrets
from email.message import EmailMessage

from gmail_smtp import send_message

sender = input("Enter Gmail sender address: ").strip()
app_password = getpass.getpass("Enter NEW Gmail App Password: ").replace(" ", "")
recipient = input("Enter recipient email address: ").strip()

os.environ["SMTP_HOST"] = "smtp.gmail.com"
os.environ["SMTP_PORT"] = "465"
os.environ["SMTP_USER"] = sender
os.environ["SMTP_PASSWORD"] = app_password
os.environ["SMTP_FROM"] = sender
os.environ["SMTP_USE_SSL"] = "true"

code = f"{secrets.randbelow(900000) + 100000:06d}"
message = EmailMessage()
message["Subject"] = "ContractorFlow - Gmail OTP delivery test"
message.set_content(
    "Your six-digit test verification code is: " + code +
    "\n\nThis is a test email. Do not share the code."
)

print("Connecting to Gmail SSL and sending test OTP...")
if not send_message(message, recipient):
    raise RuntimeError("Gmail SMTP did not accept the test email. Check the error above.")
print("SUCCESS: Gmail accepted the OTP email for sending.")
entered = getpass.getpass("Enter the six-digit code received in your email: ").strip()
if secrets.compare_digest(entered, code):
    print("SUCCESS: Six-digit OTP verified! ContractorFlow email test PASSED.")
else:
    raise ValueError("OTP verification failed: the entered code did not match.")
